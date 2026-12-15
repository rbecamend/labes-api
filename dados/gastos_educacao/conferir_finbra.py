"""Concilia os ZIPs com a tabela local e verifica a repetição da #50."""
import argparse
import asyncio
import csv
import subprocess
import sys
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import asyncpg
from dotenv import dotenv_values

PASTA = Path(__file__).resolve().parent
CARGA = PASTA

from finbra import ler_exportacoes
from siconfi import COLUNA, CONTAS


async def conferir(args):
    cfg = dotenv_values(args.env_file)
    with (CARGA / "universo.csv").open(encoding="utf-8-sig") as f:
        nomes = {(r["ibge"], r["exercicio"]): r["municipio"] for r in csv.DictReader(f)}
    fontes = ler_exportacoes(args.zips, nomes)
    conn = await asyncpg.connect(host=cfg["DB_HOST"], port=int(cfg["DB_PORT"]),
                                 user=cfg["DB_USER"], password=cfg["DB_PASS"], database=cfg["DB_NAME"])
    sql = "SELECT * FROM silver.gasto_educacao_dca ORDER BY co_municipio, exercicio, conta"
    try:
        antes = await conn.fetch(sql)
        subprocess.run([sys.executable, str(CARGA / "carregar.py"), "--env-file",
                        str(args.env_file), "--finbra", *map(str, args.zips)], check=True)
        depois = await conn.fetch(sql)
        assert antes == depois, "A repetição alterou o conteúdo da tabela"
    finally:
        await conn.close()
    gravado = {(str(r["co_municipio"]), str(r["exercicio"]), r["conta"]): r for r in depois}
    saida = []
    for (ibge, ano), nome in nomes.items():
        linhas, _, sha = fontes[ibge, ano]
        base = [r for r in linhas if r["coluna"] == COLUNA and r["cod_conta"] == "TotalDespesas"]
        total = gravado[ibge, ano, "12"]["valor_centavos"]
        for conta, titulo in CONTAS.items():
            reg = gravado[ibge, ano, conta]
            valores = [r["valor"] for r in base if r["conta"] == f"{conta} - {titulo}"]
            assert len(valores) <= 1
            valor = valores[0] if valores else None
            estado = ("anexo_sem_linhas" if not linhas else "sem_linha" if not valores
                      else "sem_valor" if valor is None else "declarado")
            assert reg["estado_fonte"] == estado and reg["sha256"] == sha
            assert reg["valor_centavos"] == (None if valor is None else valor * 100)
            pct = None
            if conta != "12" and total and total > 0 and valor is not None:
                pct = (valor * 10000 / total).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            saida.append(dict(ibge=ibge, municipio=nome, exercicio=ano, conta=conta,
                              estado="zero_declarado" if valor == 0 else estado,
                              valor_brl=None if valor is None else f"{valor:.2f}", participacao_pct=pct,
                              linhas_anexo=len(linhas), sha256_zip=sha, data_carga=reg["data_carga"].isoformat(),
                              url_dca=reg["url_dca"]))
    assert len(saida) == 352
    with args.saida.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=saida[0])
        w.writeheader()
        w.writerows(saida)
    print("Reexecução idêntica e 352 células conciliadas.")
    for ano in sorted({r["exercicio"] for r in saida}):
        sub = [r for r in saida if r["exercicio"] == ano]
        print(ano, Counter(r["estado"] for r in sub), [r["municipio"] for r in sub if
              r["conta"] == "12" and r["estado"] != "declarado"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", required=True, type=Path)
    parser.add_argument("--saida", required=True, type=Path, help="CSV de conferência a gravar")
    parser.add_argument("zips", nargs="+", type=Path)
    asyncio.run(conferir(parser.parse_args()))
