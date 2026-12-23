"""DAD14. Dados fictícios e banco SQLite em memória, sem conexão de rede."""
import asyncio
import hashlib
import json
import sqlite3
import sys
import zipfile
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from dados.gastos_educacao import escolas_elegiveis as d


PAR = (2024, "1504604")
DCA = {PAR: "declarado", (2025, PAR[1]): "anexo_sem_linhas"}


@pytest.fixture
def escola():
    return dict(nu_ano_censo=2024, co_entidade="15000001", co_municipio=PAR[1],
                no_entidade="Fictícia", tp_dependencia=3, tp_situacao_funcionamento=1,
                qt_mat_fund=20, in_agua_potavel=0, in_acessibilidade_rampas=1, in_internet=0)


def avaliar(r, **opcoes):
    return d.classificar([r], DCA, **opcoes)[0][0]


def test_municipal_com_fundamental_e_respostas_zero(escola):
    r = avaliar(escola)
    assert r["elegivel_escolar"] and r["possui_dados_financeiros"]
    assert all(r["elegivel_comparacao_" + area] for area in d.CAMPOS)
    assert not r["motivo_inelegibilidade"]
    assert "valor_centavos" not in r


@pytest.mark.parametrize("campo,valor,motivo", [
    ("qt_mat_fund", 0, "sem_matricula_fundamental"),
    ("qt_mat_fund", None, "sem_etapa"),
    ("qt_mat_fund", -5, "matricula_invalida"),
    ("tp_dependencia", 1, "federal"),
    ("tp_dependencia", 2, "estadual"),
    ("tp_dependencia", 4, "privada"),
    ("tp_dependencia", None, "rede_invalida"),
    ("tp_situacao_funcionamento", 2, "inativa"),
    ("tp_situacao_funcionamento", None, "situacao_indeterminada"),
    ("co_municipio", "123", "municipio_invalido"),
    ("co_municipio", "1500000", "fora_recorte"),
    ("vinculos", 0, "municipio_invalido"),
    ("co_entidade", None, "inep_invalido"),
    ("co_entidade", "15abc001", "inep_invalido"),
])
def test_exclusoes(escola, campo, valor, motivo):
    r = avaliar(dict(escola, **{campo: valor}))
    assert not r["elegivel_escolar"]
    assert motivo in r["motivos_escolares"]
    assert not any(r["elegivel_comparacao_" + a] for a in d.CAMPOS)


def test_multiplas_etapas_e_situacao_nao_coletada(escola):
    escola.pop(d.SITUACAO)
    r = avaliar(dict(escola, qt_mat_inf=5, qt_mat_med=2))
    assert r["elegivel_escolar"] and r["outra_etapa_observada"]
    assert not r["campo_situacao_disponivel"]


@pytest.mark.parametrize("total,ai,af,oferta", [
    (None, 8, None, True), (None, None, 1, True), (None, 0, 0, False),
    (None, 0, None, None), (0, 2, None, None), (5, 2, 1, None),
])
def test_segmentos(escola, total, ai, af, oferta):
    r = avaliar(dict(escola, qt_mat_fund=total, qt_mat_fund_ai=ai, qt_mat_fund_af=af))
    assert r["oferece_ensino_fundamental"] is oferta


def test_mudanca_rede_e_ano_sem_financeiro(escola):
    linhas, _ = d.classificar([dict(escola, tp_dependencia=2), dict(escola, nu_ano_censo=2025)], DCA)
    a, b = linhas
    assert not a["elegivel_escolar"] and a["possui_dados_financeiros"]
    assert b["elegivel_escolar"] and not b["possui_dados_financeiros"]
    assert not b["elegivel_comparacao_infraestrutura"]
    assert b["estado_12361"] == "anexo_sem_linhas"


def test_area_independente_e_sem_indicadores(escola):
    escola.update(in_acessibilidade_rampas=None, in_internet=9, tp_rede_local=9)
    r = avaliar(escola)
    assert r["elegivel_comparacao_infraestrutura"]
    assert not r["elegivel_comparacao_acessibilidade"]
    assert not r["elegivel_comparacao_conectividade"]
    r = avaliar(dict(escola, in_agua_potavel=None))
    assert r["elegivel_escolar"] and not any(r["possui_dados_" + a] for a in d.CAMPOS)


def test_fatos_anuais_nao_multiplicam_linhas(escola):
    r = avaliar(escola, fatos={"acessibilidade": [escola, escola],
                               "conectividade": [dict(escola, nu_ano_censo=2025)]})
    assert r["motivo_inelegibilidade"] == "duplicidade_acessibilidade|sem_dados_conectividade"
    assert r["elegivel_comparacao_infraestrutura"]


def test_matriculas_por_tres_chaves(escola):
    mat = escola.copy()
    escola.pop("qt_mat_fund")
    assert avaliar(escola, matriculas=[mat])["elegivel_escolar"]
    for campo in d.CHAVE:
        outro = dict(mat, **{campo: mat[campo] + (1 if campo == "nu_ano_censo" else "1")})
        assert not avaliar(escola, matriculas=[outro])["elegivel_escolar"]
    assert not avaliar(escola, matriculas=[mat, mat])["elegivel_escolar"]


def test_duplicidade_em_quarentena(escola):
    linhas, audit = d.classificar([escola, dict(escola, tp_dependencia=2)], DCA)
    assert len(linhas) == 1 and not linhas[0]["elegivel_escolar"]
    assert "escola_duplicada" in linhas[0]["motivos_escolares"]
    assert audit["escolas"]["excedentes_duplicados"] == 1


@pytest.mark.parametrize("estado,valor,disponivel", [
    ("declarado", 0, True), ("zero_declarado", "0.00", True),
    ("sem_linha", None, False), ("sem_valor", None, False),
    ("anexo_sem_linhas", None, False),
])
def test_financeiro(escola, estado, valor, disponivel):
    conta = dict(ibge=PAR[1], exercicio=2024, conta="12.361", estado=estado, valor_centavos=valor)
    estados, _ = d.financeiro([conta, dict(conta, exercicio=2025, conta="12")], DCA)
    assert estados[2025, PAR[1]] == "sem_registro"
    assert d.classificar([escola], estados)[0][0]["elegivel_comparacao_conectividade"] is disponivel
    with pytest.raises(ValueError, match="duplicada"):
        d.financeiro([conta, conta], DCA)


def test_cli_csv_e_auditoria(tmp_path, escola, monkeypatch):
    arquivo = tmp_path / "escolas.csv"
    d.gravar(arquivo, [escola, dict(escola, nu_ano_censo=2025, tp_dependencia=2),
                       dict(escola, co_entidade="15000002", in_internet=None)])
    monkeypatch.setattr(sys, "argv", ["dad14", "--escolas", str(arquivo), "--saida", str(tmp_path)])
    d.main()
    rel = json.loads((tmp_path / "auditoria_dad14.json").read_text(encoding="utf-8"))
    assert rel["escolar"]["inep_mudanca_rede"] == ["15000001"]
    assert rel["escolar"]["por_ano"]["2022"] is None
    assert rel["escolar"]["sem_observacao_por_ano"]["2025"] == 1
    assert len(list(d.ler_csv([tmp_path / "lacunas_escola_ano.csv"]))) == 5
    assert rel["escolar"]["periodo"]["cobertura_pct_conectividade"] == 50
    assert len(list(d.ler_csv([tmp_path / "amostra_escolas_elegiveis.csv"]))) == 1
    resumo = list(d.ler_csv([tmp_path / "resumo_elegibilidade_municipal.csv"]))
    assert len(resumo) == 88 and resumo[0]["registros"] == ""
    assert [r["estado_12361"] for r in resumo if r["co_municipio"] == PAR[1]][-2:] == [
        "declarado", "anexo_sem_linhas"
    ]
    assert any(r["co_municipio"] == "1500206" and r["ano"] == "2025"
               and r["possui_dados_financeiros"] == "False" for r in resumo)


def test_projecoes_sql_sinteticas():
    sql = d.consultas()
    with sqlite3.connect(":memory:") as db:
        db.execute("ATTACH DATABASE ':memory:' AS silver")
        db.execute("ATTACH DATABASE ':memory:' AS gold")
        db.execute("CREATE TABLE gold.dim_municipio (co_municipio)")
        db.execute("INSERT INTO gold.dim_municipio VALUES (1504604), (1504604)")
        db.execute("CREATE TABLE silver.gasto_educacao_dca (co_municipio, exercicio, conta, "
                   "estado_fonte, valor_centavos, estagio, recorte_contabil)")
        assert db.execute(sql["financeiro"]).fetchall() == []
        for area, campos in d.CAMPOS.items():
            if area == "infraestrutura":
                colunas = [*d.CHAVE, "no_entidade", "no_municipio", "tp_dependencia", "tp_localizacao", *campos]
                db.execute(f'CREATE TABLE silver.infraestrutura_comum ({",".join(colunas).upper()})')
                db.execute("INSERT INTO silver.infraestrutura_comum (NU_ANO_CENSO,CO_MUNICIPIO) "
                           "VALUES (2024,1504604)")
                cur = db.execute(sql["escolas"])
                assert cur.fetchall()[0][7] == 2
            else:
                db.execute(f'CREATE TABLE gold.fato_{area} (nu_ano_censo, co_entidade, {",".join(campos)})')
                cur = db.execute(sql[area])
            assert set(campos) <= {c[0].lower() for c in cur.description}


def test_matriculas_apenas_do_catalogo():
    catalogo = [dict(schema_name="bronze", table_name="fixture", column_name=k.upper())
                for k in (*d.CHAVE, "qt_mat_fund")]
    assert '"QT_MAT_FUND"' in d.sql_matriculas(catalogo, "bronze.fixture")
    for origem in ("bronze.outra", "bronze.fixture --", "x.y.z"):
        with pytest.raises(ValueError):
            d.sql_matriculas(catalogo, origem)


def test_referencias_sem_simular_escolas(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["dad14", "--referencias", "--saida", str(tmp_path)])
    d.main()
    assert not (tmp_path / "amostra_escolas_elegiveis.csv").exists()
    rel = json.loads((tmp_path / "auditoria_dad14.json").read_text(encoding="utf-8"))
    assert rel["escolar"] is None
    assert sum(rel["contas"].values()) == 352
    assert sum(r["observacoes"] for r in rel["historico_dad06"].values()) == 13764
    assert len(rel["sem_financeiro"]) == 2


def test_postgres_simulado_somente_leitura(tmp_path, monkeypatch):
    import asyncpg

    chamadas = []

    class Conexao:
        @asynccontextmanager
        async def transaction(self, *, isolation, readonly):
            assert isolation == "repeatable_read" and readonly
            chamadas.append("inicio")
            yield
            chamadas.append("fim")

        async def fetch(self, sql):
            assert chamadas[0] == "inicio"
            chamadas.append(sql)
            if "information_schema" in sql:
                return [dict(schema_name="silver", table_name="infraestrutura_comum",
                             column_name="TP_SITUACAO_FUNCIONAMENTO", data_type="integer")]
            return []

        async def close(self):
            chamadas.append("fechada")

    async def conectar(**kwargs):
        return Conexao()

    monkeypatch.setattr(asyncpg, "connect", conectar)
    cfg = tmp_path / "teste.env"
    cfg.write_text("DB_HOST=teste\nDB_NAME=teste\nDB_USER=teste\nDB_PASS=\n")
    args = SimpleNamespace(env_file=cfg, saida=tmp_path, inspecionar=True, matriculas_pg=None)
    asyncio.run(d.postgres(args))
    assert len(list(d.ler_csv([tmp_path / "catalogo_dad14.csv"]))) == 1
    chamadas.clear()
    args.inspecionar = False
    asyncio.run(d.postgres(args))
    assert chamadas[-2:] == ["fim", "fechada"]
    assert 'i."TP_SITUACAO_FUNCIONAMENTO"' in chamadas[3]
    assert 'QT_MAT_FUND' not in chamadas[3]


def test_prioridade_do_perfil_anual(escola):
    perfil = escola.copy()
    escola.update(tp_situacao_funcionamento=2, tp_dependencia=2)
    perfil["tp_localizacao"] = 1
    diferencas = d.conciliar_perfis([escola], [perfil])
    assert diferencas[2024][d.SITUACAO] == diferencas[2024]["tp_dependencia"] == 1
    assert avaliar(escola)["elegivel_escolar"]
    with pytest.raises(ValueError, match="Divergência de chaves"):
        d.conciliar_perfis([escola], [dict(perfil, co_municipio="1500206")])


def test_cobertura_financeira_separada_do_indicador(escola):
    linhas, _ = d.classificar([escola, dict(escola, nu_ano_censo=2025)], DCA)
    resumo = d.resumo(linhas)
    for area in d.CAMPOS:
        assert resumo["cobertura_pct_" + area] == 100
        assert resumo["cobertura_comparacao_pct_" + area] == 50


def test_sem_linha_nula_e_zero_sao_diferentes(escola):
    escola.pop("qt_mat_fund")
    sem_linha = avaliar(escola, matriculas=[])
    nula = avaliar(escola, matriculas=[dict(escola, qt_mat_fund="")])
    zero = avaliar(escola, matriculas=[dict(escola, qt_mat_fund="0")])
    assert sem_linha["evidencia_etapa"] == "sem_linha_matricula"
    assert nula["evidencia_etapa"] == "sem_etapa"
    assert zero["motivos_escolares"] == "sem_matricula_fundamental"
    assert d.resumo([sem_linha, nula])["elegiveis_escolares"] is None
    assert d.resumo([zero])["municipais_ativas_zero_fund"] == 1


def test_censo_arquivos_unificados_e_separados(tmp_path, escola):
    perfis = []
    pares = {}
    for ano in d.ANOS:
        perfis.append(dict(escola, nu_ano_censo=ano, tp_localizacao=1))
        pares[ano, PAR[1]] = "Mocajuba"
        campos = (*d.CHAVE, *d.ATRIBUTOS)
        if ano < 2025:
            arquivos = {f"microdados_ed_basica_{ano}.csv": (
                *campos, *d.MATRICULAS, "in_fund", "in_fund_ai", "in_fund_af"
            )}
        else:
            arquivos = {"Tabela_Escola_2025_V2.csv": campos,
                        "Tabela_Matricula_2025_V2.csv": (*d.CHAVE, "tp_dependencia", *d.MATRICULAS)}
        valores = dict(perfis[-1], qt_mat_fund_ai=20, qt_mat_fund_af=0, in_fund=1,
                       in_fund_ai=1, in_fund_af=0)
        pacote = tmp_path / f"microdados_censo_escolar_{ano}{'_' if ano == 2025 else ''}.zip"
        with zipfile.ZipFile(pacote, "w") as z:
            manifesto = []
            for nome, colunas in arquivos.items():
                dados = (";".join(colunas) + "\n" + ";".join(str(valores.get(k, "")) for k in colunas)).encode("latin1")
                z.writestr(nome, dados)
                manifesto.append(hashlib.md5(dados, usedforsecurity=False).hexdigest() + " *" + nome)
            z.writestr("md5_microdados.txt", "\n".join(manifesto))
            z.writestr("dicionario.xlsx", b"fixture")
    mat, evidencias = d.censo_anual(tmp_path, pares, perfis)
    assert len(mat) == 4 and all(d.fundamental(r)[0] for r in mat)
    assert evidencias[2024]["divergencias_in_fund"] == 0
    assert evidencias[2025]["divergencias_in_fund"] is None
    with pytest.raises(ValueError, match="Cadastro"):
        d.censo_anual(tmp_path, pares, [dict(r, tp_dependencia=1) for r in perfis])
