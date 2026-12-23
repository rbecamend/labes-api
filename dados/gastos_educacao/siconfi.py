"""Leitura da DCA municipal, Anexo I-E. Valores persistidos em centavos."""
import gzip
import hashlib
import json
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

PASTA = Path(__file__).resolve().parent
BASE = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca"
ANEXO = "DCA-Anexo I-E"
COLUNA = "Despesas Liquidadas"
ROTULO = "Total Geral da Despesa por Função"
CONTAS = {
    "12": "Educação",
    "12.361": "Ensino Fundamental",
    "12.362": "Ensino Médio",
    "12.364": "Ensino Superior",
}


def consulta_url(ibge, ano, offset=0):
    params = {"an_exercicio": ano, "no_anexo": ANEXO, "id_ente": ibge}
    if offset:
        params["offset"] = offset
    return f"{BASE}?{urlencode(params)}"


def ler_api(ibge, ano):
    linhas = []
    digest = hashlib.sha256()
    capturado_em = datetime.now(timezone.utc)
    while True:
        time.sleep(1)
        with urlopen(consulta_url(ibge, ano, len(linhas)), timeout=30) as resposta:
            dados = resposta.read()
        pagina = json.loads(dados, parse_float=Decimal)
        itens = pagina["items"]
        if (not isinstance(itens, list) or pagina["offset"] != len(linhas)
                or pagina["count"] != len(itens) or not isinstance(pagina["hasMore"], bool)):
            raise ValueError("Metadados de paginação inconsistentes")
        digest.update(dados)
        linhas.extend(itens)
        if not pagina["hasMore"]:
            return linhas, capturado_em, digest.hexdigest()
        if not itens:
            raise ValueError("Página vazia com continuação")


def ler_amostra(ibge, ano):
    nome = f"{ibge}_{ano}.json.gz"
    manifesto = json.loads((PASTA / "amostra/manifesto.json").read_text(encoding="utf-8"))
    meta = manifesto[nome]
    dados = gzip.decompress((PASTA / "amostra" / nome).read_bytes())
    digest = hashlib.sha256(dados).hexdigest()
    linhas = json.loads(dados, parse_float=Decimal)
    if (digest != meta["sha256"] or len(linhas) != meta["linhas"]
            or meta["url"] != consulta_url(ibge, ano)):
        raise ValueError(f"Captura incompatível com o manifesto: {nome}")
    return linhas, datetime.fromisoformat(meta["capturado_em"]), digest


def extrair(ibge, ano, linhas, *, contas=CONTAS, coluna=COLUNA, permitir_estagio_ausente=False):
    ausente = "sem_linha" if linhas else "anexo_sem_linhas"
    resultado = {c: (ausente, None) for c in contas}
    layout_encontrado = False
    vistas = set()
    for r in linhas:
        if (str(r["cod_ibge"]), str(r["exercicio"]), r["anexo"]) != (ibge, ano, ANEXO):
            raise ValueError("Linha de outro município, exercício ou anexo")
        if (r["rotulo"], r["coluna"], r["cod_conta"]) != (ROTULO, coluna, "TotalDespesas"):
            continue
        layout_encontrado = True
        codigo, _, nome = r["conta"].partition(" - ")
        if codigo not in contas:
            continue
        if codigo in vistas or nome != contas[codigo]:
            raise ValueError(f"Conta duplicada ou com nome inesperado: {codigo}")
        vistas.add(codigo)
        valor = r["valor"]
        if valor is None:
            resultado[codigo] = ("sem_valor", None)
            continue
        if isinstance(valor, bool) or not isinstance(valor, (int, Decimal)):
            raise ValueError(f"Valor não numérico na conta {codigo}")
        centavos = Decimal(valor) * 100
        if (not centavos.is_finite() or centavos != centavos.to_integral_value()
                or not -(2**63) <= centavos < 2**63):
            raise ValueError(f"Valor monetário inválido na conta {codigo}")
        resultado[codigo] = ("declarado", int(centavos))
    if linhas and not layout_encontrado:
        if permitir_estagio_ausente:
            return {c: ('estagio_indisponivel', None) for c in contas}
        raise ValueError("Anexo presente sem o estágio e layout esperados")
    return resultado
