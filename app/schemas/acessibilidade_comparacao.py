from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.acessibilidade_comparacao import METRIC_KEYS


class _Contrato(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EscolaComparacaoAcessibilidade(_Contrato):
    co_entidade: int = Field(..., ge=10_000_000, le=99_999_999)
    no_entidade: str = Field(..., min_length=1)


class MunicipioReferenciaAcessibilidade(_Contrato):
    co_municipio: int = Field(..., gt=0)
    no_municipio: str | None = None


class FiltrosComparacaoAcessibilidade(_Contrato):
    rede_ensino: list[Literal["Federal", "Estadual", "Municipal", "Privada"]] = Field(
        default_factory=list
    )
    ano_inicio: int = Field(..., ge=2000, le=2100)
    ano_fim: int = Field(..., ge=2000, le=2100)

    @model_validator(mode="after")
    def validar_intervalo(self) -> Self:
        if self.ano_fim - self.ano_inicio < 2:
            raise ValueError("O intervalo solicitado deve abranger pelo menos dois anos completos.")
        return self


class MetodologiaComparacaoAcessibilidade(_Contrato):
    versao: Literal["acessibilidade-escola-municipio-v1-provisoria"]
    homologada: Literal[False]
    anos: list[int]
    indicadores: list[str] = Field(..., min_length=15, max_length=15)
    total_indicadores: Literal[15]
    fonte_vinculo_historico: Literal["silver.infraestrutura_comum"]
    regra_indicadores_quantitativos: Literal["presenca_quando_maior_que_zero"]
    avisos: list[str] = Field(..., min_length=1)


class ComposicaoIndicadorAcessibilidade(_Contrato):
    quantidade_presentes: int = Field(..., ge=0)
    quantidade_validos: int = Field(..., ge=0)
    quantidade_sem_dados: int = Field(..., ge=0)
    percentual_presentes: float | None = Field(..., ge=0, le=100)
    cobertura_percentual: float | None = Field(..., ge=0, le=100)

    @model_validator(mode="after")
    def validar_contagens(self) -> Self:
        if self.quantidade_presentes > self.quantidade_validos:
            raise ValueError("Presentes não podem superar respostas válidas.")
        return self


class PontoComparacaoAcessibilidade(_Contrato):
    ano: int = Field(..., ge=2000, le=2100)
    situacao: Literal[
        "disponivel",
        "escola_sem_dados",
        "sem_pares_validos",
        "sem_pares_municipio",
        "municipio_historico_indisponivel",
    ]
    municipio_referencia: MunicipioReferenciaAcessibilidade | None
    registro_historico_disponivel: bool
    municipio_historico_disponivel: bool
    indice_escola_percentual: float | None = Field(..., ge=0, le=100)
    quantidade_indicadores_presentes: int = Field(..., ge=0, le=15)
    quantidade_indicadores_validos: int = Field(..., ge=0, le=15)
    total_indicadores: Literal[15]
    cobertura_indicadores_percentual: float = Field(..., ge=0, le=100)
    media_municipal_percentual: float | None = Field(..., ge=0, le=100)
    diferenca_pontos_percentuais: float | None = Field(..., ge=-100, le=100)
    quantidade_pares_validos: int = Field(..., ge=0)
    denominador_pares: int = Field(..., ge=0)
    cobertura_pares_percentual: float | None = Field(..., ge=0, le=100)
    composicao_escola: dict[str, int | None]
    composicao_municipal: dict[str, ComposicaoIndicadorAcessibilidade] | None

    @model_validator(mode="after")
    def validar_composicao(self) -> Self:
        if set(self.composicao_escola) != set(METRIC_KEYS):
            raise ValueError("A composição da escola deve conter as 15 métricas.")
        if self.composicao_municipal is not None and set(self.composicao_municipal) != set(METRIC_KEYS):
            raise ValueError("A composição municipal deve conter as 15 métricas.")
        if self.quantidade_indicadores_presentes > self.quantidade_indicadores_validos:
            raise ValueError("Indicadores presentes não podem superar os válidos.")
        if self.quantidade_indicadores_validos > self.total_indicadores:
            raise ValueError("Indicadores válidos não podem superar o total.")
        if self.registro_historico_disponivel and self.municipio_historico_disponivel != (
            self.municipio_referencia is not None
        ):
            raise ValueError("Disponibilidade do município deve corresponder à referência.")
        return self


class DadosComparacaoAcessibilidade(_Contrato):
    escola: EscolaComparacaoAcessibilidade
    filtros: FiltrosComparacaoAcessibilidade
    metodologia: MetodologiaComparacaoAcessibilidade
    serie: list[PontoComparacaoAcessibilidade]

    @model_validator(mode="after")
    def validar_anos(self) -> Self:
        if [p.ano for p in self.serie] != self.metodologia.anos:
            raise ValueError("A série deve corresponder aos anos disponíveis em ordem crescente.")
        if any(
            ano < self.filtros.ano_inicio or ano > self.filtros.ano_fim
            for ano in self.metodologia.anos
        ):
            raise ValueError("A metodologia contém ano fora do intervalo solicitado.")
        return self


class ComparacaoAcessibilidadeResponse(_Contrato):
    descricao: Literal["comparacao_acessibilidade_escola_municipio"]
    data: DadosComparacaoAcessibilidade
