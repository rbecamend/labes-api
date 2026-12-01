"""Catálogo municipal INEP conciliado com DAD09 e proposta do frontend."""
from dataclasses import dataclass
from enum import Enum


class DependenciaTdi(str, Enum):
    TOTAL = 'Total'
    PUBLICA = 'Pública'
    FEDERAL = 'Federal'
    ESTADUAL = 'Estadual'
    MUNICIPAL = 'Municipal'
    PRIVADA = 'Privada'


class LocalizacaoTdi(str, Enum):
    TOTAL = 'Total'
    URBANA = 'Urbana'
    RURAL = 'Rural'


class EtapaTdi(str, Enum):
    FUNDAMENTAL = 'fundamental'
    MEDIO = 'medio'


@dataclass(frozen=True)
class DefinicaoIndicadorTdi:
    chave: str
    campo_inep: str
    rotulo: str
    etapa: str
    nivel: str


CATALOGO_TDI = (
    DefinicaoIndicadorTdi('fundamental_total', 'FUN_CAT_0', 'Ensino Fundamental — total', 'fundamental', 'etapa'),
    DefinicaoIndicadorTdi('fundamental_anos_iniciais', 'FUN_AI_CAT_0', 'Ensino Fundamental — anos iniciais', 'fundamental', 'subetapa'),
    DefinicaoIndicadorTdi('fundamental_anos_finais', 'FUN_AF_CAT_0', 'Ensino Fundamental — anos finais', 'fundamental', 'subetapa'),
    *(DefinicaoIndicadorTdi(f'fundamental_{n}_ano', f'FUN_{n:02}_CAT_0',
                          f'Ensino Fundamental — {n}º ano', 'fundamental', 'serie') for n in range(1, 10)),
    DefinicaoIndicadorTdi('medio_total', 'MED_CAT_0', 'Ensino Médio — total', 'medio', 'etapa'),
    *(DefinicaoIndicadorTdi(f'medio_{n}_serie', f'MED_{n:02}_CAT_0',
                          f'Ensino Médio — {n}ª série', 'medio', 'serie') for n in range(1, 5)),
)
INDICADORES_TDI = {i.chave: i for i in CATALOGO_TDI}
POR_CAMPO_INEP = {i.campo_inep: i for i in CATALOGO_TDI}
IndicadorTdi = Enum('IndicadorTdi', {i.chave: i.chave for i in CATALOGO_TDI}, type=str)
ANOS_TDI = (2022, 2023, 2024, 2025)
FONTE_TDI_NOME = 'INEP — Indicadores Educacionais: Taxas de Distorção Idade-Série (municípios)'
FONTE_TDI_URL = 'https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-distorcao-idade-serie'
