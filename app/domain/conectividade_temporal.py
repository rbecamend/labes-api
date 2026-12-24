"""Regras de agregação temporal para os indicadores de conectividade.

Os campos IN_* são presença binária; TP_REDE_LOCAL é uma categoria; QT_* são
quantidades absolutas. Nunca converte códigos de categoria ou quantidades em
percentual de presença.
"""
from collections import Counter
from decimal import Decimal
from typing import Any

METRIC_KEYS = (
    "in_internet",
    "in_internet_alunos",
    "in_internet_administrativo",
    "in_internet_aprendizagem",
    "in_internet_comunidade",
    "in_banda_larga",
    "in_acesso_internet_computador",
    "in_aces_internet_disp_pessoais",
    "tp_rede_local",
    "in_computador",
    "in_desktop_aluno",
    "qt_desktop_aluno",
    "in_comp_portatil_aluno",
    "qt_comp_portatil_aluno",
    "in_tablet_aluno",
    "qt_tablet_aluno",
    "in_redes_sociais",
)

PRESENCE_KEYS = tuple(key for key in METRIC_KEYS if key.startswith("in_"))
CATEGORY_KEYS = ("tp_rede_local",)
QUANTITY_KEYS = ("qt_desktop_aluno", "qt_comp_portatil_aluno", "qt_tablet_aluno")
VALUE_EXTREME_SENTINEL = 88888
CATEGORY_NOT_INFORMED = 9
CATEGORY_LABELS = {
    0: 'Sem rede local',
    1: 'Rede local a cabo',
    2: 'Rede local wireless',
    3: 'Rede local a cabo e wireless',
    CATEGORY_NOT_INFORMED: 'Não informado',
}
MISSING_CODES = {
    "in_acesso_internet_computador": {9},
    "in_aces_internet_disp_pessoais": {9},
    "tp_rede_local": {CATEGORY_NOT_INFORMED},
}
MISSING_CODE_LABELS = {
    "in_acesso_internet_computador": {9: "Não informado"},
    "in_aces_internet_disp_pessoais": {9: "Não informado"},
    "tp_rede_local": {CATEGORY_NOT_INFORMED: "Não informado"},
}
METRIC_TYPES = {
    **{key: "presenca" for key in PRESENCE_KEYS},
    **{key: "categoria" for key in CATEGORY_KEYS},
    **{key: "quantidade" for key in QUANTITY_KEYS},
}
METRIC_UNITS = {
    **{key: "resposta_0_1" for key in PRESENCE_KEYS},
    "tp_rede_local": "codigo_categoria",
    **{key: "equipamentos" for key in QUANTITY_KEYS},
}
METRIC_FORMULAS = {
    **{
        key: (
            "Percentual = 100 x escolas com resposta 1 / escolas com resposta válida "
            "(0 ou 1); NULL e códigos especiais de não informado, quando previstos "
            "no campo, ficam fora do denominador."
        )
        for key in PRESENCE_KEYS
    },
    "tp_rede_local": (
        "Distribuição por código de categoria; percentual = 100 x escolas na "
        "categoria / respostas válidas (códigos 0 a 3); código 9 e NULL ficam fora."
    ),
    **{
        key: (
            "Total = soma das quantidades diferentes de 88888; média = total / "
            "escolas com quantidade utilizável. O marcador 88888 é contado à parte."
        )
        for key in QUANTITY_KEYS
    },
}


def normalizar_valor(metrica: str, valor: Any) -> int | None:
    """Valida o valor sem destruir zero, categoria ou quantidade."""
    if metrica not in METRIC_TYPES:
        raise ValueError(f"Métrica de conectividade inválida: {metrica!r}")
    if valor is None:
        return None
    try:
        numero = Decimal(str(valor))
    except Exception as exc:
        raise ValueError(f"Valor inválido para {metrica}: {valor!r}") from exc
    if not numero.is_finite() or numero != numero.to_integral_value():
        raise ValueError(f"Valor de {metrica} deve ser inteiro ou nulo.")
    inteiro = int(numero)
    tipo = METRIC_TYPES[metrica]
    if tipo == "presenca" and inteiro not in ({0, 1} | MISSING_CODES.get(metrica, set())):
        raise ValueError(f"{metrica} contém código de presença inválido: {inteiro}.")
    if tipo == "categoria" and inteiro not in CATEGORY_LABELS:
        raise ValueError(f"Código de categoria inválido para {metrica}: {inteiro}.")
    if tipo == "quantidade" and inteiro < 0:
        raise ValueError(f"{metrica} não pode conter valor negativo.")
    return inteiro


def normalizar_indicadores(indicadores: dict[str, Any]) -> dict[str, int | None]:
    """Retorna exatamente o catálogo conhecido, preservando NULL e valores brutos."""
    return {key: normalizar_valor(key, indicadores.get(key)) for key in METRIC_KEYS}


def valor_informado(metrica: str, valor: int | None) -> bool:
    return valor is not None and valor not in MISSING_CODES.get(metrica, set())


def informacao_disponivel(indicadores: dict[str, Any], metricas: list[str]) -> bool:
    return any(
        valor_informado(key, normalizar_valor(key, indicadores.get(key)))
        for key in metricas
    )


def agregar_metrica(
    valores: list[int | None],
    *,
    metrica: str,
    quantidade_escolas_elegiveis: int,
) -> dict[str, Any]:
    """Agrega uma métrica sem misturar presença, categorias e quantidades."""
    if metrica not in METRIC_TYPES:
        raise ValueError(f"Métrica de conectividade inválida: {metrica!r}")
    normalizados = [normalizar_valor(metrica, value) for value in valores]
    if len(normalizados) != quantidade_escolas_elegiveis:
        raise ValueError("Valores da métrica devem corresponder ao denominador elegível.")

    validos = [value for value in normalizados if valor_informado(metrica, value)]
    sem_dados = quantidade_escolas_elegiveis - len(validos)
    tipo = METRIC_TYPES[metrica]
    base: dict[str, Any] = {
        "tipo": tipo,
        "unidade": METRIC_UNITS[metrica],
        "regra_calculo": METRIC_FORMULAS[metrica],
        "quantidade_escolas_elegiveis": quantidade_escolas_elegiveis,
        "quantidade_escolas_validas": len(validos),
        "quantidade_escolas_sem_dados": sem_dados,
        "cobertura_percentual": (
            round(100 * len(validos) / quantidade_escolas_elegiveis, 2)
            if quantidade_escolas_elegiveis else None
        ),
    }

    if tipo == "presenca":
        presentes = sum(value == 1 for value in validos)
        base.update({
            "quantidade_presentes": presentes,
            "percentual_presentes": (
                round(100 * presentes / len(validos), 2) if validos else None
            ),
        })
    elif tipo == "categoria":
        distribuicao = Counter(validos)
        base.update({
            "categorias": [
                {
                    "codigo": codigo,
                    "descricao": CATEGORY_LABELS.get(codigo, f"Categoria {codigo}"),
                    "quantidade_escolas": quantidade,
                    "percentual_validos": round(100 * quantidade / len(validos), 2),
                }
                for codigo, quantidade in sorted(distribuicao.items())
            ],
        })
    else:
        extremos = [value for value in validos if value == VALUE_EXTREME_SENTINEL]
        agregaveis = [value for value in validos if value != VALUE_EXTREME_SENTINEL]
        total = sum(agregaveis)
        base.update({
            "quantidade_total": total,
            "quantidade_escolas_com_quantidade": len(agregaveis),
            "quantidade_escolas_com_valor_extremo": len(extremos),
            "media_por_escola": round(total / len(agregaveis), 2) if agregaveis else None,
            "observacao_valor_extremo": (
                "O código 88888 é um marcador de valor extremo do Censo Escolar; "
                "foi preservado na contagem de registros, mas excluído de soma e média."
            ),
        })
    return base


def detalhar_escola(indicadores: dict[str, Any], metricas: list[str]) -> dict[str, dict[str, Any]]:
    resultado = {}
    for key in metricas:
        valor = normalizar_valor(key, indicadores.get(key))
        item = {
            "tipo": METRIC_TYPES[key],
            "unidade": METRIC_UNITS[key],
            "regra_calculo": METRIC_FORMULAS[key],
            "valor": valor,
            "informacao_disponivel": valor_informado(key, valor),
            "descricao_valor": (
                MISSING_CODE_LABELS.get(key, {}).get(valor)
                if valor is not None else None
            ),
        }
        if METRIC_TYPES[key] == "categoria":
            item["descricao_categoria"] = CATEGORY_LABELS.get(valor) if valor is not None else None
            item["informacao_disponivel"] = (
                valor is not None and valor != CATEGORY_NOT_INFORMED
            )
        if METRIC_TYPES[key] == "quantidade":
            item["valor_extremo"] = valor == VALUE_EXTREME_SENTINEL
        resultado[key] = item
    return resultado


def comparar_metrica(
    metrica: str,
    valor_escola: int | None,
    valores_referencia: list[int | None],
) -> dict[str, Any]:
    agregado = agregar_metrica(
        valores_referencia,
        metrica=metrica,
        quantidade_escolas_elegiveis=len(valores_referencia),
    )
    valor_normalizado = normalizar_valor(metrica, valor_escola)
    resultado: dict[str, Any] = {
        **agregado,
        "valor_escola": valor_normalizado,
        "descricao_valor_escola": (
            MISSING_CODE_LABELS.get(metrica, {}).get(valor_normalizado)
            if valor_normalizado is not None else None
        ),
    }
    if METRIC_TYPES[metrica] == "presenca":
        escola_valida = valor_informado(metrica, normalizar_valor(metrica, valor_escola))
        escola_percentual = (
            float(valor_escola * 100)
            if escola_valida and valor_escola in (0, 1) else None
        )
        media = agregado["percentual_presentes"]
        resultado.update({
            "escola_percentual": escola_percentual,
            "escola_informacao_disponivel": escola_valida,
            "diferenca_pontos_percentuais": (
                round(escola_percentual - media, 2)
                if escola_percentual is not None and media is not None else None
            ),
        })
    elif METRIC_TYPES[metrica] == "categoria":
        resultado["escola_codigo_categoria"] = valor_escola
        resultado["descricao_categoria_escola"] = (
            CATEGORY_LABELS.get(valor_escola) if valor_escola is not None else None
        )
        resultado["escola_informacao_disponivel"] = (
            valor_escola is not None and valor_escola != CATEGORY_NOT_INFORMED
        )
    else:
        media = agregado["media_por_escola"]
        resultado["diferenca_para_media"] = (
            round(valor_escola - media, 2)
            if valor_escola is not None
            and valor_escola != VALUE_EXTREME_SENTINEL
            and media is not None else None
        )
        resultado["valor_escola_extremo"] = valor_escola == VALUE_EXTREME_SENTINEL
    return resultado


def agregar_registros_municipais(
    registros: list[dict[str, Any]],
    metricas: list[str],
) -> dict[str, Any]:
    """Produz o denominador e os agregados por indicador para um ano municipal."""
    ids = [int(registro["co_entidade"]) for registro in registros]
    if len(ids) != len(set(ids)):
        raise ValueError("Há registros duplicados de Conectividade para escola/ano.")
    quantidade = len(registros)
    com_info = sum(
        informacao_disponivel(registro["indicadores"], metricas)
        for registro in registros
    )
    return {
        "quantidade_escolas_elegiveis": quantidade,
        "quantidade_escolas_com_informacao": com_info,
        "quantidade_escolas_sem_dados": quantidade - com_info,
        "cobertura_informacao_percentual": (
            round(100 * com_info / quantidade, 2) if quantidade else None
        ),
        "situacao": (
            "denominador_zero" if quantidade == 0
            else "sem_dados" if com_info == 0
            else "com_dados"
        ),
        "indicadores": {
            key: agregar_metrica(
                [registro["indicadores"].get(key) for registro in registros],
                metrica=key,
                quantidade_escolas_elegiveis=quantidade,
            )
            for key in metricas
        },
    }
