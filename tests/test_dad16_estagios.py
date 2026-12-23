"""DAD16. Cenários sintéticos e contraprovas locais, sem depender da rede."""
import hashlib
import json
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from dados.gastos_educacao import carga_estagios as carga
from dados.gastos_educacao import estagios as m


def linha(conta="12", valor=100, estagio="liquidada", **campos):
    r = dict(cod_ibge=1504604, exercicio=2024, anexo=m.dca.ANEXO, rotulo=m.dca.ROTULO,
             coluna=m.ESTAGIOS[estagio], cod_conta="TotalDespesas",
             conta=conta + " - " + m.CONTAS[conta], valor=valor)
    return {**r, **campos}


def extrair(linhas):
    return m.extrair_par("1504604", "2024", "Mocajuba", linhas, "f" * 64)


def indice(linhas):
    return {(r["estagio"], r["conta"]): r for r in extrair(linhas)}


@pytest.fixture(scope="module")
def real():
    return m.ler(m.DOCS / m.MATRIZ)


def test_grade_e_percentuais_separados():
    dados = indice([linha(c, 100 * i if c == "12" else 25, e)
                    for i, e in enumerate(m.ESTAGIOS, 1) for c in m.CONTAS])
    assert len(dados) == 21
    for estagio, pct in zip(m.ESTAGIOS, ["25.00", "12.50", "8.33"]):
        assert dados[estagio, "12"]["participacao_pct"] == ""
        assert dados[estagio, "12.366"]["participacao_pct"] == pct
        assert dados[estagio, "12.366"]["valor_brl"] == "25.00"


def test_legado_por_padrao():
    original = m.dca.extrair("1504604", "2024", [linha(), linha(valor=90, estagio="paga")])
    assert set(original) == {"12", "12.361", "12.362", "12.364"}
    assert original["12"] == ("declarado", 10000)


@pytest.mark.parametrize("campos", [
    {"coluna": "Inscrição de Restos a Pagar Processados"},
    {"coluna": "Inscrição de Restos a Pagar Não Processados"},
    {"rotulo": "Despesas Intraorçamentárias"},
    {"cod_conta": "Intra"},
])
def test_outros_recortes_ignorados(campos):
    r = indice([linha(), linha("12.365", 12, **campos)])["liquidada", "12.365"]
    assert (r["estado"], r["valor_brl"]) == ("sem_linha", "")


def test_conciliacao_bloco():
    total = dict(linha(), conta="Despesas Exceto Intraorçamentárias")
    intra = dict(linha(valor=1000), conta="Despesas Intraorçamentárias")
    assert m.conciliar_bloco([linha(), total, intra], m.dca.COLUNA)
    with pytest.raises(ValueError):
        m.conciliar_bloco([linha(valor=99), total, intra], m.dca.COLUNA)


def test_zero_sem_valor_ausencia_e_estagio():
    d = indice([linha(), linha("12.365", 0), linha("12.366", None), linha(estagio="paga")])
    z = d["liquidada", "12.365"]
    assert (z["valor_brl"], z["estado"], z["participacao_pct"]) == ("0.00", "zero_declarado", "0.00")
    assert d["liquidada", "12.366"]["estado"] == "sem_valor"
    assert d["liquidada", "12.367"]["estado"] == "sem_linha"
    assert d["paga", "12.365"]["estado"] == "estagio_indisponivel"
    assert d["empenhada", "12"]["estado"] == "estagio_indisponivel"
    assert m.resumo([z])["declarados"] == 1


def test_anexo_vazio_e_falha():
    assert {r["estado"] for r in extrair([])} == {"anexo_sem_linhas"}
    with pytest.raises(ValueError, match="erro_consulta"):
        extrair(None)


def test_erro_no_zip_nao_publica(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.argv", ["estagios.py", "--saida", str(tmp_path),
                                    "--finbra", "a", "b", "c", "d"])
    with pytest.raises(SystemExit) as erro:
        m.main()
    assert erro.value.code == 2
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("total", [None, -1, 0])
def test_denominador_invalido(total):
    assert indice([linha(valor=total), linha("12.367", 1)])["liquidada", "12.367"]["participacao_pct"] == ""


def test_nao_arredonda_antes_do_percentual():
    assert m.percentual(1, 3) == Decimal(100) / 3
    r = indice([linha(valor=200), linha("12.361", Decimal("0.01"))])["liquidada", "12.361"]
    assert r["valor_brl"] == "0.01" and r["participacao_pct"] == "0.01"


@pytest.mark.parametrize("entrada", [
    [linha(), linha()], [linha(valor=Decimal("0.001"))], [linha(valor=True)],
    [linha(valor=2**63)], [linha(exercicio=2023)], [linha(cod_ibge=1)],
    [dict(linha(), conta="12.365 - Nome incorreto")],
])
def test_rejeita_inconsistencias(entrada):
    with pytest.raises(ValueError):
        extrair(entrada)


def test_regressao_e_integridade(real):
    a = json.loads((m.DOCS / "auditoria_dad16.json").read_bytes())
    assert a["sha256_csv"] == hashlib.sha256((m.DOCS / m.MATRIZ).read_bytes()).hexdigest()
    assert len(real) == 1848
    assert m.conferir_dad13(real) == a["dad13"]
    assert a["dad13"]["estados"] == {"declarado": 221, "sem_linha": 123, "anexo_sem_linhas": 8}
    assert m.resumo(real) == a["total"]
    assert m.agrupar(real, "estagio", "conta") == a["por_estagio_conta"]
    assert {(r["municipio"], r["exercicio"], r["conta"], r["estagio"])
            for r in real if r["estado"] == "estagio_indisponivel"} == {
        ("Cametá", "2022", "12.362", "paga"), ("Salinópolis", "2024", "12.364", "paga")}
    assert {r["municipio"] for r in real if r["estado"] == "anexo_sem_linhas"} == {"Acará", "Mocajuba"}


def test_rejeita_diferenca_financeira(real):
    copia = [dict(r) for r in real]
    next(r for r in copia if r["estagio"] == "liquidada")["valor_brl"] = "0.01"
    with pytest.raises(ValueError, match="Divergência"):
        m.conferir_dad13(copia)


@pytest.mark.parametrize("ano", ["2022", "2023", "2024", "2025"])
def test_captura_siconfi_belem(real, ano):
    linhas, _, sha = m.dca.ler_amostra("1501402", ano)
    amostra = m.extrair_par("1501402", ano, "Belém", linhas, sha)
    def projetar(grupo):
        return {(r["estagio"], r["conta"]): (r["valor_brl"], r["estado"]) for r in grupo}
    assert projetar(amostra) == projetar(r for r in real if r["ibge"] == "1501402" and r["exercicio"] == ano)


@pytest.mark.parametrize("ibge,conta,esperado", [
    ("1501402", "12.365", ["186271483.05", "173444031.47", "173019626.45"]),
    ("1500107", "12.367", ["900831.78", "900831.78", "900097.30"]),
    ("1504604", "12.365", ["5088757.69"] * 3),
    ("1504604", "12.366", ["435108.50"] * 3),
    ("1504604", "12", ["81320923.06", "81320923.06", "81288311.72"]),
])
def test_amostras_oficiais(real, ibge, conta, esperado):
    assert {r["estagio"]: r["valor_brl"] for r in real
            if (r["ibge"], r["exercicio"], r["conta"]) == (ibge, "2024", conta)} == dict(
                zip(("empenhada", "liquidada", "paga"), esperado))


def test_regressao_mocajuba(real):
    valores = {(r["ibge"], r["conta"]): Decimal(r["valor_brl"]) for r in real
               if r["estagio"] == "liquidada" and r["exercicio"] == "2024" and r["valor_brl"]}
    def pct(c):
        return m.percentual(valores[c, "12.361"], valores[c, "12"])
    media = sum(pct(c) for c in ("1502103", "1504000", "1505205")) / 3
    municipal = pct("1504604")
    assert valores["1504604", "12.361"] == Decimal("68799916.83")
    assert [m.apresentar(v) for v in (municipal, media, municipal - media)] == ["84.60", "75.99", "8.61"]


def test_recarga_real(real):
    assert carga.conferir_sqlite(real) == dict(legado=352, complemento=1496, visao=1848,
                                             recarga_identica=True)


def test_visao_e_contrato_de_filtros():
    matriz = extrair([linha(), linha("12.365", 0), linha(estagio="paga", valor=200),
                      linha("12.365", 50, "paga")])
    linhas = list(carga.registros(matriz))
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.exec_driver_sql((m.dca.PASTA / "modelo.sql").read_text(encoding="utf-8"))
        conn.execute(text("""INSERT INTO gasto_educacao_dca VALUES
            (:co_municipio,:exercicio,:conta,:estagio,:recorte_contabil,:valor_centavos,
             :estado_fonte,:url_dca,:sha256,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"""),
                     [r for r in linhas if carga.legado(r)])
        carga.carregar(conn, linhas)
        sql = carga.consulta(temporario=True)
        def consultar(estagio):
            return {r.conta: r for r in conn.execute(sql, dict(ibge=1504604, ano=2024, estagio=estagio))}
        base = consultar(None)
        assert len(base) == 7 and base["12.365"].estagio == "liquidada"
        assert base["12.365"].disponivel and base["12.365"].participacao_pct == 0
        assert not base["12.364"].disponivel and base["12.364"].valor_centavos is None
        assert consultar("paga")["12.365"].participacao_pct == 25
        with pytest.raises(IntegrityError):
            conn.execute(carga.UPSERT, next(r for r in linhas if carga.legado(r)))
        conn.execute(text("UPDATE gasto_educacao_dca SET sha256 = :sha"), dict(sha="a" * 64))
        assert consultar("paga")["12"].estado_fonte == "lote_divergente"
        assert consultar("paga")["12"].valor_centavos is None
    engine.dispose()
