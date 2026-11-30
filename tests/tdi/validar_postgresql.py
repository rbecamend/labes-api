"""Confere as 12 amostras DAD09 em uma base PostgreSQL temporária e isolada.

Cria apenas be16_validacao_<uuid>, carrega o DDL DAD10 de teste, consulta pela
API com conexões somente leitura e remove a base temporária ao terminar.
"""
import argparse
import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
from uuid import uuid4

from dotenv import load_dotenv


async def validar(args):
    load_dotenv(args.env_file, override=True)
    raiz = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(raiz))
    import asyncpg
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import URL
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from app.core.config import settings
    from app.domain.distorcao_idade_serie import POR_CAMPO_INEP
    from app.repositories.distorcao_idade_serie_repository import DistorcaoIdadeSerieRepository
    from app.services.distorcao_idade_serie_service import DistorcaoIdadeSerieService
    from tests.tdi.conftest import AMOSTRAS, linha
    from tests.tdi.test_be16 import app_com_servico

    acesso = dict(host=settings.db_host, port=settings.db_port, user=settings.db_user,
                  password=settings.db_pass, timeout=5, command_timeout=15)
    nome = 'be16_validacao_' + uuid4().hex
    admin = await asyncpg.connect(database=settings.db_name, **acesso)
    engine = None
    criada = False
    try:
        tdi_sie = await admin.fetchval("SELECT to_regclass('gold.fato_tdi_municipal') IS NOT NULL")
        await admin.execute(f'CREATE DATABASE "{nome}"')
        criada = True
        conn = await asyncpg.connect(database=nome, **acesso)
        try:
            async with conn.transaction():
                await conn.execute('CREATE SCHEMA gold; CREATE SCHEMA silver; '
                    'CREATE TABLE gold.dim_municipio(co_municipio integer PRIMARY KEY, no_municipio text NOT NULL)')
                ddl = Path(__file__).with_name('modelo_dad10.sql').read_text(encoding='utf-8-sig')
                await conn.execute(ddl)
                municipios = {a['co_municipio']: a['no_municipio'] for a in AMOSTRAS}
                await conn.executemany('INSERT INTO gold.dim_municipio VALUES($1,$2)', list(municipios.items()))
                fontes = {}
                for a in AMOSTRAS:
                    r = linha(a)
                    fontes[a['ano']] = (a['ano'], a['sha256'], r['origem'], r['arquivo'], r['planilha'])
                await conn.executemany('INSERT INTO silver.tdi_fonte VALUES($1,$2,$3,$4,$5)', list(fontes.values()))
                for a in AMOSTRAS:
                    r = linha(a)
                    await conn.execute('INSERT INTO silver.tdi_municipal '
                        '(co_municipio,ano,localizacao,dependencia,indicador,valor_original,taxa,disponibilidade,sha256,linha) '
                        'VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)',
                        a['co_municipio'], a['ano'], a['localizacao'], a['dependencia'], a['indicador'],
                        a['valor_original'], Decimal(a['taxa']) if a['taxa'] is not None else None,
                        r['disponibilidade'], a['sha256'], a['linha'])
            antes = await conn.fetchval('SELECT count(*) FROM gold.fato_tdi_municipal')
        finally:
            await conn.close()
        engine = create_async_engine(URL.create('postgresql+asyncpg', username=settings.db_user,
            password=settings.db_pass, host=settings.db_host, port=settings.db_port, database=nome),
            connect_args={'timeout': 5, 'server_settings': {'default_transaction_read_only': 'on',
                'statement_timeout': '15000', 'application_name': 'be16_testes_readonly'}})
        from sqlalchemy import text
        async with engine.connect() as conn:
            readonly = await conn.scalar(text("SELECT current_setting('transaction_read_only')"))
            versao = await conn.scalar(text("SELECT current_setting('server_version')"))
        if readonly != 'on':
            raise AssertionError('API não está usando sessões somente leitura.')
        service = DistorcaoIdadeSerieService(DistorcaoIdadeSerieRepository(async_sessionmaker(engine)))
        resultados = []
        async with AsyncClient(transport=ASGITransport(app=app_com_servico(service)),
                               base_url='http://validacao-local') as cliente:
            for a in AMOSTRAS:
                response = await cliente.get(f"/distorcao-idade-serie/municipios/{a['co_municipio']}", params={
                    'ano': a['ano'], 'localizacao': a['localizacao'], 'dependencia': a['dependencia'],
                    'indicadores': POR_CAMPO_INEP[a['indicador']].chave,
                })
                if response.status_code != 200:
                    raise AssertionError(f"HTTP inesperado na amostra {a['ano']}/{a['tipo']}: {response.status_code}")
                taxa = response.json()['data']['taxas'][0]
                esperado = 'nao_informado' if a['taxa'] is None else 'disponivel'
                valor = None if taxa['taxa_percentual'] is None else Decimal(str(taxa['taxa_percentual']))
                if (taxa['estado'] != esperado or valor != (Decimal(a['taxa']) if a['taxa'] is not None else None)
                        or taxa['proveniencia']['sha256'] != a['sha256'] or taxa['valor_original'] != a['valor_original']):
                    raise AssertionError('A API divergiu da amostra independente DAD09.')
                resultados.append(dict(ano=a['ano'], tipo=a['tipo'], indicador=a['indicador'],
                                       resultado='aprovado', taxa_percentual=taxa['taxa_percentual']))
            response = await cliente.get('/distorcao-idade-serie/filtros')
            if response.status_code != 200 or response.json()['data']['anos'] != [2022, 2023, 2024, 2025]:
                raise AssertionError('Disponibilidade de filtros divergente.')
        async with engine.connect() as conn:
            depois = await conn.scalar(text('SELECT count(*) FROM gold.fato_tdi_municipal'))
        if antes != 12 or depois != antes:
            raise AssertionError('Contagem das amostras divergente.')
        return dict(data_utc=datetime.now(timezone.utc).isoformat(), postgresql=versao,
                    api_somente_leitura=readonly, amostras=resultados, filtros_aprovados=True,
                    modelo_dad10_sha256=hashlib.sha256(Path(__file__).with_name('modelo_dad10.sql').read_bytes()).hexdigest(),
                    tdi_disponivel_no_banco_sie=tdi_sie, linhas_antes=antes, linhas_depois=depois,
                    base_temporaria_removida=True,
                    limite='Amostras oficiais em banco isolado. A carga integral da DAD10 no banco SIE e o aceite continuam pendentes.')
    finally:
        if engine is not None:
            await engine.dispose()
        try:
            if criada:
                await admin.execute(f'DROP DATABASE "{nome}"')
        finally:
            await admin.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    result = asyncio.run(validar(args))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
