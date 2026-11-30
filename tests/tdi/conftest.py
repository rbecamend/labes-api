import json
import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, insert

for chave in ('DB_USER', 'DB_PASS', 'DB_NAME'):
    os.environ.setdefault(chave, 'test')
os.environ.setdefault('DB_HOST', 'localhost')

from app.models.distorcao_idade_serie import dim_municipio, fato_tdi_municipal, tdi_carga_municipal
from app.repositories.distorcao_idade_serie_repository import DistorcaoIdadeSerieRepository

AMOSTRAS = json.loads(Path(__file__).with_name('amostras_dad09.json').read_text())['amostras']


def linha(amostra):
    ano = amostra['ano']
    return {k: amostra[k] for k in ('co_municipio', 'no_municipio', 'ano', 'localizacao',
                                  'dependencia', 'indicador', 'taxa', 'valor_original', 'sha256', 'linha')} | {
        'disponibilidade': 'sem_taxa_publicada' if amostra['taxa'] is None else 'disponivel',
        'arquivo': f'TDI_{ano}_MUNICIPIOS.zip', 'planilha': f'TDI_MUNICIPIOS_{ano}.xlsx',
        'origem': 'https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-distorcao-idade-serie',
    }


class Rows:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def __iter__(self):
        return iter(self.rows)


class RepositorioSqlite(DistorcaoIdadeSerieRepository):
    def __init__(self, engine):
        self.engine = engine
        self.consultas = []

    async def _execute(self, stmt):
        self.consultas.append(stmt)
        with self.engine.connect() as conn:
            return Rows(conn.execute(stmt).mappings().all())


@pytest.fixture
def banco():
    engine = create_engine('sqlite:///:memory:')
    with engine.begin() as conn:
        conn.exec_driver_sql("ATTACH DATABASE ':memory:' AS gold")
        dim_municipio.create(conn)
        fato_tdi_municipal.create(conn)
        tdi_carga_municipal.create(conn)
        municipios = {a['co_municipio']: a['no_municipio'] for a in AMOSTRAS}
        municipios[1501402] = 'Belém'  # Município da dimensão sem células na amostra.
        conn.execute(insert(dim_municipio), [dict(co_municipio=k, no_municipio=v) for k, v in municipios.items()])
        conn.execute(insert(fato_tdi_municipal), [linha(a) for a in AMOSTRAS])
    yield engine
    engine.dispose()
