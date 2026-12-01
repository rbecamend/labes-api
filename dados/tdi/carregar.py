"""Carga municipal TDI. Execute python carregar.py --help."""
import argparse
import asyncio
import hashlib
import json
import os
import re
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import asyncpg

HERE = Path(__file__).resolve().parent
ORIGEM = "https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-distorcao-idade-serie"
MEDIDAS = ["FUN_CAT_0", "FUN_AI_CAT_0", "FUN_AF_CAT_0"]
MEDIDAS += [f"FUN_{n:02}_CAT_0" for n in range(1, 10)]
MEDIDAS += ["MED_CAT_0"] + [f"MED_{n:02}_CAT_0" for n in range(1, 5)]
HEADER = ["NU_ANO_CENSO", "NO_REGIAO", "SG_UF", "CO_MUNICIPIO", "NO_MUNICIPIO",
          "NO_CATEGORIA", "NO_DEPENDENCIA", *MEDIDAS]
COLS = ["co_municipio", "ano", "localizacao", "dependencia", "indicador",
        "valor_original", "taxa", "disponibilidade", "sha256", "linha"]


def extrair(path, scope):
    from openpyxl import load_workbook

    match = re.fullmatch(r"TDI_(\d{4})_MUNICIPIOS\.zip", path.name)
    if not match:
        raise ValueError(f"Nome de ZIP inesperado: {path.name}")
    year = int(match[1])
    # Hash e leitura sobre os mesmos bytes, inclusive se o arquivo externo mudar.
    blob = path.read_bytes()
    sha = hashlib.sha256(blob).hexdigest()
    with ZipFile(BytesIO(blob)) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise ValueError(f"CRC inválido: {corrupt}")
        prefix = f"TDI_{year}_MUNICIPIOS/"
        sheet = f"TDI_MUNICIPIOS_{year}.xlsx"
        manifest = archive.read(prefix + f"MD5_TDI_MUNICIPIOS_{year}.txt").decode()
        expected_files = {sheet, sheet.replace(".xlsx", ".ods")}
        verified = set()
        for line in manifest.splitlines():
            digest, name = line.split(" *")
            if name not in expected_files or name in verified:
                raise ValueError(f"Manifesto inesperado: {line}")
            if hashlib.md5(archive.read(prefix + name)).hexdigest() != digest:
                raise ValueError(f"MD5 inválido: {name}")
            verified.add(name)
        if verified != expected_files:
            raise ValueError(f"Manifesto incompleto: {path.name}")
        workbook = load_workbook(BytesIO(archive.read(prefix + sheet)), read_only=True)
    records = []
    seen = set()
    try:
        rows = workbook["MUNICIPIO"].iter_rows(min_row=9, values_only=True)
        if list(next(rows)) != HEADER:
            raise ValueError(f"Cabeçalho incompatível: {sheet}")
        for line, row in enumerate(rows, 10):
            if all(v is None for v in row):
                continue
            if str(row[0]).startswith("Fonte:") and all(v is None for v in row[1:]):
                continue
            ano, _, _, code, _, loc, dep = row[:7]
            key = (code, loc, dep)
            if ano != year or type(code) is not int or len(str(code)) != 7:
                raise ValueError(f"{sheet}:{line} exercício/código inválido")
            if key in seen or loc not in {"Total","Urbana","Rural"} or dep not in {
                "Total","Pública","Federal","Estadual","Municipal","Privada"
            }:
                raise ValueError(f"{sheet}:{line} chave duplicada ou categoria inválida: {key}")
            seen.add(key)
            for field, value in zip(MEDIDAS, row[7:], strict=True):
                if value != "--" and (type(value) not in (int,float) or not 0 <= value <= 100):
                    raise ValueError(f"{sheet}:{line} {field}: valor inválido {value!r}")
                if code in scope:
                    rate = None if value == "--" else Decimal(str(value))
                    raw = "--" if rate is None else format(rate, "f")
                    state = "sem_taxa_publicada" if rate is None else "disponivel"
                    records.append((code, year, loc, dep, field, raw, rate, state, sha, line))
    finally:
        workbook.close()
    if not seen:
        raise ValueError(f"Planilha sem observações: {sheet}")
    return (year, sha, ORIGEM, path.name, prefix + sheet), records


async def carregar(conn, paths, codigos=None, hashes=None):
    dim = {r[0] for r in await conn.fetch("SELECT co_municipio FROM gold.dim_municipio")}
    scope = dim if codigos is None else set(codigos)
    if not scope or scope - dim:
        raise ValueError(f"Recorte vazio ou códigos fora da dimensão: {sorted(scope-dim)}")
    batches = [extrair(path, scope) for path in paths]
    years = [source[0] for source, _ in batches]
    if not years or len(set(years)) != len(years):
        raise ValueError("Informe exatamente um ZIP por exercício solicitado")
    if hashes is not None:
        for source, _ in batches:
            year, digest = source[:2]
            if hashes.get(str(year)) != digest:
                raise ValueError(f"SHA-256 ausente ou divergente no catálogo: {year}")
    async with conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock(73468010)")
        await publicar(conn, batches, scope)
    return {source[0]: len(rows) for source,rows in batches}


async def publicar(conn, batches, scope):
    """Publica lotes em uma transação já protegida pelo bloqueio DAD10."""
    await conn.execute((HERE / "modelo.sql").read_text(encoding="utf-8-sig"))
    for source, records in batches:
        await conn.execute("""INSERT INTO silver.tdi_fonte (ano,sha256,origem,arquivo,planilha)
            VALUES ($1,$2,$3,$4,$5) ON CONFLICT (ano,sha256) DO NOTHING""", *source)
        await conn.execute("""DELETE FROM silver.tdi_municipal
            WHERE ano=$1 AND co_municipio=ANY($2::integer[])""", source[0], list(scope))
        await conn.copy_records_to_table("tdi_municipal", schema_name="silver",
                                         columns=COLS, records=records)
        await conn.execute("""INSERT INTO silver.tdi_carga_municipal
            (co_municipio, ano, carregado_em)
            SELECT unnest($1::integer[]), $2, statement_timestamp()
            ON CONFLICT (co_municipio, ano) DO UPDATE
            SET carregado_em = EXCLUDED.carregado_em""", sorted(scope), source[0])


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zips", nargs="+", type=Path)
    parser.add_argument("--municipios", nargs="+", type=int, help="Padrão: dimensão inteira")
    parser.add_argument("--catalogo", type=Path, help="JSON por ano com zip_sha256 esperado")
    parser.add_argument("--env-file", type=Path, help="Arquivo de configuração DB_* do SIE")
    args = parser.parse_args()
    hashes = None
    if args.catalogo:
        entries = json.loads(args.catalogo.read_text(encoding="utf-8-sig"))
        hashes = {year: entry["zip_sha256"] for year, entry in entries.items()}
    if args.env_file:
        from dotenv import dotenv_values
        cfg = dotenv_values(args.env_file)
        conn = await asyncpg.connect(host=cfg["DB_HOST"], port=int(cfg["DB_PORT"]),
                                     user=cfg["DB_USER"], password=cfg["DB_PASS"], database=cfg["DB_NAME"])
    elif "DATABASE_URL" in os.environ or "PGDATABASE" in os.environ:
        conn = await asyncpg.connect(os.environ.get("DATABASE_URL"))
    else:
        parser.error("Indique --env-file, DATABASE_URL ou PGDATABASE para identificar o destino")
    try:
        print(await carregar(conn, args.zips, args.municipios, hashes))
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
