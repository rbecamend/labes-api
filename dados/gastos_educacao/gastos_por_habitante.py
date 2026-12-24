"""DAD17. Integração offline da DAD16 com a população municipal do IBGE."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

if __package__:
    from .estagios import CONTAS, DOCS, ESTAGIOS, MATRIZ, RECORTE, ler, universo
else:
    from estagios import CONTAS, DOCS, ESTAGIOS, MATRIZ, RECORTE, ler, universo

FONTES = Path(__file__).resolve().parent / "ibge_populacao"
SAIDA = DOCS / "matriz_gastos_por_habitante_dad17.csv"
TABELAS = {
    "4714": ("93", "População residente", {"2022"}, "censo"),
    "6579": ("9324", "População residente estimada", {"2024", "2025"}, "estimativa"),
}
PENDENTE = "sem_referencia_anual_validada"


def indexar(linhas):
    indice = {}
    for r in linhas:
        chave = r["ibge"], r["exercicio"]
        if chave in indice:
            raise ValueError(f"População duplicada em {chave}")
        indice[chave] = r
    return indice


def portaria(pasta, nomes):
    meta = json.loads((pasta / "pr870_2023.json").read_bytes())
    arquivo = pasta / "pr870_2023.csv"
    if hashlib.sha256(arquivo.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError("SHA-256 divergente na Portaria PR-870")
    if (meta["referencia"], meta["malha"], meta["unidade"]) != ("2022-07-31", "2023-04-30", "pessoas"):
        raise ValueError("Referência incompatível na Portaria PR-870")
    linhas = []
    for r in ler(arquivo):
        codigo = r["ibge"]
        if (nomes.get((codigo, "2023")) != r["municipio"] or int(r["populacao"]) <= 0
                or r["pagina"] not in {"74", "75"}):
            raise ValueError(f"Registro incompatível na Portaria PR-870 em {codigo}")
        linhas.append(dict(ibge=codigo, municipio=r["municipio"], exercicio="2023",
                           populacao=int(r["populacao"]), tabela_sidra="", variavel="",
                           indicador="População residente", estado="disponivel", unidade="pessoas",
                           tipo="ibge_tcu", ano_referencia=2022, data_referencia=meta["referencia"],
                           data_malha=meta["malha"], fonte=meta["fonte"], url=meta["url"],
                           sha256=meta["sha256"]))
    indice = indexar(linhas)
    if set(indice) != {k for k in nomes if k[1] == "2023"}:
        raise ValueError("Portaria PR-870 incompleta")
    return indice


def populacoes(pasta=FONTES, *, ibge_tcu=False):
    fontes = json.loads((pasta / "fontes.json").read_bytes())["fontes"]

    def ler_json(nome):
        dados = (pasta / nome).read_bytes()
        if hashlib.sha256(dados).hexdigest() != fontes[nome]["sha256"]:
            raise ValueError(f"SHA-256 divergente em {nome}")
        return json.loads(dados)

    periodos = {r["id"] for r in ler_json("periodos_6579.json")}
    if "2023" in periodos or not {"2024", "2025"} <= periodos:
        raise ValueError("Revisar períodos da tabela 6579")
    nomes = universo()
    oficiais = {}
    for tabela, (variavel, indicador, anos, tipo) in TABELAS.items():
        arquivo = tabela + ".json"
        dado, = ler_json(arquivo)
        resultado, = dado["resultados"]
        if ((dado["id"], dado["variavel"], dado["unidade"]) != (variavel, indicador, "Pessoas")
                or resultado["classificacoes"]):
            raise ValueError(f"Metadados incompatíveis em {arquivo}")
        for item in resultado["series"]:
            local, serie = item["localidade"], item["serie"]
            codigo = local["id"]
            if local["nivel"]["id"] != "N6" or set(serie) != anos:
                raise ValueError(f"Nível ou ano incompatível em {arquivo}")
            for ano, valor in serie.items():
                chave = codigo, ano
                if chave in oficiais:
                    raise ValueError(f"População duplicada em {chave}")
                oficiais[chave] = dict(ibge=codigo, municipio=local["nome"].removesuffix(" - PA"),
                                       exercicio=ano, populacao=valor, tabela_sidra=tabela,
                                       variavel=variavel, indicador=indicador, unidade="pessoas",
                                       estado="disponivel")

    derivada = indexar(ler(pasta / "populacao_sie.csv"))
    if derivada.keys() != nomes.keys():
        raise ValueError("Município ou exercício fora da grade do SIE")
    for chave, nome in nomes.items():
        codigo, ano = chave
        if ano == "2023":
            esperado = dict(ibge=codigo, municipio=nome, exercicio=ano, populacao="",
                            tabela_sidra="", variavel="", indicador="", unidade="", estado=PENDENTE)
            arquivo, tipo = "periodos_6579.json", "sem_referencia"
        else:
            esperado = oficiais.get(chave)
            if not esperado or esperado["municipio"] != nome:
                raise ValueError(f"Vínculo IBGE incompatível em {chave}")
            tabela = esperado["tabela_sidra"]
            arquivo, tipo = tabela + ".json", TABELAS[tabela][3]
        if derivada[chave] != esperado:
            raise ValueError(f"CSV diverge do IBGE em {chave}")
        bruto = esperado["populacao"]
        pessoas = int(bruto) if bruto.isdecimal() else None
        estado = esperado["estado"]
        if estado == "disponivel" and not (pessoas and pessoas > 0):
            estado = "populacao_invalida"
        derivada[chave] = dict(esperado, populacao=pessoas, estado=estado, tipo=tipo,
                               url=fontes[arquivo]["url"], sha256=fontes[arquivo]["sha256"])
        derivada[chave].update(ano_referencia=None if ano == "2023" else int(ano),
                               data_referencia=None, data_malha=None,
                               fonte="SIDRA 6579 (períodos)" if ano == "2023"
                               else f"SIDRA {esperado['tabela_sidra']} / {esperado['variavel']}")
    if ibge_tcu:
        derivada.update(portaria(pasta, nomes))
    return derivada


def gasto_por_habitante(valor_brl: Decimal | None, populacao: int | None) -> Decimal | None:
    """Valor nominal em reais. Arredondar somente ao apresentar."""
    if valor_brl is None or type(populacao) is not int or populacao <= 0:
        return None
    return valor_brl / populacao


def calcular(despesa, pop):
    if pop is None:
        return None, "populacao_ausente"
    if despesa["ibge"] != pop["ibge"]:
        raise ValueError("Município incompatível")
    if despesa["exercicio"] != pop["exercicio"]:
        return None, "exercicio_incompativel"
    if pop["estado"] != "disponivel":
        return None, pop["estado"]
    if pop["unidade"] != "pessoas":
        return None, "unidade_incompativel"
    if pop.get("ano_referencia") != int(despesa["exercicio"]) and not (
        despesa["exercicio"] == "2023" and pop["tipo"] == "ibge_tcu"
        and pop.get("ano_referencia") == 2022 and pop.get("data_referencia") == "2022-07-31"
        and pop.get("data_malha") == "2023-04-30"
    ):
        return None, "referencia_incompativel"
    if despesa["estado"] not in {"declarado", "zero_declarado"} or despesa["valor_brl"] in ("", None):
        return None, "despesa_indisponivel"
    valor = Decimal(despesa["valor_brl"])
    resultado = gasto_por_habitante(valor, pop["populacao"])
    return (resultado, "disponivel") if resultado is not None else (None, "populacao_invalida")


def cruzar(despesas, indice):
    vistos = set()
    for r in despesas:
        par = r["ibge"], r["exercicio"]
        chave = (*par, r["conta"], r["estagio"], r["recorte_contabil"])
        if chave in vistos:
            raise ValueError(f"Chave financeira duplicada em {chave}")
        vistos.add(chave)
        if r["conta"] not in CONTAS or r["estagio"] not in ESTAGIOS or r["recorte_contabil"] != RECORTE:
            raise ValueError(f"Recorte incompatível em {chave}")
        pop = indice.get(par)
        valor, estado = calcular(r, pop)
        campos = {k: r[k] for k in ("ibge", "municipio", "exercicio", "conta", "nome_conta",
                                    "estagio", "recorte_contabil", "estado", "valor_brl")}
        yield dict(campos, populacao=pop["populacao"] if pop else None,
                   estado_populacao=pop["estado"] if pop else "populacao_ausente",
                   tabela_sidra=pop["tabela_sidra"] if pop else "",
                   variavel=pop["variavel"] if pop else "",
                   tipo_referencia=pop["tipo"] if pop else "",
                   unidade_populacao=pop["unidade"] if pop else "",
                   gasto_brl_por_habitante=None if valor is None else valor.quantize(
                       Decimal("0.01"), rounding=ROUND_HALF_UP),
                   estado_calculo=estado)


def gerar(pasta=FONTES, saida=SAIDA, *, ibge_tcu=False):
    indice = populacoes(pasta, ibge_tcu=ibge_tcu)
    dados = ler(DOCS / MATRIZ)
    if {(r["ibge"], r["exercicio"]) for r in dados} != indice.keys():
        raise ValueError("Grade financeira incompatível com o universo populacional")
    linhas = list(cruzar(dados, indice))
    if ibge_tcu:
        if saida.resolve() == SAIDA.resolve():
            raise ValueError("Use --saida diferente da matriz padrão para a alternativa")
        for r in linhas:
            p = indice[r["ibge"], r["exercicio"]]
            r.update({k: p[k] for k in ("ano_referencia", "data_referencia", "data_malha", "fonte")})
    if len(linhas) != len(indice) * len(CONTAS) * len(ESTAGIOS):
        raise ValueError("Grade financeira incompleta")
    with saida.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=linhas[0])
        w.writeheader()
        w.writerows(linhas)
    return linhas


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fontes", type=Path, default=FONTES)
    cli.add_argument("--saida", type=Path, default=SAIDA)
    cli.add_argument("--ibge-tcu-2023", action="store_true")
    args = cli.parse_args()
    linhas = gerar(args.fontes, args.saida, ibge_tcu=args.ibge_tcu_2023)
    print(len(linhas), Counter(r["estado_calculo"] for r in linhas))
    print({ano: sum(r["estado_calculo"] == "disponivel" for r in linhas if r["exercicio"] == ano)
           for ano in sorted({r["exercicio"] for r in linhas})})
