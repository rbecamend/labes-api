from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer


ContaDespesaEducacao = Literal[
    "12", "12.361", "12.362", "12.364", "12.365", "12.366", "12.367"
]
EstagioDespesa = Literal["empenhada", "liquidada", "paga"]
EstadoFonteDespesa = Literal[
    "declarado", "sem_linha", "estagio_indisponivel", "sem_valor",
    "anexo_sem_linhas", "sem_registro",
]
StatusReferenciaValor = Literal[
    "completa", "parcial", "par_unico_baixa_cobertura",
    "sem_pares_territoriais", "sem_pares_com_dados_validos", "sem_dados_validos",
]
StatusReferenciaPercentual = Literal[
    "nao_aplicavel", "completa", "parcial", "par_unico_baixa_cobertura",
    "sem_pares_territoriais", "sem_pares_com_dados_validos", "sem_dados_validos",
]
EstadoParticipacao = Literal[
    "disponivel", "nao_aplicavel", "sem_linha", "estagio_indisponivel",
    "sem_valor", "anexo_sem_linhas", "sem_registro", "total_ausente",
    "total_nao_positivo",
]


class ContratoComparacaoGastos(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class MunicipioComparado(ContratoComparacaoGastos):
    co_municipio: int = Field(ge=1_000_000, le=9_999_999)
    no_municipio: str = Field(min_length=1)
    co_regiao_imediata: str = Field(min_length=1)
    no_regiao_imediata: str = Field(min_length=1)


class FonteComparacaoGastos(ContratoComparacaoGastos):
    nome: Literal["DCA/Siconfi"] = "DCA/Siconfi"
    anexo: Literal["DCA-Anexo I-E"] = "DCA-Anexo I-E"
    estagio: EstagioDespesa
    coluna: str = Field(min_length=1)
    recorte_contabil: Literal["exceto_intraorcamentarias"] = "exceto_intraorcamentarias"
    unidade: Literal["BRL"] = "BRL"


class ReferenciaComparacaoGastos(ContratoComparacaoGastos):
    media_valor_brl: Decimal | None
    municipios_validos_valor: int = Field(ge=0)
    denominador_municipios: int = Field(ge=0)
    cobertura_valor_percentual: Decimal | None
    municipios_considerados_valor: list[int]
    disponibilidade_valor: StatusReferenciaValor

    media_participacao_percentual: Decimal | None
    municipios_validos_participacao: int | None = Field(ge=0)
    cobertura_participacao_percentual: Decimal | None
    municipios_considerados_participacao: list[int] | None
    disponibilidade_participacao: StatusReferenciaPercentual

    @field_serializer(
        "media_valor_brl", "cobertura_valor_percentual",
        "media_participacao_percentual", "cobertura_participacao_percentual",
        when_used="json",
    )
    def serializar_decimal(self, valor: Decimal | None) -> str | None:
        return format(valor, ".2f") if valor is not None else None


class ContaComparacaoGastos(ContratoComparacaoGastos):
    conta: ContaDespesaEducacao
    classificacao: str = Field(min_length=1)

    valor_municipal_brl: Decimal | None
    estado_fonte: EstadoFonteDespesa
    participacao_municipal_percentual: Decimal | None
    estado_participacao: EstadoParticipacao
    data_carga: date | None
    url_dca: str | None

    referencia_regional: ReferenciaComparacaoGastos
    diferenca_regional_valor_brl: Decimal | None
    diferenca_regional_pontos_percentuais: Decimal | None
    comparavel_regional_valor: bool
    comparavel_regional_percentual: bool | None

    referencia_sie: ReferenciaComparacaoGastos
    diferenca_sie_valor_brl: Decimal | None
    diferenca_sie_pontos_percentuais: Decimal | None
    comparavel_sie_valor: bool
    comparavel_sie_percentual: bool | None

    @field_serializer(
        "valor_municipal_brl", "participacao_municipal_percentual",
        "diferenca_regional_valor_brl", "diferenca_regional_pontos_percentuais",
        "diferenca_sie_valor_brl", "diferenca_sie_pontos_percentuais",
        when_used="json",
    )
    def serializar_decimal(self, valor: Decimal | None) -> str | None:
        return format(valor, ".2f") if valor is not None else None


class MunicipioComContasComparadas(ContratoComparacaoGastos):
    municipio: MunicipioComparado
    contas: list[ContaComparacaoGastos] = Field(min_length=7, max_length=7)


class ComparacaoMunicipalGastosData(ContratoComparacaoGastos):
    exercicio: int = Field(ge=2022, le=2025)
    estagio: EstagioDespesa
    recorte_contabil: Literal["exceto_intraorcamentarias"] = "exceto_intraorcamentarias"
    fonte: FonteComparacaoGastos
    universo_sie: Literal["22 municípios do recorte auditado"] = "22 municípios do recorte auditado"
    municipios: list[MunicipioComContasComparadas] = Field(min_length=2, max_length=2)


class ComparacaoMunicipalGastosResponse(ContratoComparacaoGastos):
    descricao: Literal["comparacao_municipal_gastos_educacao"] = "comparacao_municipal_gastos_educacao"
    data: ComparacaoMunicipalGastosData
