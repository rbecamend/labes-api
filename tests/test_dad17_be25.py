"""Contratos HTTP e metodologia, sem rede nem banco externo."""
import shutil
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.dependencies import get_medidas_educacao_repository
from app.services.medidas_educacao_service import referencia_por_habitante
from dados.gastos_educacao import gastos_por_habitante as g
from main import app

URL = "/gastos-educacao/municipios/1504604/medidas"


def test_portaria_e_contraprovas(tmp_path):
    anual = g.populacoes()
    alternativa = g.populacoes(ibge_tcu=True)
    assert len(alternativa) == 88
    for k, p in alternativa.items():
        if k[1] != "2023":
            assert anual[k] == p
        else:
            assert anual[k]["populacao"] is None
            assert p["tipo"] == "ibge_tcu" and p["ano_referencia"] == 2022
            assert p["data_referencia"] == "2022-07-31" and p["data_malha"] == "2023-04-30"
            assert p["populacao"] > 0 and p["tabela_sidra"] == ""
    linhas = g.gerar(saida=tmp_path / "alternativa.csv", ibge_tcu=True)
    assert len(linhas) == 1848
    validas = [r for r in linhas if r["estado_calculo"] == "disponivel"]
    assert len(validas) == 1189
    assert sum(r["exercicio"] == "2023" for r in validas) == 303
    for ibge, valor, pop, resultado in [
        ("1504604", "80367001.92", 27198, "2954.89"),
        ("1501402", "748602740.26", 1303403, "574.34"),
    ]:
        r, = [r for r in validas if (r["ibge"], r["exercicio"], r["conta"], r["estagio"])
              == (ibge, "2023", "12", "liquidada")]
        assert (r["valor_brl"], r["populacao"], r["gasto_brl_por_habitante"]) == (valor, pop, Decimal(resultado))


def test_integridade_portaria_e_ano(tmp_path):
    pasta = shutil.copytree(g.FONTES, tmp_path / "ibge")
    with (pasta / "pr870_2023.csv").open("ab") as f:
        f.write(b" ")
    with pytest.raises(ValueError, match="SHA-256"):
        g.populacoes(pasta, ibge_tcu=True)
    p = g.populacoes()[("1504604", "2024")]
    d = dict(ibge="1504604", exercicio="2024", estado="declarado", valor_brl="1")
    assert g.calcular(d, dict(p, ano_referencia=2022)) == (None, "referencia_incompativel")


def test_media_sem_ponderacao_ou_arredondamento_previo():
    pares = {1: Decimal(99), 2: Decimal(0), 3: Decimal("2.017"), 4: None}
    assert referencia_por_habitante(1, pares) == (Decimal("1.0085"), [2, 3])
    assert referencia_por_habitante(1, {1: Decimal(10), 2: None}) == (None, [])


@pytest.fixture
def cliente():
    repo = AsyncMock()
    app.dependency_overrides[get_medidas_educacao_repository] = lambda: repo
    try:
        with TestClient(app) as http:
            yield http, repo
    finally:
        app.dependency_overrides.pop(get_medidas_educacao_repository)


def registro(**campos):
    linha = dict(co_municipio=1504604, exercicio=2024, valor_centavos=101, populacao=2,
                 participacao_pct=Decimal("1.015"), gasto_brl_por_habitante=Decimal("0.505"),
                 estado_calculo="disponivel", estado_fonte="declarado", estado_populacao="disponivel",
                 unidade_populacao="pessoas", ano_referencia=2024, data_referencia=None, data_malha=None,
                 tipo_referencia="estimativa", fonte_populacao="IBGE", url_populacao="ibge",
                 sha256_populacao="a" * 64, url_dca="dca")
    return {**linha, **campos}


@pytest.mark.parametrize("medida,esperado", [("valor", "1.01"), ("participacao_percentual", 1.02),
                                             ("por_habitante", "0.51")])
def test_apresentacao(cliente, medida, esperado):
    http, repo = cliente
    repo.buscar.return_value = [registro()]
    r = http.get(URL, params=dict(ano=2024, conta="12.365", medida=medida))
    assert r.status_code == 200 and r.json()["dados"][0]["valor"] == esperado


def test_zero_e_ausencia(cliente):
    http, repo = cliente
    repo.buscar.return_value = [registro(valor_centavos=0, gasto_brl_por_habitante=Decimal(0))]
    params = dict(ano=2024, conta="12")
    d = http.get(URL, params=params).json()["dados"][0]
    assert d["valor"] == "0.00" and d["disponivel"]
    for estado in ("anexo_sem_linhas", "sem_linha", "estagio_indisponivel", "sem_valor"):
        repo.buscar.return_value = [registro(estado_fonte=estado, valor_centavos=None,
                                             gasto_brl_por_habitante=None)]
        d = http.get(URL, params=params).json()["dados"][0]
        assert d["valor"] is None and not d["disponivel"] and d["motivo_indisponibilidade"] == estado


@pytest.mark.parametrize("parametros", [
    {}, {"ano": 2024, "ano_inicio": 2023}, {"ano_inicio": 2024, "ano_fim": 2023},
    {"ano": 2024, "ibge_tcu": True}, {"ano": 2024, "estagio": "restos"},
    {"ano": 2024, "conta": "12.368"}, {"ano": 2024, "medida": "alunos"},
])
def test_filtros_invalidos(cliente, parametros):
    http, repo = cliente
    assert http.get(URL, params={"conta": "12", **parametros}).status_code == 422
    repo.buscar.assert_not_called()


def test_falhas(cliente):
    http, repo = cliente
    params = dict(ano=2024, conta="12")
    repo.buscar.return_value = []
    assert http.get(URL, params=params).status_code == 404
    repo.buscar.return_value = [registro(), registro()]
    assert http.get(URL, params=params).status_code == 503
    repo.buscar.side_effect = SQLAlchemyError()
    assert http.get(URL, params=params).status_code == 503
