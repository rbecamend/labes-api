from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

Ano = Annotated[int, Field(ge=2022, le=2025)]
Municipio = Annotated[int, Field(ge=1_000_000, le=9_999_999)]
Medida = Literal["valor", "participacao_percentual", "por_habitante"]


class FiltrosMedidas(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conta: Literal["12", "12.361", "12.362", "12.364", "12.365", "12.366", "12.367"]
    estagio: Literal["empenhada", "liquidada", "paga"] = "liquidada"
    medida: Medida = "por_habitante"
    co_municipio_comparado: Municipio | None = None
    ano: Ano | None = None
    ano_inicio: Ano | None = None
    ano_fim: Ano | None = None

    @model_validator(mode="after")
    def validar_periodo(self):
        if self.ano is not None:
            if self.ano_inicio is not None or self.ano_fim is not None:
                raise ValueError("Use ano ou intervalo, exclusivamente.")
        elif self.ano_inicio is None or self.ano_fim is None or self.ano_inicio >= self.ano_fim:
            raise ValueError("Informe ano ou um intervalo crescente com ano_inicio e ano_fim.")
        return self


class ReferenciaPopulacao(BaseModel):
    habitantes: int | None
    unidade: str | None
    ano_referencia: int | None
    data_referencia: date | None
    data_malha: date | None
    tipo: str | None
    fonte: str | None
    url: str | None
    sha256: str | None
    estado: str


class PontoMedida(BaseModel):
    co_municipio: int
    ano: int
    valor: Decimal | None
    unidade: Literal["R$", "%", "R$/habitante"]
    disponivel: bool
    motivo_indisponibilidade: str | None
    estado_fonte: str
    url_dca: str
    populacao: ReferenciaPopulacao

    @field_serializer("valor", when_used="json")
    def apresentar(self, valor: Decimal | None) -> str | float | None:
        if valor is None:
            return None
        return float(valor) if self.unidade == "%" else format(valor, ".2f")


class RespostaMedidas(BaseModel):
    co_municipio: int
    filtros: FiltrosMedidas
    recorte_contabil: str
    dados: list[PontoMedida]
