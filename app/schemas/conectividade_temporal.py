from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.conectividade_temporal import METRIC_KEYS

RedeEnsino = Literal["Federal", "Estadual", "Municipal", "Privada"]
TipoMetricaConectividade = Literal["presenca", "categoria", "quantidade"]
SituacaoSerieMunicipal = Literal["com_dados", "sem_dados", "denominador_zero"]
SituacaoComparacaoConectividade = Literal[
    "disponivel",
    "escola_sem_dados",
    "sem_pares_validos",
    "sem_pares_municipio",
    "municipio_historico_indisponivel",
]


class _ContratoConectividadeTemporal(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FiltrosConectividadeTemporal(_ContratoConectividadeTemporal):
    rede_ensino: list[RedeEnsino] = Field(default_factory=list)
    pibid: bool | None = None
    ano_inicio: int = Field(..., ge=2000, le=2100)
    ano_fim: int = Field(..., ge=2000, le=2100)
    indicadores: list[str] = Field(..., min_length=1, max_length=17)

    @model_validator(mode="after")
    def validar_intervalo_e_metricas(self) -> Self:
        if self.ano_inicio > self.ano_fim or self.ano_inicio == self.ano_fim:
            raise ValueError("O intervalo deve conter ao menos dois anos.")
        if len(self.indicadores) != len(set(self.indicadores)):
            raise ValueError("A lista de métricas não pode conter repetições.")
        if any(key not in METRIC_KEYS for key in self.indicadores):
            raise ValueError("A lista contém métrica de conectividade não suportada.")
        return self


class MunicipioConectividadeTemporal(_ContratoConectividadeTemporal):
    co_municipio: int = Field(..., gt=0)
    no_municipio: str = Field(..., min_length=1)


class EscolaConectividadeTemporal(_ContratoConectividadeTemporal):
    co_entidade: int = Field(..., ge=10_000_000, le=99_999_999)
    no_entidade: str = Field(..., min_length=1)


class IndicadorConectividadeMunicipio(_ContratoConectividadeTemporal):
    tipo: TipoMetricaConectividade
    unidade: str = Field(..., min_length=1)
    regra_calculo: str = Field(..., min_length=1)
    quantidade_escolas_elegiveis: int = Field(..., ge=0)
    quantidade_escolas_validas: int = Field(..., ge=0)
    quantidade_escolas_sem_dados: int = Field(..., ge=0)
    cobertura_percentual: float | None = Field(..., ge=0, le=100)
    quantidade_presentes: int | None = Field(None, ge=0)
    percentual_presentes: float | None = Field(None, ge=0, le=100)
    categorias: list[dict[str, Any]] | None = None
    quantidade_total: int | None = Field(None, ge=0)
    quantidade_escolas_com_quantidade: int | None = Field(None, ge=0)
    quantidade_escolas_com_valor_extremo: int | None = Field(None, ge=0)
    media_por_escola: float | None = Field(None, ge=0)
    observacao_valor_extremo: str | None = None

    @model_validator(mode="after")
    def validar_natureza_metrica(self) -> Self:
        if self.quantidade_escolas_validas + self.quantidade_escolas_sem_dados != self.quantidade_escolas_elegiveis:
            raise ValueError("Válidos e sem dados devem totalizar as escolas elegíveis.")
        if self.tipo == "presenca":
            if self.quantidade_presentes is None:
                raise ValueError("Métrica de presença exige contagem de presentes.")
            if self.quantidade_escolas_validas > 0 and self.percentual_presentes is None:
                raise ValueError("Métrica de presença exige percentual quando há valores válidos.")
            if self.quantidade_escolas_validas == 0 and self.percentual_presentes is not None:
                raise ValueError("Percentual de presença deve ser nulo sem valores válidos.")
            if self.categorias is not None or self.quantidade_total is not None:
                raise ValueError("Métrica de presença não pode conter agregados de outra natureza.")
        elif self.tipo == "categoria":
            if self.categorias is None:
                raise ValueError("Métrica categórica exige distribuição por categoria.")
            if self.percentual_presentes is not None or self.quantidade_total is not None:
                raise ValueError("Métrica categórica não pode ser tratada como presença ou quantidade.")
        elif self.tipo == "quantidade":
            if self.quantidade_total is None or self.quantidade_escolas_com_quantidade is None:
                raise ValueError("Métrica quantitativa exige soma e contagem absolutas.")
            if self.percentual_presentes is not None or self.categorias is not None:
                raise ValueError("Quantidade de equipamentos não deve ser percentual ou categoria.")
        return self


class PontoConectividadeMunicipio(_ContratoConectividadeTemporal):
    ano: int = Field(..., ge=2000, le=2100)
    quantidade_escolas_elegiveis: int = Field(..., ge=0)
    quantidade_escolas_com_informacao: int = Field(..., ge=0)
    quantidade_escolas_sem_dados: int = Field(..., ge=0)
    cobertura_informacao_percentual: float | None = Field(..., ge=0, le=100)
    situacao: SituacaoSerieMunicipal
    indicadores: dict[str, IndicadorConectividadeMunicipio]

    @model_validator(mode="after")
    def validar_denominador(self) -> Self:
        if self.quantidade_escolas_com_informacao + self.quantidade_escolas_sem_dados != self.quantidade_escolas_elegiveis:
            raise ValueError("Escolas com informação e sem dados devem totalizar as elegíveis.")
        esperado = (
            "denominador_zero" if self.quantidade_escolas_elegiveis == 0
            else "sem_dados" if self.quantidade_escolas_com_informacao == 0
            else "com_dados"
        )
        if self.situacao != esperado:
            raise ValueError("Situação não corresponde ao denominador municipal.")
        cobertura_esperada = (
            round(
                100 * self.quantidade_escolas_com_informacao
                / self.quantidade_escolas_elegiveis,
                2,
            )
            if self.quantidade_escolas_elegiveis else None
        )
        if self.cobertura_informacao_percentual != cobertura_esperada:
            raise ValueError("Cobertura geral não corresponde às contagens escolares.")
        if any(
            indicador.quantidade_escolas_elegiveis != self.quantidade_escolas_elegiveis
            for indicador in self.indicadores.values()
        ):
            raise ValueError("Cada indicador deve usar o denominador de escolas elegíveis do ano.")
        return self


class MetodologiaConectividadeMunicipio(_ContratoConectividadeTemporal):
    versao: Literal["conectividade-municipio-v1-provisoria"]
    homologada: Literal[False]
    formula: Literal["agregacao_por_tipo_de_metrica"]
    tipos_metricas: dict[str, TipoMetricaConectividade]
    avisos: list[str] = Field(..., min_length=3)


class ConectividadeMunicipioTemporalData(_ContratoConectividadeTemporal):
    municipio: MunicipioConectividadeTemporal
    filtros: FiltrosConectividadeTemporal
    metodologia: MetodologiaConectividadeMunicipio
    serie: list[PontoConectividadeMunicipio]

    @model_validator(mode="after")
    def validar_serie(self) -> Self:
        anos = list(range(self.filtros.ano_inicio, self.filtros.ano_fim + 1))
        if [ponto.ano for ponto in self.serie] != anos:
            raise ValueError("A série municipal deve conter todos os anos do intervalo.")
        metricas = set(self.filtros.indicadores)
        if set(self.metodologia.tipos_metricas) != metricas:
            raise ValueError("Metadados devem descrever exatamente as métricas solicitadas.")
        if any(set(ponto.indicadores) != metricas for ponto in self.serie):
            raise ValueError("Cada ponto deve conter exatamente as métricas solicitadas.")
        return self


class ConectividadeMunicipioTemporalResponse(_ContratoConectividadeTemporal):
    descricao: Literal["analise_temporal_conectividade_municipio"]
    data: ConectividadeMunicipioTemporalData


class MunicipioReferenciaConectividade(_ContratoConectividadeTemporal):
    co_municipio: int = Field(..., gt=0)
    no_municipio: str | None = None


class IndicadorComparacaoConectividade(_ContratoConectividadeTemporal):
    tipo: TipoMetricaConectividade
    unidade: str
    regra_calculo: str = Field(..., min_length=1)
    quantidade_escolas_elegiveis: int = Field(..., ge=0)
    quantidade_escolas_validas: int = Field(..., ge=0)
    quantidade_escolas_sem_dados: int = Field(..., ge=0)
    cobertura_percentual: float | None = Field(..., ge=0, le=100)
    valor_escola: int | None = None
    quantidade_presentes: int | None = Field(None, ge=0)
    percentual_presentes: float | None = Field(None, ge=0, le=100)
    escola_percentual: float | None = Field(None, ge=0, le=100)
    diferenca_pontos_percentuais: float | None = Field(None, ge=-100, le=100)
    categorias: list[dict[str, Any]] | None = None
    escola_codigo_categoria: int | None = None
    descricao_categoria_escola: str | None = None
    escola_informacao_disponivel: bool | None = None
    descricao_valor_escola: str | None = None
    quantidade_total: int | None = Field(None, ge=0)
    quantidade_escolas_com_quantidade: int | None = Field(None, ge=0)
    quantidade_escolas_com_valor_extremo: int | None = Field(None, ge=0)
    media_por_escola: float | None = Field(None, ge=0)
    diferenca_para_media: float | None = None
    valor_escola_extremo: bool | None = None
    observacao_valor_extremo: str | None = None

    @model_validator(mode="after")
    def validar_natureza_metrica(self) -> Self:
        if self.quantidade_escolas_validas + self.quantidade_escolas_sem_dados != self.quantidade_escolas_elegiveis:
            raise ValueError("Válidos e sem dados devem totalizar as escolas de referência.")
        if self.tipo == "presenca":
            if self.percentual_presentes is None and self.quantidade_escolas_validas > 0:
                raise ValueError("Presença exige percentual quando há valores válidos.")
            if self.categorias is not None or self.quantidade_total is not None:
                raise ValueError("Presença não pode conter agregados de outra natureza.")
        elif self.tipo == "categoria":
            if self.categorias is None:
                raise ValueError("Tipo de rede exige distribuição categórica.")
            if self.percentual_presentes is not None or self.quantidade_total is not None:
                raise ValueError("Categoria não pode ser percentual de presença ou quantidade.")
        elif self.tipo == "quantidade":
            if self.quantidade_total is None or self.quantidade_escolas_com_quantidade is None:
                raise ValueError("Quantidade exige total e contagem em unidades absolutas.")
            if self.percentual_presentes is not None or self.categorias is not None:
                raise ValueError("Quantidade não pode ser apresentada como percentual ou categoria.")
        return self


class PontoComparacaoConectividade(_ContratoConectividadeTemporal):
    ano: int = Field(..., ge=2000, le=2100)
    situacao: SituacaoComparacaoConectividade
    municipio_referencia: MunicipioReferenciaConectividade | None = None
    pibid_escola: bool | None = None
    quantidade_pares_elegiveis: int = Field(..., ge=0)
    quantidade_pares_com_informacao: int = Field(..., ge=0)
    indicadores_escola: dict[str, dict[str, Any]]
    comparacao_municipal: dict[str, IndicadorComparacaoConectividade] | None = None

    @model_validator(mode="after")
    def validar_pares(self) -> Self:
        if self.quantidade_pares_com_informacao > self.quantidade_pares_elegiveis:
            raise ValueError("Pares com informação não podem superar o denominador.")
        if self.situacao == "municipio_historico_indisponivel":
            if self.municipio_referencia is not None or self.comparacao_municipal is not None:
                raise ValueError("Sem vínculo histórico não existe comparação municipal.")
        if self.comparacao_municipal is not None:
            if self.quantidade_pares_elegiveis != next(
                iter(self.comparacao_municipal.values())
            ).quantidade_escolas_elegiveis:
                raise ValueError("Indicadores e denominador de pares devem coincidir.")
            if any(
                item.quantidade_escolas_elegiveis != self.quantidade_pares_elegiveis
                for item in self.comparacao_municipal.values()
            ):
                raise ValueError("Todos os indicadores devem compartilhar o denominador de pares.")
        return self


class MetodologiaComparacaoConectividade(_ContratoConectividadeTemporal):
    versao: Literal["conectividade-escola-municipio-v1-provisoria"]
    homologada: Literal[False]
    anos: list[int]
    tipos_metricas: dict[str, TipoMetricaConectividade]
    regra_escola: str
    fonte_vinculo_historico: Literal["silver.infraestrutura_comum"]
    avisos: list[str] = Field(..., min_length=3)


class ConectividadeComparacaoData(_ContratoConectividadeTemporal):
    escola: EscolaConectividadeTemporal
    filtros: FiltrosConectividadeTemporal
    metodologia: MetodologiaComparacaoConectividade
    serie: list[PontoComparacaoConectividade]

    @model_validator(mode="after")
    def validar_serie(self) -> Self:
        anos = [ponto.ano for ponto in self.serie]
        if anos != self.metodologia.anos or anos != sorted(set(anos)):
            raise ValueError("A série deve corresponder aos anos disponíveis em ordem crescente.")
        if any(
            ano < self.filtros.ano_inicio or ano > self.filtros.ano_fim
            for ano in anos
        ):
            raise ValueError("A série contém ano fora do intervalo solicitado.")
        metricas = set(self.filtros.indicadores)
        if set(self.metodologia.tipos_metricas) != metricas:
            raise ValueError("Metadados devem descrever exatamente as métricas solicitadas.")
        if any(set(ponto.indicadores_escola) != metricas for ponto in self.serie):
            raise ValueError("A escola deve conter exatamente as métricas solicitadas.")
        if any(
            ponto.comparacao_municipal is not None
            and set(ponto.comparacao_municipal) != metricas
            for ponto in self.serie
        ):
            raise ValueError("A comparação municipal deve conter exatamente as métricas solicitadas.")
        return self


class ConectividadeComparacaoResponse(_ContratoConectividadeTemporal):
    descricao: Literal["comparacao_conectividade_escola_municipio"]
    data: ConectividadeComparacaoData


class ErroConectividadeTemporalResponse(_ContratoConectividadeTemporal):
    code: Literal[
        "not_found",
        "internal_error",
        "warehouse_unavailable",
        "source_data_inconsistent",
    ]
    message: str = Field(..., min_length=1)


__all__ = [
    "ConectividadeMunicipioTemporalResponse",
    "ConectividadeComparacaoResponse",
    "ErroConectividadeTemporalResponse",
]
