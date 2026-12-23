"""BE21. Composição das séries sem ratear a despesa municipal por escola."""
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal, Protocol

from app.core.exceptions import NotFoundError, SourceDataInconsistentError
from app.domain.gastos_educacao import ContaEducacao
from app.schemas.gastos_escola import (
    CoberturaIndicador,
    ComparacaoAnualEscola,
    ComparacaoGastosEscola,
    ConsultaGastosEscola,
    EscolaElegivel,
    EscolasElegiveisResponse,
    GastosEscolaResponse,
    ReferenciaPares,
)
from app.services.gastos_educacao_service import GastosEducacaoService


type Amostra = Mapping[int, Decimal | None]


@dataclass(frozen=True)
class ContextoEscola:
    """Amostras por ano e código. Ausência da chave do ano indica cobertura desconhecida."""

    co_municipio: int
    no_entidade: str
    regiao_imediata: str
    fonte_territorial: str
    fonte_escolar: str
    # DAD14: escolas da rede municipal no município. A chave da escola
    # selecionada só existe nos anos com vínculo e oferta de Fundamental.
    escolas: Mapping[int, Amostra]
    # DAD15: valores em reais da mesma conta na Região Geográfica Imediata.
    municipios: Mapping[int, Amostra]
    cobertura: Mapping[int, CoberturaIndicador] = field(default_factory=dict)


class FonteComparacao(Protocol):
    async def listar_escolas(self, municipio: int, inicio: int, fim: int) -> list[EscolaElegivel]:
        ...

    async def contexto(self, filtros: ConsultaGastosEscola) -> ContextoEscola | None:
        """Retorna None para escola inexistente ou inelegível no período."""
        ...


def _referencia(
    amostra: Amostra | None, excluir: int, unidade: Literal['BRL', '%']
) -> tuple[ReferenciaPares, list[int]]:
    if amostra is None:
        return ReferenciaPares(
            media=None, unidade=unidade, disponibilidade='lacuna',
            pares_validos=0, pares_elegiveis=None,
        ), []

    pares = {k: v for k, v in amostra.items() if k != excluir}
    validos = {k: v for k, v in pares.items() if v is not None}
    media = None
    if validos:
        media = (sum(validos.values(), Decimal(0)) / len(validos)).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
        estado = 'disponivel'
    else:
        estado = 'sem_pares_validos' if pares else 'sem_pares'
    return ReferenciaPares(
        media=media, unidade=unidade, disponibilidade=estado,
        pares_validos=len(validos), pares_elegiveis=len(pares),
    ), sorted(validos)


class GastosEscolaService:
    def __init__(self, gastos: GastosEducacaoService, fonte: FonteComparacao):
        self._gastos = gastos
        self._fonte = fonte

    async def listar_escolas(self, municipio: int, inicio: int, fim: int) -> EscolasElegiveisResponse:
        escolas = await self._fonte.listar_escolas(municipio, inicio, fim)
        return EscolasElegiveisResponse(data=escolas)

    async def consultar(self, filtros: ConsultaGastosEscola) -> GastosEscolaResponse:
        contexto = await self._fonte.contexto(filtros)
        escola = filtros.co_entidade
        anos = range(filtros.ano_inicio, filtros.ano_fim + 1)
        if contexto is None or not any(escola in contexto.escolas.get(a, {}) for a in anos):
            raise NotFoundError('Escola sem vínculo elegível no período.')

        try:
            resposta = await self._gastos.serie_temporal(
                co_municipio=contexto.co_municipio,
                ano_inicio=filtros.ano_inicio,
                ano_fim=filtros.ano_fim,
                conta=ContaEducacao(filtros.conta),
            )
        except NotFoundError as exc:
            raise SourceDataInconsistentError('Município da DAD14 ausente no cadastro financeiro.') from exc
        serie = resposta.data
        if (
            serie.municipio.co_municipio != contexto.co_municipio
            or serie.classificacao.conta != filtros.conta
            or [p.ano for p in serie.pontos] != list(anos)
        ):
            raise SourceDataInconsistentError('A série municipal diverge do recorte solicitado.')

        pontos = []
        for gasto in serie.pontos:
            escolas = contexto.escolas.get(gasto.ano, {})
            vinculo = escola in escolas
            if any(v is not None and not 0 <= v <= 100 for v in escolas.values()):
                raise SourceDataInconsistentError('Indicador escolar fora da escala percentual.')
            regional, municipios = _referencia(
                contexto.municipios.get(gasto.ano), contexto.co_municipio, 'BRL'
            )
            rede, _ = _referencia(escolas if vinculo else None, escola, '%')
            valor = escolas.get(escola)
            if valor is not None and valor.as_tuple().exponent < -2:
                valor = valor.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            situacao = 'disponivel' if valor is not None else 'sem_dados'
            pontos.append(ComparacaoAnualEscola(
                gasto_municipal=gasto,
                referencia_regional=regional,
                municipios_com_dados=municipios,
                indicador_escola_percentual=valor,
                cobertura_indicador=contexto.cobertura.get(gasto.ano),
                situacao_escola=situacao if vinculo else 'sem_vinculo',
                referencia_escolas=rede,
                comparavel=valor is not None and gasto.valor is not None,
            ))

        return GastosEscolaResponse(data=ComparacaoGastosEscola(
            filtros=filtros,
            no_entidade=contexto.no_entidade,
            municipio=serie.municipio,
            regiao_imediata=contexto.regiao_imediata,
            fonte_territorial=contexto.fonte_territorial,
            fonte_escolar=contexto.fonte_escolar,
            fonte_financeira=serie.fonte,
            pontos=pontos,
        ))
