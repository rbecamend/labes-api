"""Carga aditiva DAD16. A tabela de liquidadas é apenas lida no PostgreSQL."""
from decimal import Decimal

from dotenv import dotenv_values
from sqlalchemy import URL, create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

if __package__:
    from . import siconfi as dca
    from .consultas_estagios import SQL, consulta
else:
    import siconfi as dca
    from consultas_estagios import SQL, consulta

VISAO = "v_gasto_educacao_estagios"
ORIGEM = "gasto_educacao_dca"
COMPLEMENTO = "gasto_educacao_dca_complemento"
CAMPOS = ("co_municipio", "exercicio", "conta", "estagio", "recorte_contabil",
          "valor_centavos", "estado_fonte", "sha256", "url_dca")
PROJECAO = ", ".join(CAMPOS)

UPSERT = text("""
    INSERT INTO gasto_educacao_dca_complemento
        (co_municipio, exercicio, conta, estagio, recorte_contabil, valor_centavos, estado_fonte, sha256)
    VALUES (:co_municipio, :exercicio, :conta, :estagio, :recorte_contabil,
            :valor_centavos, :estado_fonte, :sha256)
    ON CONFLICT (co_municipio, exercicio, conta, estagio, recorte_contabil) DO UPDATE SET
        valor_centavos = excluded.valor_centavos, estado_fonte = excluded.estado_fonte,
        sha256 = excluded.sha256, data_carga = CURRENT_TIMESTAMP
    WHERE gasto_educacao_dca_complemento.sha256 <> excluded.sha256
""")


def registros(matriz):
    for r in matriz:
        valor = r["valor_brl"]
        yield dict(co_municipio=int(r["ibge"]), exercicio=int(r["exercicio"]), conta=r["conta"],
                   estagio=r["estagio"], recorte_contabil=r["recorte_contabil"],
                   valor_centavos=int(Decimal(valor) * 100) if valor else None,
                   estado_fonte="declarado" if r["estado"] == "zero_declarado" else r["estado"],
                   sha256=r["sha256_zip"], url_dca=r["url_dca"])


def legado(r):
    return r["estagio"] == "liquidada" and r["conta"] in dca.CONTAS


def conferir(conn, tabela, esperados):
    sql = f"SELECT {PROJECAO} FROM {tabela} ORDER BY 1,2,3,4,5"
    obtidos = [tuple(r) for r in conn.exec_driver_sql(sql)]
    if obtidos != sorted(tuple(r[k] for k in CAMPOS) for r in esperados):
        raise ValueError(f"Divergência de chaves, recortes, valores, estados ou fontes em {tabela}")


def carregar(conn, linhas, temporario=False):
    base = [r for r in linhas if legado(r)]
    novos = [r for r in linhas if not legado(r)]
    conferir(conn, ORIGEM, base)
    ddl = (SQL / "complemento_dad16.sql").read_text(encoding="utf-8")
    corpo_visao = (SQL / "visao_dad16.sql").read_text(encoding="utf-8")
    criar = "CREATE VIEW IF NOT EXISTS"
    if temporario:
        ddl = ddl.replace("CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE")
        criar = "CREATE TEMP VIEW"
    elif conn.dialect.name == "postgresql":
        criar = "CREATE OR REPLACE VIEW"
    conn.exec_driver_sql(ddl)
    conn.exec_driver_sql(f"{criar} {VISAO} AS {corpo_visao}")
    sql = f"SELECT * FROM {COMPLEMENTO} ORDER BY 1,2,3,4,5"
    conn.execute(UPSERT, novos)
    antes = conn.exec_driver_sql(sql).all()
    recarga = conn.execute(UPSERT, novos)
    if recarga.rowcount > 0 or conn.exec_driver_sql(sql).all() != antes:
        raise ValueError("Recarga alterou os dados ou metadados")
    conferir(conn, VISAO, linhas)
    conferir(conn, ORIGEM, base)
    parametros = {"ibge": base[0]["co_municipio"], "ano": base[0]["exercicio"]}
    for filtros, quantidade in ((False, 7), (True, 21)):
        stmt = consulta(filtros=filtros, temporario=temporario or conn.dialect.name == "sqlite")
        resultado = conn.execute(stmt, parametros).all()
        if len(resultado) != quantidade or (not filtros and any(
                r.estagio != "liquidada" for r in resultado)):
            raise ValueError("Contrato de leitura inconsistente")
    return dict(legado=len(base), complemento=len(antes), visao=len(linhas), recarga_identica=True)


def conferir_sqlite(matriz):
    """Simula a base pré-existente apenas em memória, com o DDL original."""
    linhas = list(registros(matriz))
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as conn:
            conn.exec_driver_sql((dca.PASTA / "modelo.sql").read_text(encoding="utf-8"))
            marcadores = ", ".join(":" + k for k in CAMPOS)
            conn.execute(text(f"INSERT INTO {ORIGEM} ({PROJECAO}, capturado_em, data_carga) "
                              f"VALUES ({marcadores}, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"),
                         [r for r in linhas if legado(r)])
            return carregar(conn, linhas)
    finally:
        engine.dispose()


def engine_local(env_file):
    cfg = dotenv_values(env_file)
    if cfg["DB_HOST"] not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Somente o PostgreSQL local do SIE é permitido")
    host = "127.0.0.1" if cfg["DB_HOST"] == "localhost" else cfg["DB_HOST"]
    url = URL.create("postgresql+asyncpg", username=cfg["DB_USER"], password=cfg["DB_PASS"],
                     host=host, port=int(cfg["DB_PORT"]), database=cfg["DB_NAME"])
    return create_async_engine(url, connect_args={"timeout": 8})


async def postgres(env_file, matriz, publicar=False):
    engine = engine_local(env_file)
    try:
        async with engine.begin() as conn:
            await conn.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
            await conn.exec_driver_sql("SET LOCAL search_path TO silver")
            if publicar:
                await conn.exec_driver_sql("SELECT pg_advisory_xact_lock(97500127)")
                await conn.exec_driver_sql("LOCK TABLE silver.gasto_educacao_dca IN SHARE MODE")
            else:
                await conn.exec_driver_sql("SET LOCAL search_path TO pg_temp, silver")
            return await conn.run_sync(carregar, list(registros(matriz)), not publicar)
    finally:
        # A conexão descartada leva consigo a tabela e a visão temporárias.
        await engine.dispose()
