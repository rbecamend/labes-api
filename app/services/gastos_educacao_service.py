from datetime import timezone
from decimal import Decimal

from app.core.exceptions import NotFoundError, SourceDataInconsistentError
from app.domain.gastos_educacao import (
    NOMES_CLASSIFICACOES,
    ContaEducacao,
    calcular_participacao,
)
from app.repositories.gastos_educacao_repository import GastosEducacaoRepository
from app.schemas.gastos_educacao import (
    ConsultaAnualGastosData,
    ConsultaAnualGastosResponse,
    FiltrosConsultaAnual,
    FiltrosGastosData,
    FiltrosGastosResponse,
    FonteGastosEducacao,
    MunicipioGastosEducacao,
    ClassificacaoSerieGastos,
    FiltrosSerieTemporalGastos,
    PontoSerieTemporalGastos,
    SerieTemporalGastosData,
    SerieTemporalGastosResponse,
)


class GastosEducacaoService:
    def __init__(self, repository: GastosEducacaoRepository):
        self._repository = repository

    async def consulta_anual(self, co_municipio: int, ano: int) -> ConsultaAnualGastosResponse:
        linhas = await self._repository.find_consulta_anual(co_municipio, ano)
        if not linhas:
            raise NotFoundError('Município inexistente ou fora do recorte do SIE.')

        valores = {
            ContaEducacao(linha['conta']): Decimal(linha['valor_centavos']).scaleb(-2)
            for linha in linhas
            if linha['valor_centavos'] is not None
        }
        ultima_carga = max(
            (linha['data_carga'] for linha in linhas if linha['data_carga'] is not None),
            default=None,
        )
        data = ConsultaAnualGastosData.de_valores(
            municipio=MunicipioGastosEducacao(
                co_municipio=co_municipio, no_municipio=linhas[0]['no_municipio'],
            ),
            filtros=FiltrosConsultaAnual(ano=ano),
            fonte=FonteGastosEducacao(
                data_carga=ultima_carga.astimezone(timezone.utc).date() if ultima_carga else None,
            ),
            estagio='liquidada',
            recorte_contabil='exceto_intraorcamentarias',
            valores=valores,
        )
        return ConsultaAnualGastosResponse(data=data)

    async def filtros(self, co_municipio: int) -> FiltrosGastosResponse:
        linhas = await self._repository.find_exercicios(co_municipio)
        if not linhas:
            raise NotFoundError('Município inexistente ou fora do recorte do SIE.')
        return FiltrosGastosResponse(data=FiltrosGastosData(
            anos=[linha['exercicio'] for linha in linhas if linha['exercicio'] is not None],
        ))

    async def serie_temporal(
        self,
        co_municipio: int,
        ano_inicio: int,
        ano_fim: int,
        conta: ContaEducacao,
    ) -> SerieTemporalGastosResponse:
        """Monta uma série anual preservando lacunas, zeros e estados da fonte."""
        linhas = await self._repository.find_serie_temporal(
            co_municipio, ano_inicio, ano_fim
        )
        if not linhas:
            raise NotFoundError('Município inexistente ou fora do recorte do SIE.')

        municipio = MunicipioGastosEducacao(
            co_municipio=co_municipio,
            no_municipio=linhas[0]['no_municipio'],
        )
        por_ano_conta = {}
        for linha in linhas:
            ano = linha['exercicio']
            codigo = linha['conta']
            if ano is None or codigo is None:
                # Linha fora da janela selecionada ou chave sem classificação.
                continue
            try:
                estado = linha['estado_fonte']
            except KeyError as exc:
                raise SourceDataInconsistentError(
                    'A consulta temporal não retornou o estado de disponibilidade da fonte.'
                ) from exc
            valor_centavos = linha['valor_centavos']
            if estado == 'declarado' and valor_centavos is None:
                raise SourceDataInconsistentError(
                    f'Conta {codigo} de {ano} marcada como declarada sem valor.'
                )
            if estado != 'declarado' and valor_centavos is not None:
                raise SourceDataInconsistentError(
                    f'Conta {codigo} de {ano} possui valor incompatível com o estado {estado}.'
                )
            if estado not in {'declarado', 'sem_linha', 'sem_valor', 'anexo_sem_linhas'}:
                raise SourceDataInconsistentError(
                    f'Estado de disponibilidade desconhecido para {codigo} em {ano}: {estado}.'
                )
            try:
                conta_enumerada = ContaEducacao(codigo)
            except ValueError as exc:
                raise SourceDataInconsistentError(
                    f'Conta fora das quatro classificações auditadas: {codigo}.'
                ) from exc
            chave = (ano, conta_enumerada)
            if chave in por_ano_conta:
                raise SourceDataInconsistentError(
                    f'Registro duplicado para a conta {codigo} no exercício {ano}.'
                )
            por_ano_conta[chave] = linha

        pontos = []
        for ano in range(ano_inicio, ano_fim + 1):
            linha = por_ano_conta.get((ano, conta))
            if linha is None:
                pontos.append(PontoSerieTemporalGastos(
                    ano=ano,
                    valor=None,
                    disponibilidade='lacuna',
                    participacao_percentual=None,
                    data_carga=None,
                    url_dca=None,
                ))
                continue

            valor_centavos = linha['valor_centavos']
            valor = (
                Decimal(valor_centavos).scaleb(-2)
                if valor_centavos is not None
                else None
            )
            participacao = None
            if conta != ContaEducacao.TOTAL and valor is not None:
                linha_total = por_ano_conta.get((ano, ContaEducacao.TOTAL))
                total = None
                if linha_total is not None and linha_total['estado_fonte'] == 'declarado':
                    total_centavos = linha_total['valor_centavos']
                    total = Decimal(total_centavos).scaleb(-2) if total_centavos is not None else None
                participacao = calcular_participacao(valor, total)

            data_carga = linha['data_carga']
            if data_carga is not None:
                data_carga = data_carga.astimezone(timezone.utc).date()
            pontos.append(PontoSerieTemporalGastos(
                ano=ano,
                valor=valor,
                disponibilidade=linha['estado_fonte'],
                participacao_percentual=participacao,
                data_carga=data_carga,
                url_dca=linha['url_dca'],
            ))

        filtros = FiltrosSerieTemporalGastos(
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            conta=conta,
        )
        classificacao = ClassificacaoSerieGastos(
            conta=conta,
            nome=NOMES_CLASSIFICACOES[conta],
        )
        data = SerieTemporalGastosData(
            municipio=municipio,
            filtros=filtros,
            classificacao=classificacao,
            pontos=pontos,
        )
        return SerieTemporalGastosResponse(data=data)
