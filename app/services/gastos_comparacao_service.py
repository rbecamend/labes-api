"""Regras da BE22: município, pares da região imediata e conjunto completo do SIE."""
from decimal import Decimal
from typing import Iterable

from app.core.exceptions import NotFoundError, SourceDataInconsistentError
from app.domain.gastos_comparacao import (
    CONTAS_EDUCACAO,
    ESTAGIOS_COLUNA,
    NOMES_CONTAS_EDUCACAO,
    RECORTE_CONTABIL,
    apresentar_decimal,
    cobertura_percentual,
    media_decimal,
    status_referencia,
)
from app.repositories.gastos_comparacao_repository import (
    DadosComparacao,
    GastosComparacaoRepository,
    RegistroFinanceiro,
)
from app.schemas.gastos_comparacao import (
    ComparacaoMunicipalGastosData,
    ComparacaoMunicipalGastosResponse,
    ContaComparacaoGastos,
    FonteComparacaoGastos,
    MunicipioComparado,
    MunicipioComContasComparadas,
    ReferenciaComparacaoGastos,
)


class GastosComparacaoService:
    def __init__(self, repository: GastosComparacaoRepository):
        self._repository = repository

    async def comparar(
        self,
        co_municipio_a: int,
        co_municipio_b: int,
        exercicio: int,
        estagio: str,
    ) -> ComparacaoMunicipalGastosResponse:
        dados = await self._repository.carregar(exercicio, estagio)
        for codigo in (co_municipio_a, co_municipio_b):
            if codigo not in dados.municipios:
                raise NotFoundError(
                    f"Município {codigo} não pertence ao universo municipal auditado do SIE."
                )

        municipios = [
            self._comparar_municipio(dados, co_municipio_a),
            self._comparar_municipio(dados, co_municipio_b),
        ]
        return ComparacaoMunicipalGastosResponse(
            data=ComparacaoMunicipalGastosData(
                exercicio=exercicio,
                estagio=estagio,
                recorte_contabil=RECORTE_CONTABIL,
                fonte=FonteComparacaoGastos(
                    estagio=estagio,
                    coluna=ESTAGIOS_COLUNA[estagio],
                ),
                municipios=municipios,
            )
        )

    def _comparar_municipio(
        self, dados: DadosComparacao, codigo: int
    ) -> MunicipioComContasComparadas:
        municipio = dados.municipios[codigo]
        todos_codigos = sorted(dados.municipios)
        contas = [
            self._comparar_conta(dados, codigo, conta, todos_codigos)
            for conta in CONTAS_EDUCACAO
        ]
        return MunicipioComContasComparadas(
            municipio=MunicipioComparado(
                co_municipio=municipio.co_municipio,
                no_municipio=municipio.no_municipio,
                co_regiao_imediata=municipio.co_regiao_imediata,
                no_regiao_imediata=municipio.no_regiao_imediata,
            ),
            contas=contas,
        )

    def _comparar_conta(
        self,
        dados: DadosComparacao,
        codigo: int,
        conta: str,
        universo_sie: list[int],
    ) -> ContaComparacaoGastos:
        municipio = dados.municipios[codigo]
        registro = dados.registros[codigo, conta]
        total = dados.registros[codigo, "12"]
        participacao, estado_participacao = self._participacao(registro, total, conta)

        pares_regionais = list(municipio.pares_possiveis)
        referencia_regional, media_regional_valor, media_regional_percentual = self._referencia(
            dados, pares_regionais, conta, regional=True
        )
        referencia_sie, media_sie_valor, media_sie_percentual = self._referencia(
            dados, universo_sie, conta, regional=False
        )

        # As diferenças usam as médias sem arredondamento; as duas casas são
        # aplicadas somente ao serializar os valores apresentados.
        diferenca_regional_valor = self._diferenca(
            registro.valor_brl, media_regional_valor
        )
        diferenca_sie_valor = self._diferenca(
            registro.valor_brl, media_sie_valor
        )

        percentual_aplicavel = conta != "12"
        diferenca_regional_percentual = (
            self._diferenca(participacao, media_regional_percentual)
            if percentual_aplicavel
            else None
        )
        diferenca_sie_percentual = (
            self._diferenca(participacao, media_sie_percentual)
            if percentual_aplicavel
            else None
        )

        return ContaComparacaoGastos(
            conta=conta,
            classificacao=NOMES_CONTAS_EDUCACAO[conta],
            valor_municipal_brl=apresentar_decimal(registro.valor_brl),
            estado_fonte=registro.estado_fonte,
            participacao_municipal_percentual=apresentar_decimal(participacao),
            estado_participacao=estado_participacao,
            data_carga=registro.data_carga,
            url_dca=registro.url_dca,
            referencia_regional=referencia_regional,
            diferenca_regional_valor_brl=apresentar_decimal(diferenca_regional_valor),
            diferenca_regional_pontos_percentuais=apresentar_decimal(
                diferenca_regional_percentual
            ),
            comparavel_regional_valor=diferenca_regional_valor is not None,
            comparavel_regional_percentual=(
                diferenca_regional_percentual is not None
                if percentual_aplicavel else None
            ),
            referencia_sie=referencia_sie,
            diferenca_sie_valor_brl=apresentar_decimal(diferenca_sie_valor),
            diferenca_sie_pontos_percentuais=apresentar_decimal(
                diferenca_sie_percentual
            ),
            comparavel_sie_valor=diferenca_sie_valor is not None,
            comparavel_sie_percentual=(
                diferenca_sie_percentual is not None
                if percentual_aplicavel else None
            ),
        )

    @staticmethod
    def _participacao(
        registro: RegistroFinanceiro,
        total: RegistroFinanceiro,
        conta: str,
    ) -> tuple[Decimal | None, str]:
        if conta == "12":
            return None, "nao_aplicavel"
        if registro.estado_fonte != "declarado":
            return None, registro.estado_fonte
        if total.estado_fonte != "declarado" or total.valor_brl is None:
            return None, "total_ausente"
        if total.valor_brl <= 0:
            return None, "total_nao_positivo"
        if registro.participacao_percentual is None:
            raise SourceDataInconsistentError(
                f"Participação ausente para {registro.co_municipio}/{conta} "
                "apesar de total positivo e valor declarado."
            )
        return registro.participacao_percentual, "disponivel"

    def _referencia(
        self,
        dados: DadosComparacao,
        codigos: Iterable[int],
        conta: str,
        *,
        regional: bool,
    ) -> tuple[ReferenciaComparacaoGastos, Decimal | None, Decimal | None]:
        codigos = sorted(codigos)
        denominador = len(codigos)

        valores_validos: dict[int, Decimal] = {}
        percentuais_validos: dict[int, Decimal] = {}
        for codigo in codigos:
            registro = dados.registros[codigo, conta]
            if registro.estado_fonte == "declarado" and registro.valor_brl is not None:
                valores_validos[codigo] = registro.valor_brl

            if conta != "12":
                total = dados.registros[codigo, "12"]
                percentual, estado = self._participacao(registro, total, conta)
                if estado == "disponivel" and percentual is not None:
                    percentuais_validos[codigo] = percentual

        media_valor = media_decimal(list(valores_validos.values()))
        status_valor = status_referencia(
            len(valores_validos), denominador, regional=regional
        )

        if conta == "12":
            media_percentual = None
            quantidade_percentual = None
            cobertura_percentual_media = None
            municipios_percentuais = None
            status_percentual = "nao_aplicavel"
        else:
            media_percentual = media_decimal(list(percentuais_validos.values()))
            quantidade_percentual = len(percentuais_validos)
            cobertura_percentual_media = cobertura_percentual(
                quantidade_percentual, denominador
            )
            municipios_percentuais = sorted(percentuais_validos)
            status_percentual = status_referencia(
                quantidade_percentual, denominador, regional=regional
            )

        referencia = ReferenciaComparacaoGastos(
            media_valor_brl=apresentar_decimal(media_valor),
            municipios_validos_valor=len(valores_validos),
            denominador_municipios=denominador,
            cobertura_valor_percentual=cobertura_percentual(
                len(valores_validos), denominador
            ),
            municipios_considerados_valor=sorted(valores_validos),
            disponibilidade_valor=status_valor,
            media_participacao_percentual=apresentar_decimal(media_percentual),
            municipios_validos_participacao=quantidade_percentual,
            cobertura_participacao_percentual=cobertura_percentual_media,
            municipios_considerados_participacao=municipios_percentuais,
            disponibilidade_participacao=status_percentual,
        )
        return referencia, media_valor, media_percentual

    @staticmethod
    def _diferenca(
        valor_municipal: Decimal | None, referencia: Decimal | None
    ) -> Decimal | None:
        if valor_municipal is None or referencia is None:
            return None
        return valor_municipal - referencia
