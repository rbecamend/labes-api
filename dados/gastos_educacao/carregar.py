"""Carga #50 do Anexo I-E para o recorte municipal do SIE."""
import argparse
import asyncio
import csv
import os
import sys
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path

from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from siconfi import PASTA, consulta_url, extrair, ler_amostra, ler_api
from finbra import ler_exportacoes

UPSERT = text("""
    INSERT INTO gasto_educacao_dca
        (co_municipio, exercicio, conta, valor_centavos, estado_fonte,
         url_dca, sha256, capturado_em, data_carga)
    VALUES (:ibge, :ano, :conta, :valor, :estado, :url, :sha, :captura, :carga)
    ON CONFLICT (co_municipio, exercicio, conta) DO UPDATE SET
        valor_centavos = excluded.valor_centavos, estado_fonte = excluded.estado_fonte,
        url_dca = excluded.url_dca, sha256 = excluded.sha256,
        capturado_em = excluded.capturado_em, data_carga = excluded.data_carga
    WHERE excluded.sha256 <> gasto_educacao_dca.sha256
      AND excluded.capturado_em > gasto_educacao_dca.capturado_em
""")


def ler_instante_captura(valor):
    try:
        instante = datetime.fromisoformat(valor)
        if instante.utcoffset() is None:
            raise ValueError("fuso horário ausente")
    except ValueError as erro:
        raise argparse.ArgumentTypeError("Informe a captura real em ISO 8601 com fuso horário") from erro
    return instante.astimezone(timezone.utc)


def selecionar(municipios, anos, amostra):
    with (PASTA / "universo.csv").open(encoding="utf-8-sig") as f:
        universo = {(r["ibge"], r["exercicio"]) for r in csv.DictReader(f)}
    if municipios and set(municipios) - {c for c, _ in universo}:
        raise ValueError("Município fora do recorte")
    if anos and set(anos) - {a for _, a in universo}:
        raise ValueError("Exercício fora do recorte")
    if amostra and municipios and set(municipios) != {"1501402"}:
        raise ValueError("A amostra preservada cobre Belém (1501402)")
    return sorted((c, a) for c, a in universo
                  if (not municipios or c in municipios) and (not anos or a in anos)
                  and (not amostra or c == "1501402"))


def preparar(conn):
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql("SET LOCAL search_path TO silver")
        conn.exec_driver_sql("SELECT pg_advisory_xact_lock(97500050)")
    conn.exec_driver_sql((PASTA / "modelo.sql").read_text(encoding="utf-8"))


def salvar(conn, ibge, ano, contas, captura, sha):
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql("SET LOCAL search_path TO silver")
        if not conn.scalar(text("SELECT 1 FROM gold.dim_municipio WHERE co_municipio=:m"),
                           {"m": int(ibge)}):
            raise ValueError("Município ausente de gold.dim_municipio")
    agora = datetime.now(timezone.utc)
    registros = [dict(ibge=int(ibge), ano=int(ano), conta=c, valor=valor,
                      estado=estado, url=consulta_url(ibge, ano), sha=sha,
                      captura=captura, carga=agora)
                 for c, (estado, valor) in sorted(contas.items())]
    conn.execute(UPSERT, registros)


async def executar(args, pares):
    exportacoes = ler_exportacoes(args.finbra, pares) if args.finbra else {}
    if args.sqlite:
        engine = create_engine(URL.create("sqlite", database=str(args.sqlite)))
    else:
        if args.env_file:
            from dotenv import dotenv_values
            cfg = dotenv_values(args.env_file)
            url = URL.create("postgresql+asyncpg", username=cfg["DB_USER"],
                             password=cfg["DB_PASS"], host=cfg["DB_HOST"],
                             port=int(cfg["DB_PORT"]), database=cfg["DB_NAME"])
        else:
            url = make_url(os.environ["DATABASE_URL"])
            if url.get_backend_name() not in ("postgres", "postgresql"):
                raise ValueError("DATABASE_URL deve indicar um PostgreSQL")
            url = url.set(drivername="postgresql+asyncpg")
        engine = create_async_engine(url)

    async def transacao(funcao, *dados):
        if args.sqlite:
            with engine.begin() as conn:
                funcao(conn, *dados)
        else:
            async with engine.begin() as conn:
                await conn.run_sync(funcao, *dados)

    falhas = 0
    try:
        await transacao(preparar)
        for ibge, ano in pares:
            try:
                leitor = ler_amostra if args.amostra else ler_api
                if exportacoes:
                    linhas, sha = exportacoes[ibge, ano]
                    captura = args.finbra_capturado_em
                else:
                    linhas, captura, sha = leitor(ibge, ano)
                contas = extrair(ibge, ano, linhas)
                await transacao(salvar, ibge, ano, contas, captura, sha)
                print(f"{ibge}/{ano}: OK ({len(linhas)} linhas no anexo)")
            except (OSError, HTTPException, ValueError, ArithmeticError, KeyError, TypeError) as erro:
                falhas += 1
                print(f"{ibge}/{ano}: falha - {erro}", file=sys.stderr)
    finally:
        if args.sqlite:
            engine.dispose()
        else:
            await engine.dispose()
    print(f"{len(pares) - falhas}/{len(pares)} pares processados; {falhas} falhas.")
    return int(falhas > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--municipio", action="append", help="Código IBGE; repetível")
    parser.add_argument("--ano", action="append", help="Exercício; repetível")
    fonte = parser.add_mutually_exclusive_group()
    fonte.add_argument("--amostra", action="store_true", help="Usar as quatro capturas de Belém")
    fonte.add_argument("--finbra", nargs="+", type=Path, help="ZIPs oficiais dos exercícios selecionados")
    parser.add_argument("--finbra-capturado-em", type=ler_instante_captura,
                        help="Instante real de extração do lote FINBRA, em ISO 8601 com fuso horário")
    destino = parser.add_mutually_exclusive_group(required=True)
    destino.add_argument("--sqlite", type=Path, help="Arquivo de conferência local")
    destino.add_argument("--env-file", type=Path, help="Configuração DB_* do PostgreSQL do SIE")
    destino.add_argument("--postgres", action="store_true", help="Conectar via DATABASE_URL")
    args = parser.parse_args()
    if bool(args.finbra) != bool(args.finbra_capturado_em):
        parser.error("Use --finbra e --finbra-capturado-em juntos")
    if args.postgres and not os.environ.get("DATABASE_URL"):
        parser.error("Defina DATABASE_URL para o destino PostgreSQL")
    try:
        pares = selecionar(args.municipio, args.ano, args.amostra)
    except ValueError as erro:
        parser.error(str(erro))
    sys.exit(asyncio.run(executar(args, pares)))
