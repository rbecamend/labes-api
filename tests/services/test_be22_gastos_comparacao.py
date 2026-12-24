"""Casos BE22: médias regionais, média do SIE, estágios e disponibilidade."""
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from app.core.exceptions import NotFoundError
from app.repositories.gastos_comparacao_repository import (
    DadosComparacao,
    MunicipioTerritorial,
    RegistroFinanceiro,
)
from app.services.gastos_comparacao_service import GastosComparacaoService


CODIGOS = [
    1500206, 1500800, 1501402, 1507102, 1508001,
    1502103, 1504000, 1504604, 1505205,
    1500107, 1503309, 1502400, 1502905,
    1501709, 1506203, 1503804, 1501204, 1508100,
    1500602, 1505908, 1501808, 1503101,
]
GRUPOS = {
    "150001": ("Belém", CODIGOS[0:5]),
    "150002": ("Cametá", CODIGOS[5:9]),
    "150003": ("Abaetetuba", CODIGOS[9:11]),
    "150004": ("Castanhal", CODIGOS[11:13]),
    "150005": ("Bragança", [CODIGOS[13]]),
    "150006": ("Capanema", [CODIGOS[14]]),
    "150009": ("Marabá", [CODIGOS[15]]),
    "150011": ("Tucuruí", CODIGOS[16:18]),
    "150018": ("Altamira", [CODIGOS[18]]),
    "150019": ("Almeirim - Porto de Moz", [CODIGOS[19]]),
    "150020": ("Breves", CODIGOS[20:22]),
}


def dados_base():
    municipios = {}
    for codigo in CODIGOS:
        grupo_codigo, (nome_regiao, membros) = next(
            (k, v) for k, v in GRUPOS.items() if codigo in v[1]
        )
        municipios[codigo] = MunicipioTerritorial(
            co_municipio=codigo,
            no_municipio=f"Município {codigo}",
            co_regiao_imediata=grupo_codigo,
            no_regiao_imediata=nome_regiao,
            pares_possiveis=tuple(sorted(item for item in membros if item != codigo)),
        )

    registros = {}
    for indice, codigo in enumerate(CODIGOS, start=1):
        total = Decimal(100_000 + indice * 1000)
        registros[codigo, "12"] = RegistroFinanceiro(
            codigo, "12", total, "declarado", None, date(2026, 12, 23), None
        )
        for conta, proporcao in [
            ("12.361", Decimal("0.50")),
            ("12.362", Decimal("0.10")),
            ("12.364", Decimal("0.01")),
            ("12.365", Decimal("0.20")),
            ("12.366", Decimal("0.03")),
            ("12.367", Decimal("0.02")),
        ]:
            valor = total * proporcao
            registros[codigo, conta] = RegistroFinanceiro(
                codigo, conta, valor, "declarado", valor * 100 / total,
                date(2026, 12, 23), None
            )
    return DadosComparacao(municipios=municipios, registros=registros)



@pytest.fixture
def base():
    return dados_base()


async def test_compara_mocajuba_com_referencia_regional_e_media_sie(base):
    mocajuba = 1504604
    cameta = 1502103
    limoeiro = 1504000
    oeiras = 1505205

    base.registros[mocajuba, "12"] = RegistroFinanceiro(
        mocajuba, "12", Decimal("81320923.06"), "declarado", None, None, None
    )
    base.registros[mocajuba, "12.361"] = RegistroFinanceiro(
        mocajuba, "12.361", Decimal("68799916.83"), "declarado",
        Decimal("84.6029708483"), None, None
    )
    for codigo, total, fundamental, percentual in [
        (cameta, "348759179.37", "304792294.84", "87.3933398371"),
        (limoeiro, "71187122.58", "42972377.61", "60.3653807776"),
        (oeiras, "112316403.59", "90090223.51", "80.2111006322"),
    ]:
        base.registros[codigo, "12"] = RegistroFinanceiro(
            codigo, "12", Decimal(total), "declarado", None, None, None
        )
        base.registros[codigo, "12.361"] = RegistroFinanceiro(
            codigo, "12.361", Decimal(fundamental), "declarado",
            Decimal(percentual), None, None
        )

    repo = AsyncMock()
    repo.carregar.return_value = base
    resposta = await GastosComparacaoService(repo).comparar(
        mocajuba, cameta, 2024, "liquidada"
    )
    data = resposta.model_dump(mode="json")["data"]
    assert data["exercicio"] == 2024
    assert data["estagio"] == "liquidada"
    assert len(data["municipios"]) == 2

    conta = next(
        item for item in data["municipios"][0]["contas"]
        if item["conta"] == "12.361"
    )
    assert conta["valor_municipal_brl"] == "68799916.83"
    assert conta["participacao_municipal_percentual"] == "84.60"
    assert conta["referencia_regional"]["media_valor_brl"] == "145951631.99"
    assert conta["referencia_regional"]["media_participacao_percentual"] == "75.99"
    assert conta["diferenca_regional_valor_brl"] == "-77151715.16"
    assert conta["diferenca_regional_pontos_percentuais"] == "8.61"
    assert conta["referencia_regional"]["denominador_municipios"] == 3
    assert conta["referencia_regional"]["municipios_validos_valor"] == 3
    assert conta["referencia_regional"]["municipios_considerados_valor"] == [
        cameta, limoeiro, oeiras
    ]

    # A média do conjunto SIE inclui os 22 municípios, inclusive os alvos selecionados.
    assert conta["referencia_sie"]["denominador_municipios"] == 22
    assert conta["referencia_sie"]["municipios_validos_valor"] == 22
    assert mocajuba in conta["referencia_sie"]["municipios_considerados_valor"]
    assert cameta in conta["referencia_sie"]["municipios_considerados_valor"]
    repo.carregar.assert_awaited_once_with(2024, "liquidada")


async def test_retorna_sete_contas_e_funcao_12_sem_percentual(base):
    repo = AsyncMock()
    repo.carregar.return_value = base
    resposta = await GastosComparacaoService(repo).comparar(
        1504604, 1502103, 2024, "empenhada"
    )
    dados = resposta.model_dump(mode="json")["data"]["municipios"][0]["contas"]
    assert [item["conta"] for item in dados] == [
        "12", "12.361", "12.362", "12.364", "12.365", "12.366", "12.367"
    ]
    total = dados[0]
    assert total["participacao_municipal_percentual"] is None
    assert total["estado_participacao"] == "nao_aplicavel"
    assert total["referencia_regional"]["media_participacao_percentual"] is None
    assert total["comparavel_regional_percentual"] is None


async def test_zero_declarado_conta_na_media_e_na_participacao(base):
    codigo = 1504604
    base.registros[codigo, "12.365"] = RegistroFinanceiro(
        codigo, "12.365", Decimal("0.00"), "declarado",
        Decimal("0.00"), None, None
    )
    repo = AsyncMock()
    repo.carregar.return_value = base
    resposta = await GastosComparacaoService(repo).comparar(
        codigo, 1502103, 2024, "paga"
    )
    item = next(
        row for row in resposta.data.municipios[0].contas
        if row.conta == "12.365"
    )
    assert item.valor_municipal_brl == Decimal("0.00")
    assert item.participacao_municipal_percentual == Decimal("0.00")
    assert item.estado_fonte == "declarado"
    assert item.comparavel_regional_valor is True


async def test_total_nao_positivo_impede_participacao_sem_apagar_valor(base):
    codigo = 1504604
    base.registros[codigo, "12"] = RegistroFinanceiro(
        codigo, "12", Decimal("0.00"), "declarado", None, None, None
    )
    base.registros[codigo, "12.367"] = RegistroFinanceiro(
        codigo, "12.367", Decimal("10.00"), "declarado", None, None, None
    )
    repo = AsyncMock()
    repo.carregar.return_value = base
    resposta = await GastosComparacaoService(repo).comparar(
        codigo, 1502103, 2024, "paga"
    )
    item = next(row for row in resposta.data.municipios[0].contas if row.conta == "12.367")
    assert item.valor_municipal_brl == Decimal("10.00")
    assert item.participacao_municipal_percentual is None
    assert item.estado_participacao == "total_nao_positivo"


async def test_ausencia_nao_e_zero_e_referencia_regional_permanece(base):
    codigo = 1504604
    base.registros[codigo, "12.362"] = RegistroFinanceiro(
        codigo, "12.362", None, "sem_linha", None, None, None
    )
    repo = AsyncMock()
    repo.carregar.return_value = base
    resposta = await GastosComparacaoService(repo).comparar(
        codigo, 1502103, 2025, "paga"
    )
    item = next(row for row in resposta.data.municipios[0].contas if row.conta == "12.362")
    assert item.valor_municipal_brl is None
    assert item.estado_fonte == "sem_linha"
    assert item.referencia_regional.media_valor_brl is not None
    assert item.comparavel_regional_valor is False


async def test_municipio_fora_do_universo_e_rejeitado(base):
    repo = AsyncMock()
    repo.carregar.return_value = base
    with pytest.raises(NotFoundError):
        await GastosComparacaoService(repo).comparar(
            1599999, 1502103, 2024, "liquidada"
        )

@pytest.mark.parametrize(
    "estagio,total,pct_fundamental",
    [
        ("empenhada", "81320923.06", "84.60"),
        ("liquidada", "81320923.06", "84.60"),
        ("paga", "81288311.72", "84.64"),
    ],
)
async def test_amostra_dad16_mocajuba_2024_sete_contas_por_estagio(
    base, estagio, total, pct_fundamental
):
    codigo = 1504604
    amostra = {
        "12": (total, None, "declarado"),
        "12.361": ("68799916.83", pct_fundamental, "declarado"),
        "12.362": ("1311732.56", "1.61", "declarado"),
        "12.364": ("82715.35", "0.10", "declarado"),
        "12.365": ("5088757.69", "6.26", "declarado"),
        "12.366": ("435108.50", "0.54", "declarado"),
        "12.367": (None, None, "sem_linha"),
    }
    for conta, (valor, percentual, estado) in amostra.items():
        base.registros[codigo, conta] = RegistroFinanceiro(
            co_municipio=codigo,
            conta=conta,
            valor_brl=Decimal(valor) if valor is not None else None,
            estado_fonte=estado,
            participacao_percentual=(
                Decimal(percentual) if percentual is not None else None
            ),
            data_carga=date(2026, 12, 23) if estado == "declarado" else None,
            url_dca=None,
        )

    repo = AsyncMock()
    repo.carregar.return_value = base
    resposta = await GastosComparacaoService(repo).comparar(
        codigo, 1502103, 2024, estagio
    )
    contas = {
        item.conta: item for item in resposta.data.municipios[0].contas
    }

    assert len(contas) == 7
    for conta in ("12", "12.361", "12.362", "12.364", "12.365", "12.366"):
        valor, percentual, estado = amostra[conta]
        item = contas[conta]
        assert item.valor_municipal_brl == Decimal(valor)
        assert item.estado_fonte == estado
        if conta == "12":
            assert item.participacao_municipal_percentual is None
            assert item.estado_participacao == "nao_aplicavel"
        else:
            assert item.participacao_municipal_percentual == Decimal(percentual)
            assert item.estado_participacao == "disponivel"

    especial = contas["12.367"]
    assert especial.valor_municipal_brl is None
    assert especial.estado_fonte == "sem_linha"
    assert especial.participacao_municipal_percentual is None
    assert especial.estado_participacao == "sem_linha"


async def test_participacao_de_400_sobre_total_oficial_de_1000_e_40_porcento(base):
    codigo = 1504604
    base.registros[codigo, "12"] = RegistroFinanceiro(
        codigo, "12", Decimal("1000.00"), "declarado", None, None, None
    )
    base.registros[codigo, "12.361"] = RegistroFinanceiro(
        codigo, "12.361", Decimal("400.00"), "declarado",
        Decimal("40.00"), None, None
    )
    repo = AsyncMock()
    repo.carregar.return_value = base
    resposta = await GastosComparacaoService(repo).comparar(
        codigo, 1502103, 2024, "liquidada"
    )
    fundamental = next(
        item for item in resposta.data.municipios[0].contas
        if item.conta == "12.361"
    )
    assert fundamental.valor_municipal_brl == Decimal("400.00")
    assert fundamental.participacao_municipal_percentual == Decimal("40.00")
    assert fundamental.estado_participacao == "disponivel"

