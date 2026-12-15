"""Conferência local da #50 em SQLite temporário. Rodar com as dependências do SIE."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from sqlalchemy import create_engine, text

from carregar import preparar, salvar
from finbra import ler_exportacoes
from siconfi import COLUNA, PASTA, extrair, ler_amostra


def carregar_e_ler(banco):
    subprocess.run([sys.executable, str(PASTA / "carregar.py"), "--amostra",
                    "--sqlite", str(banco)], check=True)
    with closing(sqlite3.connect(banco)) as conn:
        return conn.execute("SELECT * FROM gasto_educacao_dca ORDER BY exercicio, conta").fetchall()


def conferir():
    with tempfile.TemporaryDirectory() as pasta:
        banco = Path(pasta) / "qa.sqlite"
        primeira = carregar_e_ler(banco)
        segunda = carregar_e_ler(banco)
        assert len(primeira) == 16 and primeira == segunda
        with closing(sqlite3.connect(banco)) as conn:
            valores = list(conn.execute("SELECT valor_centavos FROM gasto_educacao_dca "
                                        "ORDER BY exercicio, conta"))
        esperado = (66495056807, 40555123476, 161077126, None,
                    74860274026, 43772601738, 203355068, None,
                    86284790251, 50675714427, 199176294, None,
                    98084481925, 54446120549, 164773502, None)
        assert tuple(v[0] for v in valores) == esperado

    linhas, captura, _ = ler_amostra("1501402", "2024")
    modelo = {r["conta"]: r for r in linhas if r["coluna"] == COLUNA}
    sinteticas = [dict(modelo["12 - Educação"], valor=1000),
                  dict(modelo["12.361 - Ensino Fundamental"], valor=400),
                  dict(modelo["12.362 - Ensino Médio"], valor=0)]
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        preparar(conn)
        contas = extrair("1501402", "2024", sinteticas)
        for _ in range(2):
            salvar(conn, "1501402", "2024", contas, captura, "0" * 64)
        obtido = dict(conn.execute(text("SELECT conta, valor_centavos FROM gasto_educacao_dca")).all())
        assert obtido == {"12": 100000, "12.361": 40000, "12.362": 0, "12.364": None}
        assert Decimal(obtido["12.361"]) * 100 / obtido["12"] == 40
    engine.dispose()
    print("OK: duas cargas idênticas, 16 referências conferidas e zero distinto de ausência.")


def gravar_zip_finbra(caminho, valor):
    csv = (
        "Exercício: 2024\nEscopo: Municípios\nTabela: Despesas por Função (Anexo I-E)\n"
        "Cod.IBGE;UF;Conta;Coluna;Identificador da Conta;Valor\n"
        f"1501402;PA;12 - Educação;Despesas Liquidadas;siconfi-cor_TotalDespesas;{valor}\n"
    )
    with ZipFile(caminho, "w") as arquivo:
        arquivo.writestr("finbra.csv", csv.encode("latin-1"))


def conferir_versoes_finbra():
    captura = datetime(2026, 12, 12, tzinfo=timezone.utc)
    chave = ("1501402", "2024")
    consulta = text("SELECT * FROM gasto_educacao_dca WHERE conta = '12'")
    with tempfile.TemporaryDirectory() as pasta:
        original = Path(pasta) / "original.zip"
        copia = Path(pasta) / "copia.zip"
        revisao = Path(pasta) / "revisao.zip"
        gravar_zip_finbra(original, "1000,00")
        copia.write_bytes(original.read_bytes())
        gravar_zip_finbra(revisao, "900,00")
        engine = create_engine("sqlite://")
        try:
            with engine.begin() as conn:
                preparar(conn)
                for arquivo, instante in [
                    (original, captura),
                    (copia, captura + timedelta(days=1)),
                    (revisao, captura - timedelta(days=1)),
                    (revisao, captura + timedelta(days=1)),
                ]:
                    linhas, sha = ler_exportacoes([arquivo], [chave])[chave]
                    salvar(conn, *chave, extrair(*chave, linhas), instante, sha)
                    registro = conn.execute(consulta).one()
                    if arquivo == original:
                        inicial = registro
                    elif arquivo == revisao and instante > captura:
                        assert registro.valor_centavos == 90000
                        assert registro.sha256 != inicial.sha256
                    else:
                        assert registro == inicial
        finally:
            engine.dispose()


if __name__ == "__main__":
    conferir()
    conferir_versoes_finbra()
    print("OK: cópia idêntica e captura antiga preservadas, retificação mais recente aplicada.")
