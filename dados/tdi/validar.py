"""Validação DAD10 em um banco novo do PostgreSQL local, preservado para revisão."""
import argparse
import asyncio
import hashlib
import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

import asyncpg
from dotenv import dotenv_values
from openpyxl import Workbook

from carregar import HEADER, HERE, carregar


def check(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return None if value is None else format(Decimal(value).normalize(), "f")


def fingerprint(rows):
    data = json.dumps(sorted(rows), ensure_ascii=False, separators=(",",":"))
    return hashlib.sha256(data.encode()).hexdigest()


async def verificar(conn, ref):
    values = await conn.fetch("SELECT * FROM gold.fato_tdi_municipal ORDER BY ano, co_municipio, localizacao, dependencia, indicador")
    summaries = {}
    samples = []
    for title, expected in ref.items():
        year = int(title)
        rows = [r for r in values if r["ano"] == year]
        facts = [[r["co_municipio"], year, r["localizacao"], r["dependencia"], r["indicador"],
                  canonical(r["taxa"]), r["disponibilidade"],
                  "--" if r["valor_original"] == "--" else canonical(r["valor_original"])] for r in rows]
        keys = {tuple(r[:5]) for r in facts}
        n = len({tuple(r[:4]) for r in facts})
        digest = fingerprint(facts)
        check(len(rows) == len(keys) == expected["medidas"], f"{year}: chaves/medidas")
        check(n == expected["registros"] and digest == expected["sha256_medidas"], f"{year}: reconciliação DAD09")
        check({r["sha256"] for r in rows} == {expected["zip_sha256"]}, f"{year}: proveniência")
        summaries[title] = dict(registros=n, medidas=len(rows), numericas=sum(r["taxa"] is not None for r in rows),
            zeros=sum(r["taxa"] == 0 for r in rows), marcadores=sum(r["valor_original"] == "--" for r in rows),
            sha256_medidas=digest)
        for case, sample in expected["amostras"].items():
            args = (year, sample["codigo"], sample["localizacao"], sample["dependencia"], sample["campo"])
            row = await conn.fetchrow("""SELECT taxa, disponibilidade, linha FROM gold.fato_tdi_municipal
                WHERE ano=$1 AND co_municipio=$2 AND localizacao=$3 AND dependencia=$4 AND indicador=$5""", *args)
            v = sample["valor"]
            rate = None if v == "--" else Decimal(str(v))
            state = "sem_taxa_publicada" if rate is None else "disponivel"
            check(row and tuple(row) == (rate,state,sample["linha"]), f"Amostra divergente: {args}")
            samples.append(dict(chave=args, caso=case, coluna=sample["coluna"], **dict(row)))
    check(sum(s["medidas"] for s in summaries.values()) == len(values), "Exercícios extras")
    for field, total in [("numericas",15567), ("zeros",472), ("marcadores",5819)]:
        check(sum(s[field] for s in summaries.values()) == total, field)
    return summaries, samples


async def snapshot(conn):
    # Inclui origem, linha física e representação original na verificação de repetição.
    result = []
    for table in ("silver.tdi_fonte","silver.tdi_municipal","gold.fato_tdi_municipal"):
        rows = await conn.fetch(f"SELECT to_jsonb(t)::text AS payload FROM {table} t ORDER BY payload")
        result.append(fingerprint([r["payload"] for r in rows]))
    return result


def zip_invalido(folder):
    year = 2025
    prefix = f"TDI_{year}_MUNICIPIOS"
    base = f"TDI_MUNICIPIOS_{year}"
    book = Workbook()
    sheet = book.active
    sheet.title = "MUNICIPIO"
    for i, field in enumerate(HEADER, 1):
        sheet.cell(9,i,field)
    sheet.append([year,"Norte","PA",1500107,"Abaetetuba","Total","Total",101]+[0]*16)
    xlsx = folder / (base+".xlsx")
    book.save(xlsx)
    files = {xlsx.name:xlsx.read_bytes(), base+".ods":b"fixture"}
    path = folder / (prefix+".zip")
    with ZipFile(path,"w") as z:
        for name,data in files.items():
            z.writestr(prefix+"/"+name,data)
        manifest = "\n".join(hashlib.md5(v).hexdigest()+" *"+k for k,v in files.items())
        z.writestr(prefix+"/MD5_"+base+".txt",manifest)
    return path


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pasta_zips", type=Path)
    parser.add_argument("--env-file", type=Path, help="Configuração DB_* do SIE local")
    parser.add_argument("--evidencia", required=True, type=Path)
    args = parser.parse_args()
    cfg = dotenv_values(args.env_file) if args.env_file else os.environ
    params = dict(host=cfg["DB_HOST"], port=int(cfg["DB_PORT"]), user=cfg["DB_USER"], password=cfg["DB_PASS"])
    check(params["host"] in ("localhost","127.0.0.1","::1"), "Validação requer PostgreSQL local")
    ref = json.loads((HERE/"referencia_dad09.json").read_text(encoding="utf8"))
    paths = [args.pasta_zips / f"TDI_{year}_MUNICIPIOS.zip" for year in ref]
    db = "dad10_validacao_"+uuid.uuid4().hex[:12]
    admin = await asyncpg.connect(database=cfg["DB_NAME"], **params)
    try:
        async with admin.transaction(readonly=True):
            dim = await admin.fetch("SELECT co_municipio,no_municipio FROM gold.dim_municipio ORDER BY 1")
        for item in ref.values():
            check([r[0] for r in dim] == item["codigos"], "Dimensão atual difere do cenário de teste DAD09")
        await admin.execute(f"CREATE DATABASE {db} TEMPLATE template0")
    finally:
        await admin.close()
    print("Destino exclusivo:",db,flush=True)
    conn = await asyncpg.connect(database=db, **params)
    try:
        await conn.execute("""CREATE SCHEMA silver; CREATE SCHEMA gold;
            CREATE TABLE gold.dim_municipio(co_municipio integer PRIMARY KEY,no_municipio text)""")
        await conn.copy_records_to_table("dim_municipio", schema_name="gold",records=dim)
        for run in (1,2):
            print("Carga",run,flush=True)
            await carregar(conn, paths, hashes={year: item["zip_sha256"] for year,item in ref.items()})
            summary,samples = await verificar(conn,ref)
            current = await snapshot(conn)
            if run == 1:
                initial = current
            check(initial == current, "Conteúdo mudou na repetição")
        with tempfile.TemporaryDirectory() as folder:
            try:
                await carregar(conn,[zip_invalido(Path(folder))])
            except ValueError as error:
                msg = str(error)
                check("valor inválido 101" in msg,msg)
            else:
                raise RuntimeError("Taxa 101 aceita")
        check(await snapshot(conn) == initial, "Carga inválida alterou dados")
        # Injeta erro no COPY depois do DELETE para testar rollback real da publicação.
        await conn.execute("""ALTER TABLE silver.tdi_municipal ADD CONSTRAINT teste_dad10_rollback
            CHECK (ano <> 2025) NOT VALID""")
        try:
            await carregar(conn, [paths[-1]])
        except asyncpg.CheckViolationError as error:
            check(error.constraint_name=="teste_dad10_rollback","Falha inesperada")
            sqlstate = error.sqlstate
        else:
            raise RuntimeError("Falha de persistência esperada")
        finally:
            await conn.execute("ALTER TABLE silver.tdi_municipal DROP CONSTRAINT teste_dad10_rollback")
        check(await snapshot(conn) == initial,"Rollback não preservou o estado válido")
        proof = dict(banco=db, origem_dimensao=cfg["DB_NAME"]+".gold.dim_municipio",
            executado_em=datetime.now(timezone.utc).isoformat(), exercicios=summary,
            amostras_sql=samples, sha256_primeira_carga=initial,sha256_segunda_carga=current,
            ordem_hashes=["silver.tdi_fonte","silver.tdi_municipal","gold.fato_tdi_municipal"],
            erro_entrada=msg,erro_sqlstate_rollback=sqlstate,estado_preservado=True)
        args.evidencia.write_text(json.dumps(proof,indent=2,ensure_ascii=False,default=str)+"\n",encoding="utf8")
        print("Reconciliação, amostras, repetição e falhas verificadas.",flush=True)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
