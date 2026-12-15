"""Importação dos ZIPs municipais de Despesas por Função exportados pelo FINBRA."""
import csv
import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO, TextIOWrapper
from zipfile import ZipFile

from siconfi import ANEXO, ROTULO


def ler_exportacoes(arquivos, pares):
    selecionados = set(pares)
    resultado = {}
    for arquivo in arquivos:
        blob = arquivo.read_bytes()
        sha = hashlib.sha256(blob).hexdigest()
        data_arquivo = datetime.fromtimestamp(arquivo.stat().st_mtime, timezone.utc)
        with ZipFile(BytesIO(blob)) as zipado, zipado.open("finbra.csv") as raw:
            with TextIOWrapper(raw, encoding="latin-1", newline="") as f:
                cab = [f.readline().strip() for _ in range(3)]
                ano = cab[0].removeprefix("Exercício: ")
                if cab != [f"Exercício: {ano}", "Escopo: Municípios",
                           "Tabela: Despesas por Função (Anexo I-E)"] or not ano.isdigit():
                    raise ValueError(f"Cabeçalho incompatível em {arquivo.name}")
                municipios = {c: [] for c, a in selecionados if a == ano}
                if not municipios or any((c, ano) in resultado for c in municipios):
                    raise ValueError(f"Exercício inesperado ou duplicado: {ano}")
                reader = csv.DictReader(f, delimiter=";")
                campos = {"Cod.IBGE", "UF", "Conta", "Coluna", "Identificador da Conta", "Valor"}
                if not campos.issubset(reader.fieldnames or ()):
                    raise ValueError(f"Colunas incompatíveis em {arquivo.name}")
                for r in reader:
                    ibge = r["Cod.IBGE"]
                    if ibge not in municipios:
                        continue
                    if r["UF"] != "PA":
                        raise ValueError(f"UF incompatível para {ibge}")
                    bruto = r["Valor"].strip()
                    municipios[ibge].append(dict(
                        cod_ibge=ibge, exercicio=ano, anexo=ANEXO, rotulo=ROTULO,
                        coluna=r["Coluna"], conta=r["Conta"],
                        cod_conta=r["Identificador da Conta"].removeprefix("siconfi-cor_"),
                        valor=Decimal(bruto.replace(",", ".")) if bruto else None))
                for ibge, linhas in municipios.items():
                    resultado[ibge, ano] = linhas, data_arquivo, sha
    if resultado.keys() != selecionados:
        raise ValueError("Faltam arquivos anuais para o recorte solicitado")
    return resultado
