"""BE21: vínculos anuais da DAD14, regiões da DAD15 e medidas do warehouse."""
import asyncio
import base64
import csv
import hashlib
import io
import lzma
import os
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select

from app.core.exceptions import NotFoundError, SourceDataInconsistentError, WarehouseUnavailableError
from app.models.acessibilidade import fato_acessibilidade
from app.models.conectividade import fato_conectividade
from app.models.infraestrutura import infraestrutura_comum
from app.repositories.acessibilidade_repository import METRIC_TO_FATO_COLUMN as ACESSO
from app.repositories.conectividade_repository import METRIC_TO_FATO_COLUMN as CONEXAO
from app.repositories.gastos_educacao_repository import gasto_educacao_dca
from app.repositories.infraestrutura_repository import METRIC_TO_COLUMN as INFRA
from app.schemas.gastos_escola import CoberturaIndicador, ConsultaGastosEscola, EscolaElegivel
from app.services.gastos_escola_service import ContextoEscola

DOCS = Path(__file__).resolve().parents[2] / 'docs' / 'gastos-educacao'
FONTES = {
    'infraestrutura': (infraestrutura_comum.c.NU_ANO_CENSO, infraestrutura_comum.c.CO_ENTIDADE, INFRA),
    'acessibilidade': (fato_acessibilidade.c.nu_ano_censo, fato_acessibilidade.c.co_entidade, ACESSO),
    'conectividade': (fato_conectividade.c.nu_ano_censo, fato_conectividade.c.co_entidade, CONEXAO),
}

# O índice temporal tem composição fixa. Novas métricas do painel não devem
# entrar automaticamente no denominador. O item de sentido inverso fica fora.
ITENS = {
    'infraestrutura': tuple(INFRA),
    'acessibilidade': (
        'in_acessibilidade_rampas', 'in_acessibilidade_corrimao', 'in_acessibilidade_elevador',
        'in_acessibilidade_pisos_tateis', 'in_acessibilidade_vao_livre',
        'in_acessibilidade_sinal_tatil', 'in_acessibilidade_sinal_sonoro',
        'in_acessibilidade_sinal_visual', 'in_sala_atendimento_especial', 'in_reserva_pcd',
    ),
    'conectividade': (
        'in_internet', 'in_internet_alunos', 'in_internet_administrativo',
        'in_internet_aprendizagem', 'in_internet_comunidade', 'in_banda_larga',
        'in_acesso_internet_computador', 'in_aces_internet_disp_pessoais', 'in_computador',
        'in_desktop_aluno', 'in_comp_portatil_aluno', 'in_tablet_aluno', 'in_redes_sociais',
    ),
}


@dataclass(frozen=True)
class Vinculo:
    nome: str
    areas: frozenset[str]


@dataclass(frozen=True)
class Catalogo:
    escolas_por_grupo: dict[tuple[int, int], dict[int, Vinculo]]
    regioes: dict[int, tuple[str, tuple[int, ...]]]


def _linhas(arquivo):
    with arquivo.open(encoding='utf-8-sig', newline='') as origem:
        yield from csv.DictReader(origem)


def _linhas_ambiente(fonte: str):
    """Reconstitui a DAD14 privada na memória, sem gravá-la na imagem ou no disco."""
    _, _, quantidade, digest = fonte.split(':')
    n = int(quantidade)
    if not 1 <= n <= 16:
        raise ValueError('Quantidade de partes DAD14 inválida')
    partes = [os.environ[f'DAD14_XZ_{i:02d}'] for i in range(1, n + 1)]
    if not all(partes):
        raise ValueError('Parte DAD14 vazia')
    pacote = base64.b64decode(''.join(partes), validate=True)
    leitor = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 * 1024**2)
    dados = leitor.decompress(pacote, max_length=8 * 1024**2)
    if not leitor.eof or leitor.unused_data or hashlib.sha256(dados).hexdigest() != digest:
        raise ValueError('Pacote DAD14 inválido')
    with io.StringIO(dados.decode('utf-8-sig'), newline='') as origem:
        yield from csv.DictReader(origem)


def _flag(valor):
    if valor not in ('True', 'False'):
        raise ValueError('Flag DAD14 inválida')
    return valor == 'True'


@lru_cache(maxsize=1)
def _ler_catalogo(caminho: Path | str, versao: int, pasta: Path) -> Catalogo:
    """Cache por mtime do arquivo local ou identificador com SHA-256 no ambiente."""
    regioes = {}
    for r in _linhas(pasta / 'municipios_regioes_ibge.csv'):
        codigo = int(r['co_municipio'])
        pares = tuple(int(p) for p in r['pares_possiveis'].split('|') if p)
        if (codigo in regioes or codigo in pares or len(set(pares)) != len(pares)
                or len(pares) != int(r['quantidade_pares_possiveis'])):
            raise ValueError('Pares regionais inconsistentes')
        regioes[codigo] = r['no_regiao_imediata'], pares

    for nome, pares in regioes.values():
        if any(p not in regioes or regioes[p][0] != nome for p in pares):
            raise ValueError('Referência regional fora do mapa')

    resumo = {
        (int(r['ano']), int(r['co_municipio'])): (int(r['registros']), int(r['elegiveis_escolares']))
        for r in _linhas(pasta / 'resumo_elegibilidade_municipal.csv')
    }
    vistos, totais, escolas_por_grupo = set(), Counter(), defaultdict(dict)
    linhas = _linhas(caminho) if isinstance(caminho, Path) else _linhas_ambiente(caminho)
    for r in linhas:
        ano, municipio, escola = int(r['ano']), int(r['co_municipio']), int(r['co_entidade'])
        grupo = ano, municipio
        if (ano, escola) in vistos or grupo not in resumo or municipio not in regioes:
            raise ValueError('Vínculo escolar duplicado ou fora do recorte')
        vistos.add((ano, escola))
        totais[grupo] += 1
        if not _flag(r['elegivel_escolar']):
            continue
        if (r['dependencia_administrativa'] != '3' or r['situacao_funcionamento'] != '1'
                or not _flag(r['oferece_ensino_fundamental']) or not r['no_entidade'].strip()):
            raise ValueError('Elegibilidade escolar inconsistente')
        areas = frozenset(a for a in FONTES if _flag(r['possui_dados_' + a]))
        escolas_por_grupo[grupo][escola] = Vinculo(r['no_entidade'], areas)
    if not resumo or any((totais[k], len(escolas_por_grupo[k])) != counts for k, counts in resumo.items()):
        raise ValueError('Relação escolar incompleta ou incompatível com o resumo DAD14')
    return Catalogo(dict(escolas_por_grupo), regioes)


def _catalogo(arquivo: str | None) -> Catalogo:
    if not arquivo:
        raise WarehouseUnavailableError('A relação anual de escolas da DAD14 não foi configurada.')
    try:
        if arquivo.startswith('env:xz:'):
            return _ler_catalogo(arquivo, 0, DOCS)
        caminho = Path(arquivo)
        return _ler_catalogo(caminho, caminho.stat().st_mtime_ns, DOCS)
    except OSError as exc:
        raise WarehouseUnavailableError('Base escolar ou territorial indisponível.') from exc
    except (ValueError, KeyError, TypeError, csv.Error, AttributeError, lzma.LZMAError) as exc:
        raise SourceDataInconsistentError('Dados da DAD14 ou DAD15 inconsistentes.') from exc


def _medir(respostas: list[int | None]) -> tuple[Decimal | None, CoberturaIndicador]:
    positivos = respostas.count(1)
    validos = positivos + respostas.count(0)
    cobertura = CoberturaIndicador(positivos=positivos, validos=validos, total=len(respostas))
    valor = Decimal(100 * positivos) / validos if validos else None
    return valor, cobertura


class GastosEscolaRepository:
    def __init__(self, sessionmaker, semaphore, arquivo: str | None):
        self._sessionmaker = sessionmaker
        self._semaphore = semaphore
        self._arquivo = arquivo

    async def listar_escolas(self, municipio: int, inicio: int, fim: int) -> list[EscolaElegivel]:
        catalogo = await asyncio.to_thread(_catalogo, self._arquivo)
        if municipio not in catalogo.regioes:
            raise NotFoundError('Município fora do recorte do SIE.')
        nomes, anos = {}, defaultdict(list)
        for ano in range(inicio, fim + 1):
            for codigo, escola in catalogo.escolas_por_grupo.get((ano, municipio), {}).items():
                nomes[codigo] = escola.nome
                anos[codigo].append(ano)
        return [
            EscolaElegivel(co_entidade=c, no_entidade=nomes[c], anos_elegiveis=anos[c])
            for c in sorted(nomes, key=lambda c: (nomes[c].casefold(), c))
        ]

    async def contexto(self, filtros: ConsultaGastosEscola) -> ContextoEscola | None:
        catalogo = await asyncio.to_thread(_catalogo, self._arquivo)
        anos = range(filtros.ano_inicio, filtros.ano_fim + 1)
        alvo = filtros.co_entidade
        grupos = {(a, m): grupo for (a, m), grupo in catalogo.escolas_por_grupo.items()
                  if a in anos and alvo in grupo}
        if not grupos:
            return None
        if len({m for _, m in grupos}) != 1:
            raise SourceDataInconsistentError('Mudança de município. Consulte cada vínculo separadamente.')
        ultimo, municipio = max(grupos)
        regiao, pares = catalogo.regioes[municipio]
        escolas = {a: dict.fromkeys(grupo) for (a, _), grupo in grupos.items()}
        municipios = {a: dict.fromkeys(pares) for a in anos}

        ano, inep, mapa = FONTES[filtros.indicador]
        campos = {k: mapa[k] for k in ITENS[filtros.indicador]}
        ids = {e for grupo in escolas.values() for e in grupo}
        stmt = select(ano.label('ano'), inep.label('inep'),
                      *(col.label(k) for k, col in campos.items())).where(
            ano.in_(tuple(escolas)), inep.in_(sorted(ids))
        )
        g = gasto_educacao_dca.c
        financeiro = select(g.co_municipio, g.exercicio, g.valor_centavos, g.estado_fonte).where(
            g.co_municipio.in_(pares), g.conta == filtros.conta,
            g.exercicio.between(filtros.ano_inicio, filtros.ano_fim),
        )
        async with self._semaphore, self._sessionmaker() as session:
            fatos = (await session.execute(stmt)).mappings().all()
            gastos = (await session.execute(financeiro)).mappings().all() if pares else []

        vistos, cobertura = set(), {}
        for r in fatos:
            a, e = r['ano'], r['inep']
            vinculo = grupos[a, municipio].get(e)
            if not vinculo or filtros.indicador not in vinculo.areas:
                continue
            if (a, e) in vistos:
                raise SourceDataInconsistentError('Indicador escolar duplicado no exercício.')
            vistos.add((a, e))
            escolas[a][e], contagem = _medir([r[k] for k in campos])
            if e == alvo:
                cobertura[a] = contagem

        vistos.clear()
        for r in gastos:
            a, m = r['exercicio'], r['co_municipio']
            v, estado = r['valor_centavos'], r['estado_fonte']
            if ((a, m) in vistos or estado not in ('declarado', 'sem_linha', 'sem_valor', 'anexo_sem_linhas')
                    or (estado == 'declarado') != (v is not None)):
                raise SourceDataInconsistentError('Referência financeira inconsistente.')
            vistos.add((a, m))
            municipios[a][m] = Decimal(v).scaleb(-2) if v is not None else None

        return ContextoEscola(
            co_municipio=municipio,
            no_entidade=grupos[ultimo, municipio][alvo].nome,
            regiao_imediata=regiao,
            fonte_territorial='IBGE, Divisão Regional do Brasil 2017, recorte do SIE',
            fonte_escolar=(
                f'Censo Escolar/INEP, {filtros.indicador}. Percentual de respostas positivas '
                f'entre respostas 0 ou 1, com pesos iguais ({len(campos)} itens).'
            ),
            escolas=escolas, municipios=municipios, cobertura=cobertura,
        )
