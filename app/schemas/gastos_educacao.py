from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_serializer

from app.domain.gastos_educacao import (
    SUBFUNCOES_EDUCACAO,
    ContaEducacao,
    calcular_participacao,
)


class ContratoGastosEducacao(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class MunicipioGastosEducacao(ContratoGastosEducacao):
    co_municipio: int = Field(ge=1_000_000, le=9_999_999)
    no_municipio: str = Field(min_length=1)


class FiltrosConsultaAnual(ContratoGastosEducacao):
    ano: int = Field(ge=1000, le=9999)


class FonteGastosEducacao(ContratoGastosEducacao):
    nome: Literal['DCA/Siconfi'] = 'DCA/Siconfi'
    anexo: Literal['I-E'] = 'I-E'
    data_carga: date | None


class ValorGastoEducacao(ContratoGastosEducacao):
    conta: ContaEducacao
    valor: Decimal | None = Field(decimal_places=2)

    @computed_field
    @property
    def estado(self) -> Literal['disponivel', 'sem_informacao']:
        return 'sem_informacao' if self.valor is None else 'disponivel'

    @field_serializer('valor', when_used='json')
    def serializar_valor(self, valor: Decimal | None) -> str | None:
        if valor is None:
            return None
        return '0.00' if valor.is_zero() else format(valor, '.2f')


class SubfuncaoGastosEducacao(ValorGastoEducacao):
    participacao_percentual: Decimal | None

    @field_serializer('participacao_percentual', when_used='json')
    def serializar_participacao(self, valor: Decimal | None) -> float | None:
        return float(valor) if valor is not None else None


class ConsultaAnualGastosData(ContratoGastosEducacao):
    municipio: MunicipioGastosEducacao
    filtros: FiltrosConsultaAnual
    fonte: FonteGastosEducacao
    estagio: str = Field(min_length=1)
    recorte_contabil: str = Field(min_length=1)
    unidade: Literal['BRL'] = 'BRL'
    total_educacao: ValorGastoEducacao
    subfuncoes: list[SubfuncaoGastosEducacao]

    @classmethod
    def de_valores(
        cls,
        *,
        municipio: MunicipioGastosEducacao,
        filtros: FiltrosConsultaAnual,
        fonte: FonteGastosEducacao,
        estagio: str,
        recorte_contabil: str,
        valores: Mapping[ContaEducacao, Decimal | None],
    ) -> Self:
        """Monta a resposta com valores de um único município, exercício e recorte."""
        total = ValorGastoEducacao(conta=ContaEducacao.TOTAL, valor=valores.get(ContaEducacao.TOTAL))
        subfuncoes = []
        for conta in SUBFUNCOES_EDUCACAO:
            valor = valores.get(conta)
            subfuncoes.append(
                SubfuncaoGastosEducacao(
                    conta=conta, valor=valor,
                    participacao_percentual=calcular_participacao(valor, total.valor),
                )
            )
        return cls(
            municipio=municipio, filtros=filtros, fonte=fonte, estagio=estagio,
            recorte_contabil=recorte_contabil, total_educacao=total, subfuncoes=subfuncoes,
        )


class ConsultaAnualGastosResponse(ContratoGastosEducacao):
    descricao: Literal['consulta_anual_gastos_educacao'] = 'consulta_anual_gastos_educacao'
    data: ConsultaAnualGastosData
