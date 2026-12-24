"""DAD17 com PostgreSQL local. A suíte só lê silver e cria objetos temporários."""
import asyncio
import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.dependencies import get_medidas_educacao_repository
from app.repositories.medidas_educacao_repository import MedidasEducacaoRepository
from dados.gastos_educacao import carga_populacao as carga
from dados.gastos_educacao import gastos_por_habitante as g
from main import app

pytestmark = pytest.mark.skipif(not os.getenv("DAD17_ENV_FILE"), reason="Requer DAD17_ENV_FILE local")
URL = "/gastos-educacao/municipios/{}/medidas"


@pytest_asyncio.fixture
async def engine():
    banco = carga.engine_local(os.environ["DAD17_ENV_FILE"])
    try:
        yield banco
    finally:
        await banco.dispose()


@pytest_asyncio.fixture
async def cliente(engine):
    repo = MedidasEducacaoRepository(async_sessionmaker(engine), asyncio.Semaphore(1))
    app.dependency_overrides[get_medidas_educacao_repository] = lambda: repo
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_medidas_educacao_repository)


@pytest.mark.parametrize("alternativa,n", [(False, 886), (True, 1189)])
async def test_recarga_temporaria(engine, alternativa, n):
    a = await carga.carregar(engine, ibge_tcu=alternativa)
    b = await carga.carregar(engine, ibge_tcu=alternativa)
    assert a == b and a["posicoes"] == 1848 and a["calculaveis"] == n
    assert a["por_ano"]["2023"] == (303 if alternativa else 0)
    with pytest.raises(ValueError, match="simulação"):
        await carga.carregar(engine, publicar=True, ibge_tcu=True)


async def test_publicacao_e_grade(engine):
    indice = g.populacoes()
    esperado = {(r["ibge"], r["exercicio"], r["conta"], r["estagio"], r["recorte_contabil"]): r
                for r in g.cruzar(g.ler(g.DOCS / g.MATRIZ), indice)}
    async with engine.begin() as conn:
        await conn.exec_driver_sql("SET TRANSACTION READ ONLY")
        await conn.exec_driver_sql("SET LOCAL search_path TO silver")
        resumo = await carga.validar(conn, indice, esperado)
        assert resumo["calculaveis"] == 886 and resumo["populacoes_validas"] == 66
        assert resumo["posicoes"] == 1848 and resumo["chaves_populacao"] == 88


async def test_zero_e_referencia_incompativel_em_copias_temporarias(engine):
    async with engine.connect() as conn:
        try:
            await conn.exec_driver_sql("SET LOCAL search_path TO pg_temp")
            await conn.exec_driver_sql("""CREATE TEMP TABLE populacao_municipal_ibge AS
                SELECT * FROM silver.populacao_municipal_ibge WHERE co_municipio=1504604 AND exercicio=2024""")
            await conn.exec_driver_sql("""CREATE TEMP TABLE despesa_teste AS
                SELECT * FROM silver.v_gasto_educacao_estagios WHERE co_municipio=1504604
                AND exercicio=2024 AND estagio='liquidada' AND conta='12'""")
            corpo = (carga.SQL / "visao_dad17.sql").read_text(encoding="utf-8")
            await conn.exec_driver_sql("CREATE TEMP VIEW teste AS " + corpo.replace(
                "silver.v_gasto_educacao_estagios", "pg_temp.despesa_teste"))
            consulta = "SELECT gasto_brl_por_habitante, estado_calculo FROM pg_temp.teste"
            await conn.exec_driver_sql("UPDATE pg_temp.despesa_teste SET valor_centavos=0")
            assert (await conn.exec_driver_sql(consulta)).one() == (0, "disponivel")
            for alteracao, estado in [
                ("populacao=0", "populacao_invalida"),
                ("populacao=NULL", "populacao_invalida"),
                ("populacao=100, ano_referencia=2022", "referencia_incompativel"),
                ("exercicio=2023", "populacao_ausente"),
            ]:
                await conn.exec_driver_sql("UPDATE pg_temp.populacao_municipal_ibge SET " + alteracao)
                assert (await conn.exec_driver_sql(consulta)).one() == (None, estado)
        finally:
            await conn.rollback()


async def test_api_88_pares(cliente):
    for (codigo, ano), p in g.populacoes().items():
        r = await cliente.get(URL.format(codigo), params=dict(ano=ano, conta="12"))
        assert r.status_code == 200
        d, = r.json()["dados"]
        assert (d["co_municipio"], d["ano"]) == (int(codigo), int(ano))
        assert d["populacao"]["habitantes"] == p["populacao"]
        if ano == "2023":
            assert d["valor"] is None and d["motivo_indisponibilidade"] == g.PENDENTE
        if ano == "2025" and codigo in {"1500206", "1504604"}:
            assert d["motivo_indisponibilidade"] == "anexo_sem_linhas"
        if ano == "2024" and codigo in {"1504604", "1501402"}:
            assert d["valor"] == ("2821.59" if codigo == "1504604" else "616.97")


async def test_api_troca_medida_serie(cliente):
    filtros = dict(conta="12.361", ano_inicio=2022, ano_fim=2025, co_municipio_comparado=1501402,
                   estagio="liquidada")
    for medida, valor in [("valor", "68799916.83"), ("participacao_percentual", 84.60),
                          ("por_habitante", "2387.15")]:
        params = dict(filtros, medida=medida)
        r = await cliente.get(URL.format(1504604), params=params)
        assert r.status_code == 200
        resposta = r.json()
        assert resposta["filtros"] == dict(params, ano=None)
        dados = resposta["dados"]
        assert [(d["co_municipio"], d["ano"]) for d in dados] == [
            (c, ano) for c in (1504604, 1501402) for ano in range(2022, 2026)]
        assert dados[2]["valor"] == valor
        assert dados[1]["disponivel"] == (medida != "por_habitante")


async def test_api_contas_e_estagios(cliente):
    esperado = {(r["conta"], r["estagio"]): r["gasto_brl_por_habitante"] or None for r in g.ler(g.SAIDA)
                if r["ibge"] == "1501402" and r["exercicio"] == "2024"}
    assert len(esperado) == 21
    for (conta, estagio), valor in esperado.items():
        r = await cliente.get(URL.format(1501402), params=dict(ano=2024, conta=conta, estagio=estagio))
        assert r.json()["dados"][0]["valor"] == valor
    for codigo, ano, conta in [(1502103, 2022, "12.362"), (1506203, 2024, "12.364")]:
        r = await cliente.get(URL.format(codigo), params=dict(ano=ano, conta=conta, estagio="paga"))
        assert r.json()["dados"][0]["motivo_indisponibilidade"] == "estagio_indisponivel"
