from decimal import Decimal
from datetime import date
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator
from app.domain.distorcao_idade_serie import DependenciaTdi, IndicadorTdi, LocalizacaoTdi


class ContratoTdi(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class MunicipioTdi(ContratoTdi):
    co_municipio: int = Field(ge=1_000_000, le=9_999_999)
    no_municipio: str = Field(min_length=1)


class FonteTdi(ContratoTdi):
    nome: str
    url: str
    anos_referencia: list[int]
    data_carga: date | None = Field(default=None, description='Última data UTC de carga do recorte. NULL apenas para cargas antigas sem metadado.')


class ProvenienciaTdi(ContratoTdi):
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    origem: str = Field(min_length=1)
    arquivo: str = Field(min_length=1)
    planilha: str = Field(min_length=1)
    linha: int = Field(ge=10)


class TaxaTdi(ContratoTdi):
    indicador: IndicadorTdi
    taxa_percentual: Decimal | None = Field(ge=0, le=100, description='Percentual oficial, sem recálculo ou arredondamento adicional.')
    estado: Literal['disponivel', 'nao_informado', 'sem_registro']
    valor_original: str | None
    proveniencia: ProvenienciaTdi | None

    @field_serializer('taxa_percentual', when_used='json')
    def serializar_taxa(self, value: Decimal | None) -> float | None:
        return float(value) if value is not None else None

    @model_validator(mode='after')
    def validar_disponibilidade(self) -> Self:
        if self.estado == 'sem_registro':
            if any(v is not None for v in (self.taxa_percentual, self.valor_original, self.proveniencia)):
                raise ValueError('Combinação sem registro não pode conter taxa ou proveniência.')
        elif self.proveniencia is None:
            raise ValueError('Uma célula publicada exige proveniência.')
        elif self.estado == 'nao_informado':
            if self.taxa_percentual is not None or self.valor_original != '--':
                raise ValueError('Taxa não informada exige NULL e marcador --.')
        else:
            if self.taxa_percentual is None or self.valor_original is None:
                raise ValueError('Taxa disponível exige número e valor original.')
            try:
                original = Decimal(self.valor_original)
            except ArithmeticError as exc:
                raise ValueError('Valor original não numérico.') from exc
            if not original.is_finite() or original != self.taxa_percentual:
                raise ValueError('Taxa e valor original divergem.')
        return self


class IndicadorCatalogoTdi(ContratoTdi):
    chave: IndicadorTdi
    campo_inep: str
    rotulo: str
    etapa: Literal['fundamental', 'medio']
    nivel: Literal['etapa', 'subetapa', 'serie']
    ordem: int


class FiltrosTdiData(ContratoTdi):
    municipios: list[MunicipioTdi]
    anos: list[int]
    dependencias: list[DependenciaTdi]
    localizacoes: list[LocalizacaoTdi]
    indicadores: list[IndicadorCatalogoTdi]
    fonte: FonteTdi


class FiltrosTdiResponse(ContratoTdi):
    descricao: Literal['filtros_distorcao_idade_serie']
    data: FiltrosTdiData


class FiltrosVisaoGeralTdi(ContratoTdi):
    ano: int = Field(ge=2022, le=2025)
    dependencia: DependenciaTdi
    localizacao: LocalizacaoTdi
    indicadores: list[IndicadorTdi]


class MetodologiaTdi(ContratoTdi):
    versao: Literal['distorcao-idade-serie-v1-provisoria']
    homologada: Literal[False]
    definicao: str
    precisao_casas_decimais: int = Field(ge=0)
    avisos: list[str]


class VisaoGeralTdiData(ContratoTdi):
    municipio: MunicipioTdi
    filtros: FiltrosVisaoGeralTdi
    taxas: list[TaxaTdi]
    fonte: FonteTdi
    metodologia: MetodologiaTdi

    @model_validator(mode='after')
    def validar_indicadores(self) -> Self:
        chaves = [t.indicador for t in self.taxas]
        if chaves != self.filtros.indicadores or len(chaves) != len(set(chaves)):
            raise ValueError('Taxas devem corresponder aos indicadores solicitados, sem repetições.')
        return self


class VisaoGeralTdiResponse(ContratoTdi):
    descricao: Literal['visao_geral_distorcao_idade_serie_municipio']
    data: VisaoGeralTdiData


class ErroTdiResponse(ContratoTdi):
    code: Literal['not_found', 'validation_error', 'warehouse_unavailable', 'source_data_inconsistent', 'internal_error']
    message: str


class ErroValidacaoTdiResponse(ContratoTdi):
    detail: list[dict[str, Any]] | str


class FiltrosSerieTemporalTdi(ContratoTdi):
    ano_inicio: int = Field(ge=2022, le=2025)
    ano_fim: int = Field(ge=2022, le=2025)
    dependencia: DependenciaTdi
    localizacao: LocalizacaoTdi
    etapa: Literal['fundamental', 'medio']
    serie: IndicadorTdi

    @model_validator(mode='after')
    def validar_periodo(self) -> Self:
        if self.ano_inicio > self.ano_fim:
            raise ValueError('ano_inicio deve ser menor ou igual a ano_fim.')
        if self.ano_fim - self.ano_inicio + 1 < 2:
            raise ValueError('O período deve conter pelo menos dois anos inclusivos.')
        return self


class PontoTemporalTdi(ContratoTdi):
    ano: int = Field(ge=2022, le=2025)
    taxa: TaxaTdi


class VariacaoTemporalTdi(ContratoTdi):
    ano_inicio: int = Field(ge=2022, le=2025)
    ano_fim: int = Field(ge=2022, le=2025)
    pontos_percentuais: Decimal | None = Field(default=None, description='Taxa final menos taxa inicial, em pontos percentuais; NULL se algum extremo estiver indisponível.')
    estado: Literal['disponivel', 'indisponivel']

    @field_serializer('pontos_percentuais', when_used='json')
    def serializar_variacao(self, value: Decimal | None) -> float | None:
        return float(value) if value is not None else None

    @model_validator(mode='after')
    def validar_estado(self) -> Self:
        if (self.estado == 'disponivel') != (self.pontos_percentuais is not None):
            raise ValueError('Variação disponível exige valor numérico; indisponível exige NULL.')
        return self


class SerieTemporalTdiData(ContratoTdi):
    municipio: MunicipioTdi
    filtros: FiltrosSerieTemporalTdi
    serie: list[PontoTemporalTdi]
    variacao: VariacaoTemporalTdi
    fonte: FonteTdi
    metodologia: MetodologiaTdi

    @model_validator(mode='after')
    def validar_serie(self) -> Self:
        anos_esperados = list(range(self.filtros.ano_inicio, self.filtros.ano_fim + 1))
        if [p.ano for p in self.serie] != anos_esperados:
            raise ValueError('A série deve conter todos os anos do período em ordem cronológica.')
        if any(p.taxa.indicador != self.filtros.serie for p in self.serie):
            raise ValueError('Todos os pontos devem corresponder à série selecionada.')
        if (self.variacao.ano_inicio, self.variacao.ano_fim) != (self.filtros.ano_inicio, self.filtros.ano_fim):
            raise ValueError('A variação deve usar os extremos do período selecionado.')
        return self


class SerieTemporalTdiResponse(ContratoTdi):
    descricao: Literal['serie_temporal_distorcao_idade_serie_municipio']
    data: SerieTemporalTdiData
