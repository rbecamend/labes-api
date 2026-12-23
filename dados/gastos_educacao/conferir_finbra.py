"""Concilia os ZIPs com o PostgreSQL em modo somente leitura."""
import argparse
import asyncio
import csv
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import asyncpg
from dotenv import dotenv_values
from sqlalchemy import create_engine

from carregar import preparar, salvar
from finbra import ler_exportacoes
from siconfi import COLUNA, CONTAS, PASTA, extrair


def conferir_recarga(fontes):
    """Repete a carga em SQLite descartável e compara dados e metadados."""
    engine = create_engine("sqlite://")
    captura_teste = datetime.now(timezone.utc)
    sql = "SELECT * FROM gasto_educacao_dca ORDER BY co_municipio, exercicio, conta"
    try:
        with engine.begin() as conn:
            preparar(conn)
            for (ibge, ano), (linhas, sha) in fontes.items():
                salvar(conn, ibge, ano, extrair(ibge, ano, linhas), captura_teste, sha)
            antes = conn.exec_driver_sql(sql).all()
        with engine.begin() as conn:
            recaptura_teste = captura_teste + timedelta(seconds=1)
            for (ibge, ano), (linhas, sha) in fontes.items():
                salvar(conn, ibge, ano, extrair(ibge, ano, linhas), recaptura_teste, sha)
            depois = conn.exec_driver_sql(sql).all()
        if len(antes) != len(fontes) * len(CONTAS) or antes != depois:
            raise ValueError("A recarga na base descartável divergiu da carga inicial")
    finally:
        engine.dispose()


async def conferir(args):
    cfg = dotenv_values(args.env_file)
    with (PASTA / "universo.csv").open(encoding="utf-8-sig") as f:
        nomes = {(r["ibge"], r["exercicio"]): r["municipio"] for r in csv.DictReader(f)}
    fontes = ler_exportacoes(args.zips, nomes)
    if args.verificar_recarga:
        conferir_recarga(fontes)
    conn = await asyncpg.connect(host=cfg["DB_HOST"], port=int(cfg["DB_PORT"]),
                                 user=cfg["DB_USER"], password=cfg["DB_PASS"], database=cfg["DB_NAME"])
    sql = "SELECT * FROM silver.gasto_educacao_dca ORDER BY co_municipio, exercicio, conta"
    try:
        async with conn.transaction(readonly=True):
            registros = await conn.fetch(sql)
    finally:
        await conn.close()
    gravado = {(str(r["co_municipio"]), str(r["exercicio"]), r["conta"]): r for r in registros}
    esperadas = {(ibge, ano, conta) for ibge, ano in nomes for conta in CONTAS}
    if gravado.keys() != esperadas:
        raise ValueError("A tabela não contém exatamente as contas do universo esperado")
    saida = []
    for (ibge, ano), nome in nomes.items():
        linhas, sha = fontes[ibge, ano]
        base = [r for r in linhas if r["coluna"] == COLUNA and r["cod_conta"] == "TotalDespesas"]
        total = gravado[ibge, ano, "12"]["valor_centavos"]
        for conta, titulo in CONTAS.items():
            reg = gravado[ibge, ano, conta]
            valores = [r["valor"] for r in base if r["conta"] == f"{conta} - {titulo}"]
            if len(valores) > 1:
                raise ValueError(f"Conta duplicada na fonte para {ibge}/{ano}/{conta}")
            valor = valores[0] if valores else None
            estado = ("anexo_sem_linhas" if not linhas else "sem_linha" if not valores
                      else "sem_valor" if valor is None else "declarado")
            esperado = (estado, sha, None if valor is None else valor * 100)
            obtido = (reg["estado_fonte"], reg["sha256"], reg["valor_centavos"])
            if obtido != esperado:
                raise ValueError(f"Divergência entre FINBRA e PostgreSQL em {ibge}/{ano}/{conta}")
            pct = None
            if conta != "12" and total and total > 0 and valor is not None:
                pct = (valor * 10000 / total).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            saida.append(dict(ibge=ibge, municipio=nome, exercicio=ano, conta=conta,
                              estado="zero_declarado" if valor == 0 else estado,
                              valor_brl=None if valor is None else f"{valor:.2f}", participacao_pct=pct,
                              linhas_anexo=len(linhas), sha256_zip=sha, data_carga=reg["data_carga"].isoformat(),
                              url_dca=reg["url_dca"]))
    with args.saida.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=saida[0])
        w.writeheader()
        w.writerows(saida)
    print(f"{len(saida)} células conciliadas com o PostgreSQL em modo somente leitura.")
    if args.verificar_recarga:
        print("Recarga idêntica confirmada na base SQLite descartável.")
    for ano in sorted({r["exercicio"] for r in saida}):
        sub = [r for r in saida if r["exercicio"] == ano]
        print(ano, Counter(r["estado"] for r in sub), [r["municipio"] for r in sub if
              r["conta"] == "12" and r["estado"] != "declarado"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", required=True, type=Path)
    parser.add_argument("--saida", required=True, type=Path, help="CSV de conferência a gravar")
    parser.add_argument("--verificar-recarga", action="store_true",
                        help="Repetir a carga em SQLite descartável, sem escrever no PostgreSQL")
    parser.add_argument("zips", nargs="+", type=Path)
    asyncio.run(conferir(parser.parse_args()))
