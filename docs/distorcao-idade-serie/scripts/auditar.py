"""Auditoria municipal DAD09. Argumentos: pasta dos ZIPs e CSV histórico DAD06."""
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

OUT = Path(__file__).resolve().parents[1] / "evidencias"
BASE = "https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-distorcao-idade-serie"
folder, historical = map(Path, sys.argv[1:])
with historical.open(encoding="utf-8-sig") as stream:
    scope = {int(row["municipio"]) for row in csv.DictReader(stream)}
assert len(scope) == 22
territory = defaultdict(set)
reports = []
for year in range(2022, 2026):
    path = folder / f"TDI_{year}_MUNICIPIOS.zip"
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        manifest = next(n for n in archive.namelist() if n.endswith(".txt"))
        for line in archive.read(manifest).decode().splitlines():
            digest, name = line.split(" *")
            data = archive.read(str(Path(manifest).parent.as_posix()) + "/" + name)
            assert hashlib.md5(data).hexdigest() == digest
        sheetfile = next(n for n in archive.namelist() if n.endswith(".xlsx"))
        workbook = load_workbook(BytesIO(archive.read(sheetfile)), read_only=True)
    sheet = workbook["MUNICIPIO"]
    keys = set()
    notes, samples, availability = {}, {}, Counter()
    coverage, quality = Counter(), Counter()
    rows = sheet.values
    title = [next(rows) for _ in range(9)]
    fields = title[-1]
    assert len(fields) == len(set(fields)) == 24
    if reports:
        assert fields == reports[0]["cabecalho"][-1]
    originals = {}
    normalized = []
    for line, row in enumerate(rows, 10):
        if not isinstance(row[0], int):
            assert all(v is None for v in row[1:]) and (row[0] is None or str(row[0]).startswith("Fonte:"))
            if any(v is not None for v in row):
                notes[line] = [v for v in row if v is not None]
            continue
        census, region, uf, code, name, loc, dep = row[:7]
        assert census == year and isinstance(code, int) and len(str(code)) == 7
        assert all((region, uf, name))
        assert loc in {"Total", "Urbana", "Rural"}
        assert dep in {"Total", "Pública", "Federal", "Estadual", "Municipal", "Privada"}
        key = (code, loc, dep)
        quality["duplicadas"] += key in keys
        keys.add(key)
        territory[code].add((region, uf, name))
        quality["linhas"] += 1
        if code in scope:
            coverage[code] += 1
            originals[key] = row[7:]
        for col, value in enumerate(row[7:], 7):
            if value == "--":
                kind = "marcador"
            elif isinstance(value, (float, int)) and 0 <= value <= 100:
                kind = "zero" if value == 0 else "positiva"
            else:
                kind = "invalida"
            quality[kind] += 1
            if code in scope:
                normalized.append((*key, fields[col], value))
                availability[(dep, loc, fields[col], kind)] += 1
                samples.setdefault(kind, dict(linha=line, coluna=get_column_letter(col+1),
                    campo=fields[col], codigo=code, municipio=name, dependencia=dep,
                    localizacao=loc, valor=value))
    version = workbook.properties.version
    workbook.close()
    csv_path = OUT / f"normalizado_{year}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["codigo", "localizacao", "dependencia", "campo", "valor"])
        writer.writerows(normalized)
    reconstructed = defaultdict(dict)
    with csv_path.open(encoding="utf-8") as stream:
        for record in csv.DictReader(stream):
            key = (int(record["codigo"]), record["localizacao"], record["dependencia"])
            field, value = record["campo"], record["valor"]
            assert field not in reconstructed[key]
            reconstructed[key][field] = value if value == "--" else float(value)
    assert reconstructed.keys() == originals.keys()
    for key, original in originals.items():
        assert tuple(reconstructed[key][field] for field in fields[7:]) == original
    reports.append(dict(ano=year, origem=BASE, versao_declarada=version, arquivo=path.name,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(), planilha=sheetfile,
        abas=workbook.sheetnames, aba=sheet.title, cabecalho=title, notas=notes,
        qualidade=quality, cobertura=coverage, ausentes=sorted(scope-coverage.keys()),
        medidas_recorte=sum(availability.values()), amostras=samples))
    with (OUT / f"disponibilidade_{year}.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["dependencia","localizacao","campo","estado","celulas_recorte"])
        writer.writerows([*k, v] for k,v in sorted(availability.items()))
    print(year, quality, sum(coverage.values()), sum(availability.values()), flush=True)
result = dict(fonte_historica=historical.name, sha256_historico=hashlib.sha256(historical.read_bytes()).hexdigest(),
              exercicios=reports, variacoes_territoriais={k:sorted(v) for k,v in sorted(territory.items()) if len(v)>1})
(OUT / "auditoria.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
