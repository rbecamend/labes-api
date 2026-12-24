"""Carga e conciliação local da DAD17. Sem --publicar-local usa objetos temporários."""
import argparse
import asyncio
import json
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from sqlalchemy import text

if __package__:
    from . import gastos_por_habitante as g
    from .carga_estagios import engine_local
else:
    import gastos_por_habitante as g
    from carga_estagios import engine_local

SQL = Path(__file__).parent / "sql"
TABELA = "populacao_municipal_ibge"
VISAO = "v_gasto_educacao_por_habitante"
UPSERT = text("""
    INSERT INTO populacao_municipal_ibge AS p
        (co_municipio, exercicio, populacao, unidade, tipo_referencia, ano_referencia,
         data_referencia, data_malha, fonte, url, sha256, estado)
    VALUES (:codigo,:ano,:populacao,:unidade,:tipo,:ano_referencia,:referencia,:malha,
            :fonte,:url,:sha256,:estado)
    ON CONFLICT (co_municipio,exercicio) DO UPDATE SET
       populacao=excluded.populacao, unidade=excluded.unidade, tipo_referencia=excluded.tipo_referencia,
       ano_referencia=excluded.ano_referencia, data_referencia=excluded.data_referencia,
       data_malha=excluded.data_malha, fonte=excluded.fonte, url=excluded.url,
       sha256=excluded.sha256, estado=excluded.estado
    WHERE p IS DISTINCT FROM excluded
""")


def registros(indice):
    for (codigo, ano), r in indice.items():
        yield dict(r, codigo=int(codigo), ano=int(ano), unidade=r["unidade"] or "pessoas",
                   referencia=date.fromisoformat(r["data_referencia"]) if r["data_referencia"] else None,
                   malha=date.fromisoformat(r["data_malha"]) if r["data_malha"] else None)


async def assinatura(conn, tabela, ordem):
    sql = f"""SELECT encode(sha256(convert_to(string_agg(to_jsonb(t)::text, chr(10)
              ORDER BY {ordem}), 'UTF8')), 'hex') FROM {tabela} t"""
    return (await conn.exec_driver_sql(sql)).scalar_one()


async def validar(conn, indice, esperado):
    dados = (await conn.exec_driver_sql(f"SELECT * FROM {VISAO}")).mappings().all()
    vistos, contagem = set(), Counter()
    for r in dados:
        par = str(r["co_municipio"]), str(r["exercicio"])
        chave = (*par, r["conta"], r["estagio"], r["recorte_contabil"])
        if chave in vistos or chave not in esperado:
            raise ValueError(f"Chave inesperada ou repetida {chave}")
        vistos.add(chave)
        ref = esperado[chave]
        p = indice[par]
        valor = r["gasto_brl_por_habitante"]
        if valor is not None:
            contagem[par[1]] += 1
            valor = valor.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        centavos = Decimal(ref["valor_brl"]) * 100 if ref["valor_brl"] else None
        estado = "declarado" if ref["estado"] == "zero_declarado" else ref["estado"]
        metadados = (r["populacao"], r["estado_populacao"], r["ano_referencia"], r["tipo_referencia"],
                     r["fonte_populacao"], r["url_populacao"], r["sha256_populacao"],
                     r["data_referencia"], r["data_malha"])
        origem = (p["populacao"], p["estado"], p["ano_referencia"], p["tipo"], p["fonte"],
                  p["url"], p["sha256"], date.fromisoformat(p["data_referencia"]) if p["data_referencia"] else None,
                  date.fromisoformat(p["data_malha"]) if p["data_malha"] else None)
        if metadados != origem or (r["valor_centavos"], r["estado_fonte"], r["estado_calculo"], valor) != (
                centavos, estado, ref["estado_calculo"], ref["gasto_brl_por_habitante"]):
            raise ValueError(f"Divergência com a matriz offline em {chave}")
    n = (await conn.exec_driver_sql(f"SELECT count(*) FROM {TABELA}")).scalar_one()
    if vistos != esperado.keys() or n != len(indice):
        raise ValueError("Cobertura municipal divergente")
    return dict(chaves_populacao=n, populacoes_validas=sum(p["estado"] == "disponivel" for p in indice.values()),
                posicoes=len(vistos), calculaveis=sum(contagem.values()),
                por_ano={ano: contagem[ano] for ano in sorted({a for _, a in indice})},
                sha256_populacao=await assinatura(conn, TABELA, "co_municipio,exercicio"),
                sha256_visao=await assinatura(conn, VISAO, "co_municipio,exercicio,conta,estagio,recorte_contabil"))


async def carregar(engine, *, publicar=False, ibge_tcu=False):
    if publicar and ibge_tcu:
        raise ValueError("A alternativa IBGE/TCU está habilitada somente para simulação")
    indice = g.populacoes(ibge_tcu=ibge_tcu)
    matriz = g.ler(g.DOCS / g.MATRIZ)
    esperado = {(r["ibge"], r["exercicio"], r["conta"], r["estagio"], r["recorte_contabil"]): r
                for r in g.cruzar(matriz, indice)}
    ddl = (SQL / "populacao_dad17.sql").read_text(encoding="utf-8")
    corpo = (SQL / "visao_dad17.sql").read_text(encoding="utf-8")
    async with engine.begin() as conn:
        await conn.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
        await conn.exec_driver_sql("SET LOCAL TIME ZONE 'UTC'")
        identidade = (await conn.exec_driver_sql("""SELECT current_database(), current_user,
            current_setting('server_version'), count(*), count(DISTINCT co_municipio)
            FROM silver.v_gasto_educacao_estagios""")).one()
        db, usuario, versao, n, municipios = identidade
        if (db != engine.url.database or usuario != engine.url.username or municipios != 22
                or n != len(esperado) or n != len(indice)*len(g.CONTAS)*len(g.ESTAGIOS)):
            raise ValueError("Banco ou grade da DAD16 incompatível")
        if publicar:
            await conn.exec_driver_sql("SET LOCAL search_path TO silver, pg_temp")
            await conn.exec_driver_sql("SELECT pg_advisory_xact_lock(97500128)")
            criar = "CREATE OR REPLACE VIEW"
        else:
            await conn.exec_driver_sql("SET LOCAL search_path TO pg_temp, silver")
            ddl = ddl.replace("CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE")
            ddl = ddl.replace(" REFERENCES gold.dim_municipio(co_municipio)", "")
            criar = "CREATE TEMP VIEW"
        await conn.exec_driver_sql(ddl)
        await conn.execute(UPSERT, list(registros(indice)))
        await conn.exec_driver_sql(f"{criar} {VISAO} AS {corpo}")
        resultado = await validar(conn, indice, esperado)
        if not publicar:
            # Uma conexão pode ser reutilizada pelo pool na próxima simulação.
            await conn.rollback()
        return dict(postgresql=versao, ambiente="silver" if publicar else "temporario", **resultado)


async def executar(args):
    engine = engine_local(args.env_file)
    try:
        primeira = await carregar(engine, publicar=args.publicar_local, ibge_tcu=args.ibge_tcu_2023)
        segunda = await carregar(engine, publicar=args.publicar_local, ibge_tcu=args.ibge_tcu_2023)
        if primeira != segunda:
            raise ValueError("Divergência entre cargas")
        print(json.dumps(dict(primeira=primeira, segunda=segunda), indent=2))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--env-file", type=Path, required=True)
    modo = cli.add_mutually_exclusive_group()
    modo.add_argument("--publicar-local", action="store_true")
    modo.add_argument("--ibge-tcu-2023", action="store_true")
    asyncio.run(executar(cli.parse_args()))
