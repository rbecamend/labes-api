from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

METRIC_KEYS = (
    "in_acessibilidade_rampas",
    "in_acessibilidade_corrimao",
    "in_acessibilidade_elevador",
    "in_acessibilidade_pisos_tateis",
    "in_acessibilidade_vao_livre",
    "qt_salas_utilizadas_acessiveis",
    "in_acessibilidade_inexistente",
    "in_acessibilidade_sinal_tatil",
    "in_acessibilidade_sinal_sonoro",
    "in_acessibilidade_sinal_visual",
    "tp_aee",
    "in_sala_atendimento_especial",
    "in_reserva_pcd",
    "qt_prof_psicologo",
    "qt_prof_assist_social",
)

SituacaoComparacaoAcessibilidade = Literal[
    "disponivel",
    "escola_sem_dados",
    "sem_pares_validos",
    "sem_pares_municipio",
    "municipio_historico_indisponivel",
]


@dataclass(frozen=True)
class AcessibilidadeRegistroBruto:
    co_entidade: int
    no_entidade: str | None
    co_municipio: int | None
    no_municipio: str | None
    nu_ano_censo: int
    indicadores: dict[str, int | None]


@dataclass(frozen=True)
class ComparacaoAcessibilidadeAno:
    ano: int
    situacao: SituacaoComparacaoAcessibilidade
    indice_escola_percentual: float | None
    quantidade_indicadores_presentes: int
    quantidade_indicadores_validos: int
    total_indicadores: int
    cobertura_indicadores_percentual: float
    media_municipal_percentual: float | None
    diferenca_pontos_percentuais: float | None
    quantidade_pares_validos: int
    denominador_pares: int
    cobertura_pares_percentual: float | None


def _percentual(fracao: Fraction) -> float:
    return float(round(fracao * 100, 2))


def normalizar_indicadores(
    indicadores: dict[str, int | None],
) -> dict[str, int | None]:
    """Converte indicadores quantitativos/tipo em presença binária, preservando NULL."""
    resultado = {}
    for chave in METRIC_KEYS:
        valor = indicadores.get(chave)
        resultado[chave] = None if valor is None else int(valor > 0)
    return resultado


def calcular_comparacao_acessibilidade_ano(
    escola: AcessibilidadeRegistroBruto,
    referencias: list[AcessibilidadeRegistroBruto],
) -> ComparacaoAcessibilidadeAno:
    escola_binaria = normalizar_indicadores(escola.indicadores)
    valores_escola = list(escola_binaria.values())
    validos_escola = sum(valor is not None for valor in valores_escola)
    presentes_escola = sum(valor == 1 for valor in valores_escola)
    indice_escola = (
        Fraction(presentes_escola, validos_escola) if validos_escola else None
    )
    cobertura_escola = _percentual(
        Fraction(validos_escola, len(METRIC_KEYS))
    )

    pares = [
        registro
        for registro in referencias
        if registro.co_entidade != escola.co_entidade
        and registro.co_municipio == escola.co_municipio
        and registro.nu_ano_censo == escola.nu_ano_censo
    ]
    ids = [registro.co_entidade for registro in pares]
    if len(ids) != len(set(ids)):
        raise ValueError("Há escolas de referência duplicadas para o mesmo ano.")

    indices_pares: list[Fraction] = []
    for registro in pares:
        valores = normalizar_indicadores(registro.indicadores).values()
        lista = list(valores)
        validos = sum(valor is not None for valor in lista)
        presentes = sum(valor == 1 for valor in lista)
        if validos:
            indices_pares.append(Fraction(presentes, validos))

    denominador_pares = len(pares)
    quantidade_pares_validos = len(indices_pares)
    media_exata = (
        sum(indices_pares, Fraction()) / quantidade_pares_validos
        if quantidade_pares_validos
        else None
    )
    if indice_escola is None:
        situacao = "escola_sem_dados"
    elif denominador_pares == 0:
        situacao = "sem_pares_municipio"
    elif quantidade_pares_validos == 0:
        situacao = "sem_pares_validos"
    else:
        situacao = "disponivel"

    diferenca = (
        _percentual(indice_escola - media_exata)
        if indice_escola is not None and media_exata is not None
        else None
    )
    return ComparacaoAcessibilidadeAno(
        ano=escola.nu_ano_censo,
        situacao=situacao,
        indice_escola_percentual=(
            _percentual(indice_escola) if indice_escola is not None else None
        ),
        quantidade_indicadores_presentes=presentes_escola,
        quantidade_indicadores_validos=validos_escola,
        total_indicadores=len(METRIC_KEYS),
        cobertura_indicadores_percentual=cobertura_escola,
        media_municipal_percentual=(
            _percentual(media_exata) if media_exata is not None else None
        ),
        diferenca_pontos_percentuais=diferenca,
        quantidade_pares_validos=quantidade_pares_validos,
        denominador_pares=denominador_pares,
        cobertura_pares_percentual=(
            _percentual(Fraction(quantidade_pares_validos, denominador_pares))
            if denominador_pares
            else None
        ),
    )


def agregar_composicao_municipal(
    referencias: list[AcessibilidadeRegistroBruto],
) -> dict[str, dict[str, int | float | None]] | None:
    if not referencias:
        return None
    resultado = {}
    for chave in METRIC_KEYS:
        valores = [
            normalizar_indicadores(registro.indicadores)[chave]
            for registro in referencias
        ]
        validos = sum(valor is not None for valor in valores)
        presentes = sum(valor == 1 for valor in valores)
        sem_dados = len(valores) - validos
        resultado[chave] = {
            "quantidade_presentes": presentes,
            "quantidade_validos": validos,
            "quantidade_sem_dados": sem_dados,
            "percentual_presentes": (
                _percentual(Fraction(presentes, validos)) if validos else None
            ),
            "cobertura_percentual": (
                _percentual(Fraction(validos, len(valores))) if valores else None
            ),
        }
    return resultado
