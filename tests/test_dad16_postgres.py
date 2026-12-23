"""Integração local optativa. Usar DAD16_ENV_FILE com o caminho da configuração do SIE."""
import os
from decimal import Decimal

import pytest
import pytest_asyncio

from dados.gastos_educacao import carga_estagios as carga
from dados.gastos_educacao import estagios as m
from dados.gastos_educacao.consultas_estagios import consulta

pytestmark = pytest.mark.skipif(not os.getenv("DAD16_ENV_FILE"), reason="Requer DAD16_ENV_FILE local")


@pytest_asyncio.fixture
async def banco():
    engine = carga.engine_local(os.environ["DAD16_ENV_FILE"])
    try:
        async with engine.connect() as conn:
            try:
                yield conn
            finally:
                await conn.rollback()
    finally:
        await engine.dispose()


async def test_grade_postgres_e_dad13(banco):
    await banco.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    for tabela, arquivo, n in [
        ("gasto_educacao_dca", "matriz_finbra_postgresql.csv", 352),
        ("v_gasto_educacao_estagios", m.MATRIZ, 1848),
    ]:
        linhas = m.ler(m.DOCS / arquivo)
        esperadas = {(int(r["ibge"]), int(r["exercicio"]), r["conta"], r.get("estagio", "liquidada")): r
                     for r in linhas}
        dados = (await banco.exec_driver_sql(f"SELECT * FROM silver.{tabela}")).mappings().all()
        assert len(dados) == len(esperadas) == len(linhas) == n
        for r in dados:
            ref = esperadas.pop((r["co_municipio"], r["exercicio"], r["conta"], r["estagio"]))
            assert r["recorte_contabil"] == "exceto_intraorcamentarias"
            assert r["sha256"] == ref["sha256_zip"] and r["url_dca"] == ref["url_dca"]
            assert r["estado_fonte"] == ("declarado" if ref["estado"] == "zero_declarado" else ref["estado"])
            valor = Decimal(ref["valor_brl"]) * 100 if ref["valor_brl"] else None
            assert r["valor_centavos"] == valor
            if "participacao_pct" in r:
                assert m.apresentar(r["participacao_pct"]) == ref["participacao_pct"]
                assert r["disponivel"] == (valor is not None)
        assert not esperadas


async def test_contrato_postgres(banco):
    await banco.exec_driver_sql("SET TRANSACTION READ ONLY")
    for codigo, ano in m.universo():
        params = dict(ibge=int(codigo), ano=int(ano))
        filtros = (await banco.execute(consulta(filtros=True), params)).all()
        opcoes = {(r.conta, r.estagio): (r.disponivel, r.estado_fonte) for r in filtros}
        assert len(opcoes) == len(filtros) == 21
        padrao = (await banco.execute(consulta(), params)).all()
        for estagio in m.ESTAGIOS:
            valores = (await banco.execute(consulta(), dict(params, estagio=estagio))).all()
            assert len(valores) == 7 and {r.conta for r in valores} == set(m.CONTAS)
            assert all(r.estagio == estagio and opcoes[r.conta, estagio] == (r.disponivel, r.estado_fonte)
                       for r in valores)
            if estagio == "liquidada":
                assert valores == padrao


async def test_zero_ausencias_e_retificacao_em_tabelas_temporarias(banco):
    # Todas as escritas de controle ficam em pg_temp e a fixture reverte a transação.
    await banco.exec_driver_sql("SET LOCAL search_path TO pg_temp")
    await banco.exec_driver_sql("""CREATE TEMP TABLE gasto_educacao_dca
        (LIKE silver.gasto_educacao_dca INCLUDING ALL)""")
    await banco.exec_driver_sql("""INSERT INTO pg_temp.gasto_educacao_dca
        SELECT * FROM silver.gasto_educacao_dca WHERE co_municipio=1504604 AND exercicio=2024""")
    amostra = [r for r in m.ler(m.DOCS / m.MATRIZ) if r["ibge"] == "1504604" and r["exercicio"] == "2024"]
    await banco.run_sync(carga.carregar, list(carga.registros(amostra)), True)
    sql = consulta(temporario=True)

    async def ler(estagio="liquidada"):
        params = dict(ibge=1504604, ano=2024, estagio=estagio)
        return {r.conta: r for r in await banco.execute(sql, params)}

    await banco.exec_driver_sql("""UPDATE pg_temp.gasto_educacao_dca_complemento
        SET valor_centavos=0 WHERE conta='12.365' AND estagio='liquidada'""")
    await banco.exec_driver_sql("""UPDATE pg_temp.gasto_educacao_dca_complemento
        SET valor_centavos=NULL, estado_fonte='estagio_indisponivel'
        WHERE conta='12.365' AND estagio='paga'""")
    liq = await ler()
    assert liq["12.365"].disponivel and liq["12.365"].participacao_pct == 0
    assert liq["12.367"].estado_fonte == "sem_linha" and liq["12.367"].valor_centavos is None
    paga = (await ler("paga"))["12.365"]
    assert not paga.disponivel and paga.estado_fonte == "estagio_indisponivel"
    assert paga.valor_centavos is None and paga.participacao_pct is None
    await banco.exec_driver_sql("UPDATE pg_temp.gasto_educacao_dca SET valor_centavos=0 WHERE conta='12'")
    assert (await ler())["12.365"].participacao_pct is None
    await banco.exec_driver_sql("UPDATE pg_temp.gasto_educacao_dca SET sha256=repeat('f',64)")
    divergente = (await ler())["12.365"]
    assert divergente.estado_fonte == "lote_divergente" and divergente.valor_centavos is None
    assert not divergente.disponivel
