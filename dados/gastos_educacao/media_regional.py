"""DAD15. Médias municipais por região imediata, sem ponderação por escolas."""
import argparse
import asyncio
import csv
import hashlib
import json
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

if __package__:
    from . import regioes_ibge as ibge
    from .siconfi import CONTAS, PASTA
else:
    import regioes_ibge as ibge
    from siconfi import CONTAS, PASTA

DOCS = PASTA.parents[1] / "docs" / "gastos-educacao"
MATRIZ = DOCS / "matriz_finbra_postgresql.csv"
ANOS = range(2022, 2026)
ESTAGIO = "liquidada"
RECORTE = "exceto_intraorcamentarias"
AUSENCIAS = {"sem_linha", "anexo_sem_linhas", "sem_valor"}


def ler(caminho):
    with caminho.open(encoding="utf-8-sig", newline="") as entrada:
        yield from csv.DictReader(entrada)


def universo():
    anos = defaultdict(set)
    for r in ler(PASTA / "universo.csv"):
        ano, codigo = int(r["exercicio"]), r["ibge"]
        if codigo in anos[ano]:
            raise ValueError(f"Município repetido no universo {ano}/{codigo}")
        anos[ano].add(codigo)
    if set(anos) != set(ANOS) or len(anos[2022]) != 22 or any(v != anos[2022] for v in anos.values()):
        raise ValueError("Revisar universo da DAD12 para 2022–2025")
    return sorted(anos[2022])


def mapear(codigos, localidades):
    faltantes = set(codigos) - localidades.keys()
    if faltantes:
        raise ValueError(f"Municípios sem vínculo territorial {sorted(faltantes)}")
    if len(set(codigos)) != len(codigos):
        raise ValueError("Município duplicado no recorte")
    grupos = defaultdict(list)
    totais = Counter(m["co_regiao_imediata"] for m in localidades.values())
    for codigo in sorted(codigos):
        grupos[localidades[codigo]["co_regiao_imediata"]].append(codigo)
    mapa = {}
    for regiao, membros in sorted(grupos.items()):
        for codigo in membros:
            mapa[codigo] = dict(
                **localidades[codigo], quantidade_municipios_regiao_ibge=totais[regiao],
                quantidade_municipios_regiao_sie=len(membros),
                cobertura_territorial=Fraction(100 * len(membros), totais[regiao]),
                pares_possiveis=[c for c in membros if c != codigo],
                quantidade_pares_possiveis=len(membros) - 1,
            )
    return mapa


def da_matriz(caminho):
    for r in ler(caminho):
        estado = r["estado"]
        centavos = None
        if r["valor_brl"] != "":
            valor = Decimal(r["valor_brl"])
            if not valor.is_finite() or valor.as_tuple().exponent < -2:
                raise ValueError("Valor monetário fora da precisão da DAD13")
            centavos = int(valor * 100)
        if estado == "zero_declarado":
            if centavos != 0:
                raise ValueError("Zero declarado inconsistente")
            estado = "declarado"
        yield dict(co_municipio=r["ibge"], exercicio=int(r["exercicio"]), conta=r["conta"],
                   estagio=r.get("estagio", ESTAGIO), recorte_contabil=r.get("recorte_contabil", RECORTE),
                   estado_fonte=estado, valor_centavos=centavos)


async def do_banco(env_file, codigos, *, conferir=None):
    import asyncpg
    from dotenv import dotenv_values

    cfg = dotenv_values(env_file)
    sql = (PASTA / "sql" / "media_regional.sql").read_text(encoding="utf-8")
    conn = await asyncpg.connect(
        host=cfg["DB_HOST"], port=int(cfg.get("DB_PORT", 5432)), database=cfg["DB_NAME"],
        user=cfg["DB_USER"], password=cfg["DB_PASS"], timeout=10, command_timeout=60,
    )
    try:
        async with conn.transaction(isolation="repeatable_read", readonly=True):
            municipios = await conn.fetch("SELECT co_municipio FROM gold.dim_municipio")
            if Counter(str(r["co_municipio"]) for r in municipios) != Counter(codigos):
                raise ValueError("Dimensão municipal divergente do universo DAD12")
            registros = await conn.fetch(sql, [int(c) for c in codigos])
            if conferir is not None:
                consulta = (PASTA / "sql" / "conferir_media_regional.sql").read_text(encoding="utf-8")
                geo = [{"co_municipio": c, "co_regiao_imediata": conferir[c]["co_regiao_imediata"]}
                       for c in codigos]
                esperado = await conn.fetch(consulta, json.dumps(geo))
                conferir_sql(calcular(conferir, indexar(registros, codigos)), esperado)
            return registros
    finally:
        await conn.close()


def indexar(registros, codigos):
    indice = {}
    for r in registros:
        chave = str(r["co_municipio"]), r["exercicio"], r["conta"]
        if chave in indice:
            raise ValueError(f"Chave financeira duplicada {chave}")
        if chave[0] not in codigos or chave[1] not in ANOS or chave[2] not in CONTAS:
            raise ValueError(f"Chave financeira fora do universo {chave}")
        if r["estagio"] != ESTAGIO or r["recorte_contabil"] != RECORTE:
            raise ValueError(f"Estágio ou recorte incompatível {chave}")
        estado, valor = r["estado_fonte"], r["valor_centavos"]
        if not ((estado == "declarado" and type(valor) is int) or (estado in AUSENCIAS and valor is None)):
            raise ValueError(f"Estado e valor inconsistentes {chave}")
        indice[chave] = estado, valor
    return indice


def medidas(indice, codigo, ano, conta):
    estado, valor = indice.get((codigo, ano, conta), ("sem_registro", None))
    _, total = indice.get((codigo, ano, "12"), ("sem_registro", None))
    reais = Fraction(valor, 100) if valor is not None else None
    if conta == "12":
        return estado, reais, None, "nao_aplicavel"
    if valor is None:
        return estado, reais, None, estado
    if total is None or total <= 0:
        return estado, reais, None, "total_ausente" if total is None else "total_nao_positivo"
    return estado, reais, Fraction(valor * 100, total), "disponivel"


def referencia(pares, valores, aplicavel=True):
    if not aplicavel:
        return None, None, None, "nao_aplicavel"
    validos = [c for c in pares if valores[c] is not None]
    n = len(validos)
    media = sum(valores[c] for c in validos) / n if n else None
    cobertura = Fraction(n * 100, len(pares)) if pares else None
    if not pares:
        status = "sem_pares_territoriais"
    elif not n:
        status = "sem_pares_com_dados_validos"
    elif n == 1:
        status = "par_unico_baixa_cobertura"
    else:
        status = "parcial" if n < len(pares) else "completa"
    return media, validos, cobertura, status


def diferenca(municipal, regional):
    if municipal is not None and regional is not None:
        return municipal - regional
    return None


def calcular(mapa, indice):
    """Mantém as duas populações de pares separadas e os resultados como frações."""
    for ano in ANOS:
        for conta, classificacao in CONTAS.items():
            aplicavel = conta != "12"
            dados = {c: medidas(indice, c, ano, conta) for c in mapa}
            valores = {c: d[1] for c, d in dados.items()}
            percentuais = {c: d[2] for c, d in dados.items()}
            for codigo, local in mapa.items():
                pares = local["pares_possiveis"]
                estado, valor, pct, estado_pct = dados[codigo]
                media, pv, cv, sv = referencia(pares, valores)
                media_pct, pp, cp, sp = referencia(pares, percentuais, aplicavel)
                dif = diferenca(valor, media)
                dif_pp = diferenca(pct, media_pct)
                motivos = []
                if valor is None:
                    motivos.append("municipal_" + estado)
                if media is None:
                    motivos.append("valor_" + sv)
                if aplicavel and valor is not None and pct is None:
                    motivos.append(estado_pct)
                if aplicavel and media_pct is None:
                    motivos.append("percentual_" + sp)
                yield dict(
                    **local, ano=ano, conta=conta, classificacao=classificacao,
                    estagio=ESTAGIO, recorte_contabil=RECORTE, estado_fonte=estado,
                    valor_municipal=valor, media_regional_valor=media,
                    participacao_municipal=pct, media_regional_percentual=media_pct,
                    diferenca_valor=dif, diferenca_pontos_percentuais=dif_pp,
                    quantidade_pares_validos_valor=len(pv),
                    quantidade_pares_validos_percentual=len(pp) if aplicavel else None,
                    cobertura_financeira_valor=cv, cobertura_financeira_percentual=cp,
                    municipios_considerados_valor=pv, municipios_considerados_percentual=pp,
                    disponibilidade_municipal=valor is not None, disponibilidade_regional=media is not None,
                    estado_percentual_municipal=estado_pct,
                    estado_regional_valor=sv, estado_regional_percentual=sp,
                    comparavel_valor=dif is not None,
                    comparavel_percentual=dif_pp is not None if aplicavel else None,
                    motivo_indisponibilidade="|".join(motivos) or None,
                )

def apresentar(valor):
    """Duas casas, empate afastado de zero, sem passar por float."""
    if not isinstance(valor, Fraction):
        return valor
    n, resto = divmod(abs(valor.numerator) * 100, valor.denominator)
    n += 2 * resto >= valor.denominator
    sinal = "-" if valor < 0 and n else ""
    return f"{sinal}{n // 100}.{n % 100:02d}"


def campo_csv(v):
    return "|".join(v) if isinstance(v, list) else apresentar(v)


def conferir_sql(linhas, resultado):
    por_chave = {(int(r["co_municipio"]), r["ano"], r["conta"]): r for r in linhas}
    for registro in resultado:
        chave = registro["co_municipio"], registro["exercicio"], registro["conta"]
        linha = por_chave.pop(chave, None)
        if linha is None:
            raise ValueError(f"Chave SQL inesperada ou duplicada {chave}")
        for campo, valor in registro.items():
            if campo in ("co_municipio", "exercicio", "conta"):
                continue
            texto = campo_csv(linha[campo])
            if ("" if texto is None else str(texto)) != ("" if valor is None else str(valor)):
                raise ValueError(f"Divergência SQL {chave} em {campo}")
    if por_chave:
        raise ValueError("Conferência SQL incompleta")


def gravar_csv(caminho, linhas):
    with caminho.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), lineterminator="\n")
        w.writeheader()
        for linha in linhas:
            w.writerow({k: campo_csv(v) for k, v in linha.items()})


def resumir(grupo):
    totais = {"municipios": len(grupo)}
    for medida, campo in (("valor", "media_regional_valor"), ("percentual", "media_regional_percentual")):
        aplica = medida == "valor" or grupo[0]["conta"] != "12"
        municipal = "valor_municipal" if medida == "valor" else "participacao_municipal"
        informados = sum(r[municipal] is not None for r in grupo)
        totais["municipios_validos_" + medida] = informados if aplica else None
        n = sum(r[campo] is not None for r in grupo)
        totais["medias_" + medida] = n if aplica else None
        totais["sem_media_" + medida] = len(grupo) - n if aplica else None
        totais["comparacoes_" + medida] = sum(bool(r["comparavel_" + medida]) for r in grupo) if aplica else None
        totais["par_unico_" + medida] = sum(
            r["quantidade_pares_validos_" + medida] == 1 for r in grupo
        ) if aplica else None
    return totais


def relatorios(destino, mapa, indice, meta, fonte):
    linhas = list(calcular(mapa, indice))
    por_regiao, por_ano = defaultdict(list), defaultdict(list)
    for r in linhas:
        por_regiao[r["ano"], r["conta"], r["co_regiao_imediata"]].append(r)
        por_ano[r["ano"], r["conta"]].append(r)
    cobertura = []
    for (ano, conta, regiao), grupo in por_regiao.items():
        primeiro = grupo[0]
        contagens = resumir(grupo)
        cobertura.append(dict(
            ano=ano, conta=conta, estagio=ESTAGIO, recorte_contabil=RECORTE,
            co_regiao_imediata=regiao, no_regiao_imediata=primeiro["no_regiao_imediata"],
            quantidade_municipios_regiao_ibge=primeiro["quantidade_municipios_regiao_ibge"],
            cobertura_territorial=primeiro["cobertura_territorial"],
            municipios_com_valor=[r["co_municipio"] for r in grupo if r["disponibilidade_municipal"]],
            municipios_com_participacao=[
                r["co_municipio"] for r in grupo if r["participacao_municipal"] is not None
            ] if conta != "12" else None,
            cobertura_grupo_valor=Fraction(100 * contagens["municipios_validos_valor"], len(grupo)),
            cobertura_grupo_percentual=(
                Fraction(100 * contagens["municipios_validos_percentual"], len(grupo))
                if conta != "12" else None
            ),
            **contagens,
        ))
    regionais = Counter(r["co_regiao_imediata"] for r in mapa.values())
    resumo = [dict(ano=a, conta=c, **resumir(grupo)) for (a, c), grupo in por_ano.items()]
    auditoria = dict(
        territorial=meta, fonte_financeira=fonte, municipios_sie=len(mapa),
        territorios_sie=dict(regionais), regioes_com_pares=sum(n > 1 for n in regionais.values()),
        sem_pares=[c for c, r in mapa.items() if not r["pares_possiveis"]],
        sem_vinculo=0, duplicidades_territoriais=0, duplicidades_financeiras=0,
        registros_fonte=len(indice), combinacoes=len(linhas),
        estados=Counter(r["estado_fonte"] for r in linhas),
        zeros_declarados=sum(r["valor_municipal"] == 0 for r in linhas),
        por_exercicio_conta=resumo,
        totais={k: sum(r[k] for r in resumo if r[k] is not None) for k in resumo[0]
                if k not in ("ano", "conta", "municipios")},
        estados_regionais={
            m: Counter(r["estado_regional_" + m] for r in linhas) for m in ("valor", "percentual")
        },
    )
    destino.mkdir(parents=True, exist_ok=True)
    gravar_csv(destino / "municipios_regioes_ibge.csv", list(mapa.values()))
    gravar_csv(destino / "medias_regionais.csv", linhas)
    gravar_csv(destino / "cobertura_regional.csv", cobertura)
    (destino / "auditoria_dad15.json").write_text(
        json.dumps(auditoria, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return auditoria


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    grupo = cli.add_mutually_exclusive_group()
    grupo.add_argument("--matriz", type=Path, help="CSV no formato da DAD13 (padrão versionado)")
    grupo.add_argument("--env-file", type=Path, help="PostgreSQL do SIE em transação somente leitura")
    cli.add_argument("--conferir-sql", action="store_true", help="Contraprova no mesmo snapshot PostgreSQL")
    cli.add_argument("--referencia", type=Path, default=ibge.REFERENCIA, help="Pasta com JSON e manifesto")
    cli.add_argument("--saida", type=Path, required=True)
    args = cli.parse_args()
    if args.conferir_sql and not args.env_file:
        cli.error("--conferir-sql exige --env-file")
    codigos = universo()
    localidades, meta = ibge.carregar(args.referencia)
    mapa = mapear(codigos, localidades)
    if args.env_file:
        try:
            registros = asyncio.run(do_banco(args.env_file, codigos, conferir=mapa if args.conferir_sql else None))
        except Exception as exc:
            cli.error(f"Falha na leitura PostgreSQL ({type(exc).__name__}). Confira configuração e dimensão municipal.")
        fonte = {"origem": "silver.gasto_educacao_dca", "somente_leitura": True,
                 "conferencia_sql": args.conferir_sql}
    else:
        caminho = args.matriz or MATRIZ
        registros = da_matriz(caminho)
        fonte = {"origem": caminho.name, "sha256": hashlib.sha256(caminho.read_bytes()).hexdigest()}
    indice = indexar(registros, codigos)
    auditoria = relatorios(args.saida, mapa, indice, meta, fonte)
    print(auditoria["combinacoes"], "combinações", auditoria["totais"])


if __name__ == "__main__":
    main()
