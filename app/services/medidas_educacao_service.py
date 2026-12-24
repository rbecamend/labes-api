from collections.abc import Mapping
from decimal import Decimal, ROUND_HALF_UP

from app.core.exceptions import NotFoundError, SourceDataInconsistentError
from app.repositories.medidas_educacao_repository import MedidasEducacaoRepository
from app.schemas.medidas_educacao import FiltrosMedidas, Medida, PontoMedida, RespostaMedidas

RECORTE = "exceto_intraorcamentarias"
UNIDADES = {"valor": "R$", "participacao_percentual": "%", "por_habitante": "R$/habitante"}


def referencia_por_habitante(alvo: int, pares_da_regiao: Mapping[int, Decimal | None]):
    """BE22 deve fornecer os municípios SIE da mesma região, ano, conta, estágio e recorte."""
    codigos = sorted(c for c, v in pares_da_regiao.items() if c != alvo and v is not None)
    if not codigos:
        return None, codigos
    return sum(pares_da_regiao[c] for c in codigos) / len(codigos), codigos


def ponto(r, medida: Medida, conta: str) -> PontoMedida:
    valor, motivo = None, None
    if medida == "participacao_percentual" and conta == "12":
        motivo = "nao_aplicavel"
    elif r["estado_fonte"] != "declarado":
        motivo = r["estado_fonte"]
    elif medida == "valor":
        valor = Decimal(r["valor_centavos"]) / 100
    elif medida == "participacao_percentual":
        valor = r["participacao_pct"]
        if valor is None:
            motivo = "total_indisponivel"
    else:
        valor = r["gasto_brl_por_habitante"]
        if valor is None:
            motivo = r["estado_calculo"]
    return PontoMedida(
        co_municipio=r["co_municipio"], ano=r["exercicio"], unidade=UNIDADES[medida],
        valor=valor.quantize(Decimal(".01"), rounding=ROUND_HALF_UP) if valor is not None else None,
        disponivel=valor is not None, motivo_indisponibilidade=motivo, estado_fonte=r["estado_fonte"],
        url_dca=r["url_dca"], populacao=dict(
            habitantes=r["populacao"], unidade=r["unidade_populacao"], ano_referencia=r["ano_referencia"],
            data_referencia=r["data_referencia"], data_malha=r["data_malha"], tipo=r["tipo_referencia"],
            fonte=r["fonte_populacao"], url=r["url_populacao"], sha256=r["sha256_populacao"],
            estado=r["estado_populacao"]))


class MedidasEducacaoService:
    def __init__(self, repository: MedidasEducacaoRepository):
        self.repository = repository

    async def consultar(self, codigo: int, filtros: FiltrosMedidas) -> RespostaMedidas:
        codigos = [codigo]
        if filtros.co_municipio_comparado not in (None, codigo):
            codigos.append(filtros.co_municipio_comparado)
        inicio = filtros.ano or filtros.ano_inicio
        fim = filtros.ano or filtros.ano_fim
        linhas = await self.repository.buscar(codigos=codigos, inicio=inicio, fim=fim,
                                              conta=filtros.conta, estagio=filtros.estagio, recorte=RECORTE)
        indice = {(r["co_municipio"], r["exercicio"]): r for r in linhas}
        if any(c not in {k[0] for k in indice} for c in codigos):
            raise NotFoundError("Município fora do recorte financeiro do SIE.")
        chaves = [(c, a) for c in codigos for a in range(inicio, fim + 1)]
        if len(linhas) != len(chaves) or set(indice) != set(chaves):
            raise SourceDataInconsistentError("Grade financeira incompleta ou duplicada.")
        return RespostaMedidas(
            co_municipio=codigo, filtros=filtros, recorte_contabil=RECORTE,
            dados=[ponto(indice[k], filtros.medida, filtros.conta) for k in chaves])
