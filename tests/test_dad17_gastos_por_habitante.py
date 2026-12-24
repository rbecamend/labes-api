"""DAD17. Testes locais sem PostgreSQL nem rede."""
import shutil
from collections import Counter
from decimal import Decimal

import pytest

from dados.gastos_educacao import gastos_por_habitante as m


def test_fontes_e_periodos():
    pop = m.populacoes()
    assert len(pop) == 88
    assert Counter(p["estado"] for p in pop.values()) == {"disponivel": 66, m.PENDENTE: 22}
    for (_, ano), p in pop.items():
        assert p["url"].startswith("https://servicodados.ibge.gov.br/")
        assert len(p["sha256"]) == 64
        if ano == "2023":
            assert p["populacao"] is None and p["estado"] == m.PENDENTE
        else:
            assert p["unidade"] == "pessoas" and p["populacao"] > 0
            assert p["variavel"] == ("93" if ano == "2022" else "9324")


@pytest.mark.parametrize("arquivo", ["4714.json", "6579.json", "periodos_6579.json"])
def test_integridade(tmp_path, arquivo):
    pasta = shutil.copytree(m.FONTES, tmp_path / "ibge")
    with (pasta / arquivo).open("ab") as f:
        f.write(b" ")
    with pytest.raises(ValueError, match="SHA-256"):
        m.populacoes(pasta)


def test_csv_divergente(tmp_path):
    pasta = shutil.copytree(m.FONTES, tmp_path / "ibge")
    csv = pasta / "populacao_sie.csv"
    csv.write_bytes(csv.read_bytes().replace(b"28821", b"28822"))
    with pytest.raises(ValueError, match="CSV diverge"):
        m.populacoes(pasta)


def test_duplicidade():
    linha = dict(ibge="1504604", exercicio="2024")
    with pytest.raises(ValueError, match="duplicada"):
        m.indexar([linha, linha])


@pytest.mark.parametrize("pop", [None, 0, -1, True, "12"])
def test_denominador_invalido(pop):
    assert m.gasto_por_habitante(Decimal("12.50"), pop) is None


def test_divisao_sem_arredondamento_intermediario():
    assert m.gasto_por_habitante(Decimal("1.01"), 2) == Decimal("0.505")
    assert m.gasto_por_habitante(None, 2) is None


def test_regras_cruzamento():
    r = m.ler(m.DOCS / m.MATRIZ)[0]
    chave = r["ibge"], r["exercicio"]
    p = dict(m.populacoes()[chave], populacao=2)
    assert m.calcular(dict(r, estado="zero_declarado", valor_brl="0.00"), p) == (Decimal(0), "disponivel")
    assert m.calcular(dict(r, estado="sem_linha", valor_brl=""), p)[0] is None
    assert m.calcular(r, dict(p, exercicio="2025")) == (None, "exercicio_incompativel")
    assert m.calcular(r, None) == (None, "populacao_ausente")
    assert m.calcular(r, dict(p, unidade="alunos"))[0] is None
    with pytest.raises(ValueError, match="Município"):
        m.calcular(r, dict(p, ibge="1504604"))
    with pytest.raises(ValueError, match="duplicada"):
        list(m.cruzar([r, r], {chave: p}))
    linha, = m.cruzar([dict(r, valor_brl="1.01")], {chave: p})
    assert linha["gasto_brl_por_habitante"] == Decimal("0.51")


def test_matriz_e_amostras(tmp_path):
    arquivo = tmp_path / "saida.csv"
    linhas = m.gerar(saida=arquivo)
    originais = m.ler(m.DOCS / m.MATRIZ)
    assert len(linhas) == len(originais) == 1848
    assert m.ler(arquivo) == m.ler(m.SAIDA)
    for orig, atual in zip(originais, linhas, strict=True):
        assert all(atual[k] == orig[k] for k in atual.keys() & orig.keys())
        if atual["exercicio"] == "2023":
            assert atual["gasto_brl_por_habitante"] is None
    disponiveis = [r for r in linhas if r["gasto_brl_por_habitante"] is not None]
    assert len(disponiveis) == 886
    assert Counter(r["exercicio"] for r in disponiveis) == {"2022": 302, "2024": 308, "2025": 276}
    for codigo, valor, pop, esperado in [
        ("1504604", "81320923.06", 28821, "2821.59"),
        ("1501402", "862847902.51", 1398531, "616.97"),
    ]:
        r, = [r for r in linhas if (r["ibge"], r["exercicio"], r["conta"], r["estagio"])
              == (codigo, "2024", "12", "liquidada")]
        assert (r["valor_brl"], r["populacao"], r["gasto_brl_por_habitante"]) == (valor, pop, Decimal(esperado))
