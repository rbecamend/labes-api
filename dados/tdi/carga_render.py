"""Gera a carga verificada da TDI e inicializa o banco do Render."""

import argparse
import asyncio
import gzip
import hashlib
import io
import json
import os
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen

import asyncpg

from carregar import extrair, publicar


HERE = Path(__file__).resolve().parent
BASE_INEP = "https://download.inep.gov.br/informacoes_estatisticas/indicadores_educacionais"


def preparar(destino: Path, originais: Path | None = None) -> None:
    catalogo = json.loads((HERE / "referencia_dad09.json").read_text(encoding="utf-8-sig"))
    lotes = []
    with tempfile.TemporaryDirectory() as diretorio:
        for ano, referencia in sorted(catalogo.items()):
            arquivo = (originais or Path(diretorio)) / f"TDI_{ano}_MUNICIPIOS.zip"
            if originais is None:
                with urlopen(f"{BASE_INEP}/{ano}/{arquivo.name}", timeout=90) as resposta:
                    with arquivo.open("wb") as saida:
                        shutil.copyfileobj(resposta, saida)
            if hashlib.sha256(arquivo.read_bytes()).hexdigest() != referencia["zip_sha256"]:
                raise ValueError(f"SHA-256 divergente para {arquivo.name}")
            codigos = set(referencia["codigos"])
            fonte, linhas = extrair(arquivo, codigos)
            if len(linhas) != referencia["medidas"]:
                raise ValueError(f"Contagem inesperada para {arquivo.name}")
            lotes.append((fonte, linhas))
            print(f"TDI {ano}: {len(linhas)} medidas verificadas", flush=True)

    with destino.open("wb") as arquivo:
        with gzip.GzipFile(filename="", fileobj=arquivo, mode="wb", mtime=0) as compactado:
            with io.TextIOWrapper(compactado, encoding="utf-8") as saida:
                json.dump(lotes, saida, ensure_ascii=False, separators=(",", ":"), default=str)


async def inicializar(entrada: Path) -> None:
    conexao = await asyncpg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", "5432")),
        database=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASS"],
        timeout=15,
        command_timeout=60,
    )
    try:
        async with conexao.transaction():
            await conexao.execute("SELECT pg_advisory_xact_lock(73468010)")
            existe = await conexao.fetchval("SELECT to_regclass('silver.tdi_municipal')")
            if existe and await conexao.fetchval("SELECT EXISTS (SELECT 1 FROM silver.tdi_municipal)"):
                metadata = await conexao.fetchval("SELECT to_regclass('gold.tdi_carga_municipal')")
                if not metadata or not await conexao.fetchval("SELECT EXISTS (SELECT 1 FROM gold.tdi_carga_municipal)"):
                    raise ValueError("A carga TDI existente precisa dos metadados DAD10")
                print("TDI já inicializada", flush=True)
                return

            with gzip.open(entrada, "rt", encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
            codigos = {linha[0] for _, linhas in dados for linha in linhas}
            dimensao = {linha[0] for linha in await conexao.fetch("SELECT co_municipio FROM gold.dim_municipio")}
            if codigos != dimensao:
                raise ValueError("Os municípios da carga TDI diferem da dimensão do Render")
            lotes = []
            for fonte, linhas in dados:
                registros = []
                for linha in linhas:
                    if linha[6] is not None:
                        linha[6] = Decimal(linha[6])
                    registros.append(tuple(linha))
                lotes.append((fonte, registros))
            await publicar(conexao, lotes, codigos)
        print("Carga inicial TDI concluída", flush=True)
    finally:
        await conexao.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("etapa", choices=("preparar", "inicializar"))
    parser.add_argument("arquivo", type=Path)
    parser.add_argument("--originais", type=Path, help="Pasta local dos ZIPs oficiais")
    args = parser.parse_args()
    if args.etapa == "preparar":
        preparar(args.arquivo, args.originais)
    else:
        asyncio.run(inicializar(args.arquivo))
