from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum


class ContaEducacao(StrEnum):
    TOTAL = '12'
    ENSINO_FUNDAMENTAL = '12.361'
    ENSINO_MEDIO = '12.362'
    ENSINO_SUPERIOR = '12.364'


SUBFUNCOES_EDUCACAO = (
    ContaEducacao.ENSINO_FUNDAMENTAL,
    ContaEducacao.ENSINO_MEDIO,
    ContaEducacao.ENSINO_SUPERIOR,
)


def calcular_participacao(
    valor: Decimal | None, total_oficial: Decimal | None
) -> Decimal | None:
    """Calcula a participação percentual no total oficial da função 12."""
    if valor is None or total_oficial is None or total_oficial <= 0:
        return None
    return (valor * 100 / total_oficial).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


NOMES_CLASSIFICACOES = {
    ContaEducacao.TOTAL: 'Educação',
    ContaEducacao.ENSINO_FUNDAMENTAL: 'Ensino Fundamental',
    ContaEducacao.ENSINO_MEDIO: 'Ensino Médio',
    ContaEducacao.ENSINO_SUPERIOR: 'Ensino Superior',
}
