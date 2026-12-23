"""DAD16 · Cobertura do Anexo I-E nos ZIPs municipais já auditados na DAD13."""
import argparse
import asyncio
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zipfile import BadZipFile

from sqlalchemy.exc import SQLAlchemyError

if __package__:
    from . import siconfi as dca
    from .finbra import ler_exportacoes
else:
    import siconfi as dca
    from finbra import ler_exportacoes

DOCS = dca.PASTA.parents[1] / "docs/gastos-educacao"
CONTAS = {
    **dca.CONTAS,
    "12.365": "Educação Infantil",
    "12.366": "Educação de Jovens e Adultos",
    "12.367": "Educação Especial",
}
ESTAGIOS = {
    "empenhada": "Despesas Empenhadas",
    "liquidada": dca.COLUNA,
    "paga": "Despesas Pagas",
}
RECORTE = "exceto_intraorcamentarias"
MATRIZ = "matriz_cobertura_dad16.csv"


def ler(arquivo):
    with arquivo.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def universo():
    linhas = ler(dca.PASTA / "universo.csv")
    nomes = {(r["ibge"], r["exercicio"]): r["municipio"] for r in linhas}
    codigos = {c for c, _ in nomes}
    if (len(codigos) != 22 or len(linhas) != 88
            or set(nomes) != {(c, str(a)) for c in codigos for a in range(2022, 2026)}):
        raise ValueError("Universo municipal incompleto ou duplicado")
    return nomes


def percentual(valor, total):
    if valor is not None and total is not None and total > 0:
        return Decimal(valor) * 100 / total
    return None


def apresentar(pct):
    return "" if pct is None else str(pct.quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


def conciliar_bloco(linhas, coluna):
    """Contraprova do recorte. Não usa somas para preencher a função 12."""
    bloco = [r for r in linhas if (r["coluna"], r["cod_conta"], r["rotulo"])
             == (coluna, "TotalDespesas", dca.ROTULO)]
    if not bloco:
        return False
    totais = [r["valor"] for r in bloco if r["conta"] == "Despesas Exceto Intraorçamentárias"]
    funcoes = [r["valor"] for r in bloco if re.match(r"^\d{2} - ", r["conta"])]
    if len(totais) != 1 or not funcoes or None in funcoes or sum(funcoes) != totais[0]:
        raise ValueError(f"Funções não conciliadas com o bloco exceto intra em {coluna}")
    return True


def extrair_par(ibge, ano, nome, linhas, sha):
    if linhas is None:
        raise ValueError(f"erro_consulta em {ibge}/{ano}")
    presentes = {r["conta"].partition(" - ")[0] for r in linhas
                 if r["coluna"] in ESTAGIOS.values() and r["rotulo"] == dca.ROTULO
                 and r["cod_conta"] == "TotalDespesas"}
    resultado = []
    for estagio, coluna in ESTAGIOS.items():
        contas = dca.extrair(ibge, ano, linhas, contas=CONTAS, coluna=coluna,
                             permitir_estagio_ausente=True)
        total = contas["12"][1]
        for conta, (estado, valor) in contas.items():
            if estado == "sem_linha" and conta in presentes:
                estado = "estagio_indisponivel"
            pct = percentual(valor, total) if conta != "12" else None
            resultado.append(dict(
                ibge=ibge, municipio=nome, exercicio=ano, conta=conta, nome_conta=CONTAS[conta],
                estagio=estagio, valor_brl="" if valor is None else f"{Decimal(valor)/100:.2f}",
                estado="zero_declarado" if valor == 0 else estado, participacao_pct=apresentar(pct),
                recorte_contabil=RECORTE, fonte="FINBRA/DCA/Siconfi", anexo=dca.ANEXO,
                coluna=coluna, identificador="siconfi-cor_TotalDespesas", linhas_anexo=len(linhas),
                sha256_zip=sha, url_dca=dca.consulta_url(ibge, ano)))
    return resultado


def conferir_dad13(matriz):
    anterior = ler(DOCS / "matriz_finbra_postgresql.csv")
    chaves = ("ibge", "exercicio", "conta")
    campos = (*chaves, "municipio", "estado", "valor_brl", "participacao_pct",
              "linhas_anexo", "sha256_zip", "url_dca")
    def projecao(registros):
        return {tuple(r[k] for k in chaves): tuple(str(r[k]) for k in campos) for r in registros}

    base = projecao(anterior)
    atuais = [r for r in matriz if r["estagio"] == "liquidada" and r["conta"] in dca.CONTAS]
    nova = projecao(atuais)
    if not len(base) == len(anterior) == len(nova) == len(atuais) == 352:
        raise ValueError("Grade DAD13 incompleta ou duplicada")
    for k, v in base.items():
        if nova.get(k) != v:
            raise ValueError(f"Divergência com a DAD13 em {k}")
    return dict(combinacoes=len(atuais), divergencias=0, estados=Counter(r["estado"] for r in atuais))


def resumo(grupo):
    estados = Counter(r["estado"] for r in grupo)
    n = estados["declarado"] + estados["zero_declarado"]
    return dict(combinacoes=len(grupo), declarados=n, zeros=estados["zero_declarado"],
                sem_linha=estados["sem_linha"], sem_valor=estados["sem_valor"],
                estagio_indisponivel=estados["estagio_indisponivel"],
                anexo_sem_linhas=estados["anexo_sem_linhas"],
                cobertura_pct=apresentar(percentual(n, len(grupo))))


def agrupar(matriz, *campos):
    grupos = defaultdict(list)
    for r in matriz:
        grupos["/".join(r[c] for c in campos)].append(r)
    return {k: resumo(g) for k, g in sorted(grupos.items())}


def gerar(zips):
    nomes = universo()
    fontes = ler_exportacoes(zips, nomes)
    matriz, hashes, vazios = [], {}, []
    blocos = 0
    for (ibge, ano), nome in nomes.items():
        linhas, sha = fontes[ibge, ano]
        hashes[ano] = sha
        if not linhas:
            vazios.append(f"{ibge}/{ano}")
        conciliados = sum(conciliar_bloco(linhas, coluna) for coluna in ESTAGIOS.values())
        if linhas and not conciliados:
            raise ValueError(f"Anexo sem layout reconhecido em {ibge}/{ano}")
        blocos += conciliados
        matriz.extend(extrair_par(ibge, ano, nome, linhas, sha))
    if len({(r["ibge"], r["exercicio"], r["conta"], r["estagio"], r["recorte_contabil"])
            for r in matriz}) != len(matriz) or len(matriz) != 1848:
        raise ValueError("Grade DAD16 incompleta ou duplicada")
    auditoria = dict(fonte="FINBRA municipal / DCA-Anexo I-E / finbra.csv", sha256_zip=hashes,
                     recorte=RECORTE, pares=len(nomes), anexos_vazios=vazios, falhas_extracao=0,
                     blocos_conciliados=blocos, duplicidades=0, dad13=conferir_dad13(matriz),
                     total=resumo(matriz), por_estagio_conta=agrupar(matriz, "estagio", "conta"))
    for campo in ("exercicio", "ibge", "estagio", "conta"):
        auditoria["por_" + campo] = agrupar(matriz, campo)
    return matriz, auditoria


def gravar(destino, matriz, auditoria):
    destino.mkdir(parents=True, exist_ok=True)
    caminho = destino / MATRIZ
    with caminho.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=matriz[0], lineterminator="\n")
        w.writeheader()
        w.writerows(matriz)
    auditoria["sha256_csv"] = hashlib.sha256(caminho.read_bytes()).hexdigest()
    (destino / "auditoria_dad16.json").write_text(
        json.dumps(auditoria, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def main():
    if __package__:
        from . import carga_estagios as carga
    else:
        import carga_estagios as carga
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--finbra", nargs=4, type=Path, required=True, help="ZIPs de 2022 a 2025")
    p.add_argument("--saida", type=Path, default=DOCS)
    p.add_argument("--env-file", type=Path, help="Conferir o PostgreSQL local usando tabelas temporárias")
    p.add_argument("--publicar-local", action="store_true", help="Persistir o complemento em silver")
    args = p.parse_args()
    if args.publicar_local and not args.env_file:
        p.error("--publicar-local exige --env-file")
    try:
        matriz, auditoria = gerar(args.finbra)
    except (OSError, BadZipFile, ValueError, KeyError, ArithmeticError, csv.Error) as erro:
        p.error(f"erro_extracao ou inconsistência, lote rejeitado ({type(erro).__name__}) {erro}")
    auditoria["sqlite"] = carga.conferir_sqlite(matriz)
    gravar(args.saida, matriz, auditoria)
    print(json.dumps(auditoria["total"]))
    if args.env_file:
        try:
            print(asyncio.run(carga.postgres(args.env_file, matriz, args.publicar_local)))
        except (OSError, SQLAlchemyError) as erro:
            p.error(f"PostgreSQL indisponível ou transação rejeitada ({type(erro).__name__})")


if __name__ == "__main__":
    main()
