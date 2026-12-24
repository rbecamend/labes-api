from decimal import Decimal, ROUND_HALF_UP, localcontext
from enum import StrEnum


class EstagioDespesa(StrEnum):
    EMPENHADA = "empenhada"
    LIQUIDADA = "liquidada"
    PAGA = "paga"


ESTAGIOS_COLUNA = {
    EstagioDespesa.EMPENHADA: "Despesas Empenhadas",
    EstagioDespesa.LIQUIDADA: "Despesas Liquidadas",
    EstagioDespesa.PAGA: "Despesas Pagas",
}

CONTAS_EDUCACAO = (
    "12",
    "12.361",
    "12.362",
    "12.364",
    "12.365",
    "12.366",
    "12.367",
)

NOMES_CONTAS_EDUCACAO = {
    "12": "Educação",
    "12.361": "Ensino Fundamental",
    "12.362": "Ensino Médio",
    "12.364": "Ensino Superior",
    "12.365": "Educação Infantil",
    "12.366": "Educação de Jovens e Adultos",
    "12.367": "Educação Especial",
}

RECORTE_CONTABIL = "exceto_intraorcamentarias"

ESTADOS_FONTE_VALIDOS = {
    "declarado",
    "sem_linha",
    "estagio_indisponivel",
    "sem_valor",
    "anexo_sem_linhas",
    "sem_registro",
}


def de_centavos(valor: int | Decimal | None) -> Decimal | None:
    if valor is None:
        return None
    centavos = Decimal(valor)
    if not centavos.is_finite() or centavos != centavos.to_integral_value():
        raise ValueError("O valor financeiro precisa estar armazenado em centavos inteiros.")
    return centavos / Decimal(100)


def media_decimal(valores: list[Decimal]) -> Decimal | None:
    if not valores:
        return None
    with localcontext() as contexto:
        contexto.prec = 40
        return sum(valores, Decimal(0)) / Decimal(len(valores))


def apresentar_decimal(valor: Decimal | None) -> Decimal | None:
    if valor is None:
        return None
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def cobertura_percentual(validos: int, denominador: int) -> Decimal | None:
    if denominador <= 0:
        return None
    with localcontext() as contexto:
        contexto.prec = 40
        valor = Decimal(validos) * Decimal(100) / Decimal(denominador)
    return apresentar_decimal(valor)


def status_referencia(validos: int, denominador: int, *, regional: bool) -> str:
    if denominador == 0:
        return "sem_pares_territoriais" if regional else "sem_dados_validos"
    if validos == 0:
        return "sem_pares_com_dados_validos" if regional else "sem_dados_validos"
    if validos == 1:
        return "par_unico_baixa_cobertura"
    if validos < denominador:
        return "parcial"
    return "completa"
