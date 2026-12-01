"""Compare os preliminares com a auditoria local. Argumentos: preliminares, ZIPs."""
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from io import BytesIO
from itertools import product
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

pre, zips = map(Path, sys.argv[1:])
ev = Path(__file__).resolve().parents[1] / "evidencias"
audit = json.loads((ev / "auditoria.json").read_text(encoding="utf-8"))
result = {}
KEY = ["NU_ANO_CENSO", "CO_MUNICIPIO", "NO_CATEGORIA", "NO_DEPENDENCIA"]
IND = "CO_INDICADOR_FONTE"
COV = ["ano", "localizacao", "dependencia", "indicador"]
COUNTS = ["municipios_esperados_recorte", "municipios_com_linha", "taxas_numericas",
          "marcador_traco_duplo", "sem_linha"]


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def number(value):
    if isinstance(value, str):
        try:
            return Decimal(value.replace(",", "."))
        except InvalidOperation:
            pass
    return value


def index(records):
    rows = defaultdict(list)
    for key, values in records:
        rows[key].append(values)
    return rows


def compare(path, external, local):
    left, right = index(external), index(local)
    missing = sorted(right.keys() - left.keys())
    extra = sorted(left.keys() - right.keys())
    duplicates = [[k for k, rows in side.items() if len(rows) > 1] for side in (left,right)]
    keys = sorted(left.keys() & right.keys() - set(duplicates[0]) - set(duplicates[1]))
    count = differences = 0
    examples = []
    for key in keys:
        a, b = left[key][0], right[key][0]
        for field in sorted(a.keys() | b.keys()):
            count += 1
            x, y = a.get(field, "<ausente>"), b.get(field, "<ausente>")
            if x != y:
                differences += 1
                if len(examples) < 12:
                    examples.append(dict(chave=key, campo=field, preliminar=x, local=y))
    result[path.name] = dict(sha256_preliminar=hashlib.sha256(path.read_bytes()).hexdigest(),
        chaves_preliminares=len(left), chaves_locais=len(right), comparadas=len(keys),
        duplicadas_preliminar=duplicates[0], duplicadas_local=duplicates[1],
        ausentes_preliminar=missing, extras_preliminar=extra, campos_comparados=count,
        diferencas_valores=differences, exemplos=examples)


def external_csv(path, keys, numeric):
    for row in csv_rows(path):
        key = tuple(row.pop(k) for k in keys)
        yield key, {k:number(v) if k in numeric else v for k,v in row.items()}


wide, long, cov, annual = [], [], [], []
summary = Counter()
for a in audit["exercicios"]:
    year = str(a["ano"])
    scope = set(a["cobertura"])
    fields = a["cabecalho"][-1]
    measures = fields[7:]
    sources = {}
    pa_codes, all_codes = set(), set()
    pa_count = 0
    with ZipFile(zips / a["arquivo"]) as archive:
        # Os ZIPs fornecem nomes e contagens Brasil/PA ausentes da tabela longa.
        if hashlib.sha256((zips / a["arquivo"]).read_bytes()).hexdigest() != a["sha256"]:
            raise ValueError("ZIP diferente da cópia auditada: " + year)
        wb = load_workbook(BytesIO(archive.read(a["planilha"])), read_only=True)
        for row in wb[a["aba"]].iter_rows(min_row=10, values_only=True):
            if row[0] != int(year):
                continue
            code = str(row[3])
            all_codes.add(code)
            if row[2] == "PA":
                pa_codes.add(code)
                pa_count += 1
            if code in scope:
                key = (year, code, row[5], row[6])
                metadata = dict(zip([fields[1],fields[2],fields[4]], [row[1],row[2],row[4]]))
                sources[key] = metadata
                wide.append((key, {**metadata, **dict(zip(measures, map(lambda v:number(str(v)),row[7:])))}))
        wb.close()
    groups = defaultdict(Counter)
    labels = {}
    for i, field in enumerate(measures,7):
        stage = "Ensino Fundamental" if i < 19 else "Ensino Médio"
        labels[field] = stage + " — " + a["cabecalho"][6][i].strip().capitalize()
    totals = Counter()
    for r in csv_rows(ev / f"normalizado_{year}.csv"):
        loc, dep, field = r["localizacao"], r["dependencia"], r["campo"]
        key = (year,r["codigo"],loc,dep)
        value = number(r["valor"])
        marker = value == "--"
        status = "sem_taxa_publicada" if marker else "disponivel"
        groups[loc,dep,field][status] += 1
        totals[status] += 1
        totals["zero"] += value == 0
        long.append(((*key,field),dict(**sources[key], NO_INDICADOR=labels[field],
            TAXA_PERCENTUAL="" if marker else value, STATUS=status, VALOR_ORIGINAL=value,
            ARQUIVO_ORIGEM=Path(a["planilha"]).name)))
    for loc, dep, field in product(("Total","Urbana","Rural"),
            ("Total","Pública","Municipal","Estadual","Federal","Privada"),measures):
        counts = groups[loc,dep,field]
        present = sum(counts.values())
        cov.append(((year,loc,dep,field),dict(zip(COUNTS,[len(scope),present,
            counts["disponivel"],counts["sem_taxa_publicada"],len(scope)-present]))))
    n = sum(a["cobertura"].values())
    q = a["qualidade"]
    summary.update(dict(linhas_nacionais=q["linhas"],linhas_para=pa_count,linhas_recorte=n,
        taxas_validas=totals["disponivel"],marcadores_duplo_traco=totals["sem_taxa_publicada"],
        taxas_zero_validas=totals["zero"],combinacoes_ausentes_na_grade_teorica=len(scope)*18-n))
    annual.append(((year,),dict(zip_sha256=a["sha256"],crc=True,
        md5={f"TDI_MUNICIPIOS_{year}.{ext}":True for ext in ("ods","xlsx")},
        header=fields,n=q["linhas"],municipalities=len(all_codes),duplicates=q["duplicadas"],
        pa_n=pa_count,pa_municipalities=len(pa_codes),sub_n=n,sub_municipalities=len(scope),
        missing_codes=a["ausentes"],sub_names=sorted({(int(k[1]),v["NO_MUNICIPIO"]) for k,v in sources.items()}),
        national_values={"numeric_valid":q["positiva"]+q["zero"],"--":q["marcador"]},
        sub_values={"numeric_valid":totals["disponivel"],"--":totals["sem_taxa_publicada"]},
        notas_texto=[v for _,v in sorted(a["notas"].items())],
        notas_posicao=[int(k) for k in sorted(a["notas"])])))

for suffix, keys, numeric, local in [
    ("recorte_preliminar",KEY,measures,wide),
    ("normalizado",KEY+[IND],["TAXA_PERCENTUAL","VALOR_ORIGINAL"],long),
    ("cobertura",COV,COUNTS,cov),
]:
    path = pre / f"SIE_TDI_2022_2025_{suffix}.csv"
    compare(path,external_csv(path,keys,numeric),local)

path = pre / "SIE_TDI_auditoria_2022_2025.json"
doc = json.loads(path.read_text(encoding="utf-8-sig"))
external = []
for record in doc["arquivos"]:
    row = record.copy()
    year = str(row.pop("year"))
    row["sub_names"] = sorted(tuple(pair) for pair in row["sub_names"])
    notes = sorted(row.pop("notes"))
    row["notas_posicao"] = [line for line,_ in notes]
    row["notas_texto"] = [[v for v in cells if v is not None] for _,cells in notes]
    external.append(((year,), row))
external.extend([(("resumo",),doc["resumo"]), (("escopo",),{"codigos":sorted(doc["codigos_municipios"])})])
annual.extend([(("resumo",),dict(summary)), (("escopo",),{"codigos":sorted(int(c) for c in scope)})])
compare(path,external,annual)
out = json.dumps(result,ensure_ascii=False,indent=2,default=str)
(ev / "confronto_preliminares.json").write_text(out+"\n",encoding="utf-8")
print(out)
