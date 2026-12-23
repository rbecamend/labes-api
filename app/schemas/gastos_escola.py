from decimal import Decimal
from typing import Literal, Self

from pydantic import Field, field_serializer, model_validator

from app.schemas.gastos_educacao import (
    ContratoGastosEducacao,
    FonteSerieTemporalGastos,
    MunicipioGastosEducacao,
    PontoSerieTemporalGastos,
)


ContaEscola = Literal['12', '12.361']
IndicadorEscola = Literal['infraestrutura', 'acessibilidade', 'conectividade']


class EscolaElegivel(ContratoGastosEducacao):
    co_entidade: int
    no_entidade: str
    anos_elegiveis: list[int]


class EscolasElegiveisResponse(ContratoGastosEducacao):
    descricao: Literal['escolas_elegiveis'] = 'escolas_elegiveis'
    data: list[EscolaElegivel]


class CoberturaIndicador(ContratoGastosEducacao):
    positivos: int = Field(ge=0)
    validos: int = Field(ge=0, description='Respostas 0 ou 1 no denominador anual.')
    total: int = Field(gt=0, description='Número de itens previstos para o indicador.')


class ConsultaGastosEscola(ContratoGastosEducacao):
    co_entidade: int = Field(ge=10_000_000, le=99_999_999)
    ano_inicio: int = Field(ge=2022, le=2025)
    ano_fim: int = Field(ge=2022, le=2025)
    conta: ContaEscola
    indicador: IndicadorEscola

    @model_validator(mode='after')
    def validar_periodo(self) -> Self:
        if self.ano_fim <= self.ano_inicio:
            raise ValueError('Selecione pelo menos dois exercícios em ordem crescente.')
        return self


class ReferenciaPares(ContratoGastosEducacao):
    media: Decimal | None
    unidade: Literal['BRL', '%']
    disponibilidade: Literal['disponivel', 'sem_pares', 'sem_pares_validos', 'lacuna']
    pares_validos: int = Field(ge=0)
    pares_elegiveis: int | None = Field(ge=0)

    @field_serializer('media', when_used='json')
    def serializar_media(self, valor: Decimal | None) -> str | None:
        return format(valor, '.2f') if valor is not None else None


class ComparacaoAnualEscola(ContratoGastosEducacao):
    gasto_municipal: PontoSerieTemporalGastos
    referencia_regional: ReferenciaPares
    municipios_com_dados: list[int]
    indicador_escola_percentual: Decimal | None = Field(ge=0, le=100)
    cobertura_indicador: CoberturaIndicador | None = None
    situacao_escola: Literal['disponivel', 'sem_dados', 'sem_vinculo']
    referencia_escolas: ReferenciaPares
    comparavel: bool = Field(description='Há indicador da escola e valor municipal no ano para a conta selecionada.')


class ComparacaoGastosEscola(ContratoGastosEducacao):
    filtros: ConsultaGastosEscola
    no_entidade: str = Field(min_length=1)
    municipio: MunicipioGastosEducacao
    regiao_imediata: str = Field(min_length=1)
    fonte_territorial: str = Field(min_length=1)
    fonte_escolar: str = Field(min_length=1)
    fonte_financeira: FonteSerieTemporalGastos
    pontos: list[ComparacaoAnualEscola]


class GastosEscolaResponse(ContratoGastosEducacao):
    descricao: Literal['gastos_educacao_escola'] = 'gastos_educacao_escola'
    data: ComparacaoGastosEscola
