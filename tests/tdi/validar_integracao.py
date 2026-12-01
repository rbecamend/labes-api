"""Reconcilia a API BE16 com a carga integral DAD10 e os CSVs independentes DAD09.

Lê a dimensão do SIE local, cria exclusivamente be16_integracao_<uuid>, executa
o pipeline fornecido por --dad10-dir nessa base e a remove mesmo após falha.
As requisições usam a aplicação real e conexões somente leitura.
Com --usar-banco-local, apenas consulta os dados já carregados no SIE local;
esse modo não cria banco nem executa o pipeline.
"""
import argparse
import asyncio
import csv
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import importlib.util
import json
import logging
from pathlib import Path
import sys
from uuid import uuid4

from dotenv import load_dotenv


def conferir(condicao, mensagem):
    if not condicao:
        raise AssertionError(mensagem)


def canonico(valor):
    return None if valor is None else format(Decimal(str(valor)).normalize(), 'f')


def fingerprint(rows):
    payload = json.dumps(sorted(rows), ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(payload.encode()).hexdigest()


def ler_referencia(pasta, referencia):
    """CSV independente, sem usar o parser ou os valores produzidos pela DAD10."""
    registros, arquivos = {}, {}
    for ano, ref in referencia.items():
        arquivo = pasta / f'normalizado_{ano}.csv'
        arquivos[arquivo.name] = hashlib.sha256(arquivo.read_bytes()).hexdigest()
        fatos = []
        with arquivo.open(encoding='utf-8-sig', newline='') as stream:
            for r in csv.DictReader(stream):
                chave = (int(r['codigo']), int(ano), r['localizacao'], r['dependencia'], r['campo'])
                conferir(chave not in registros, f'Chave DAD09 duplicada: {chave}')
                valor = None if r['valor'] == '--' else canonico(r['valor'])
                estado = 'sem_taxa_publicada' if valor is None else 'disponivel'
                registros[chave] = (valor, estado)
                fatos.append([*chave, valor, estado, '--' if valor is None else valor])
        conferir(len(fatos) == ref['medidas'], f'{ano}: contagem DAD09 divergente')
        conferir(fingerprint(fatos) == ref['sha256_medidas'], f'{ano}: hash DAD09 divergente')
    return registros, arquivos


async def snapshot(conn):
    rows = await conn.fetch('SELECT to_jsonb(t)::text AS payload '
                            'FROM gold.fato_tdi_municipal t ORDER BY payload')
    return fingerprint([r['payload'] for r in rows])


async def reconciliar_api(cliente, referencia, esperados, municipios, datas_carga):
    from app.domain.distorcao_idade_serie import CATALOGO_TDI, DependenciaTdi, LocalizacaoTdi

    base = '/distorcao-idade-serie'
    resposta = await cliente.get(base + '/filtros')
    conferir(resposta.status_code == 200, 'Catálogo indisponível')
    catalogo = resposta.json()['data']
    conferir(catalogo['fonte']['data_carga'] == max(datas_carga.values()), 'Data do catálogo global divergente')
    conferir(catalogo['municipios'] == municipios, 'Municípios do catálogo divergentes')
    conferir(catalogo['anos'] == sorted(map(int, referencia)), 'Anos do catálogo divergentes')
    conferir(catalogo['dependencias'] == [d.value for d in DependenciaTdi], 'Redes divergentes')
    conferir(catalogo['localizacoes'] == [l.value for l in LocalizacaoTdi], 'Localizações divergentes')
    conferir([i['chave'] for i in catalogo['indicadores']] == [i.chave for i in CATALOGO_TDI],
             'Indicadores do catálogo divergentes')

    limite = asyncio.Semaphore(4)

    async def consultar(municipio, ano, dependencia, localizacao):
        codigo = municipio['co_municipio']
        async with limite:
            response = await cliente.get(f'{base}/municipios/{codigo}', params={
                'ano': ano, 'dependencia': dependencia, 'localizacao': localizacao,
            })
        recorte = (codigo, ano, localizacao, dependencia)
        conferir(response.status_code == 200, f'HTTP {response.status_code}: {recorte}')
        data = response.json()['data']
        conferir(data['municipio'] == municipio, f'Município divergente: {recorte}')
        conferir(data['filtros'] == dict(ano=ano, dependencia=dependencia,
                 localizacao=localizacao, indicadores=[i.chave for i in CATALOGO_TDI]),
                 f'Filtros divergentes: {recorte}')
        conferir(len(data['taxas']) == 17, f'Quantidade de indicadores divergente: {recorte}')
        conferir(data['fonte']['data_carga'] == datas_carga[(codigo, ano)], 'Data de carga do município/ano divergente')
        fatos, ausentes, zeros, marcadores = [], 0, 0, 0
        for indicador, taxa in zip(CATALOGO_TDI, data['taxas'], strict=True):
            chave = (*recorte, indicador.campo_inep)
            conferir(taxa['indicador'] == indicador.chave, f'Indicador divergente: {chave}')
            esperado = esperados.get(chave)
            if esperado is None:
                conferir(taxa['estado'] == 'sem_registro' and taxa['taxa_percentual'] is None
                         and taxa['valor_original'] is None and taxa['proveniencia'] is None,
                         f'Ausência de registro divergente: {chave}')
                ausentes += 1
                continue
            valor, estado = esperado
            conferir(canonico(taxa['taxa_percentual']) == valor, f'Taxa divergente: {chave}')
            conferir(taxa['estado'] == ('nao_informado' if valor is None else 'disponivel'),
                     f'Estado divergente: {chave}')
            original = '--' if valor is None else canonico(taxa['valor_original'])
            conferir(original == ('--' if valor is None else valor), f'Valor original divergente: {chave}')
            if valor is None:
                conferir(taxa['valor_original'] == '--', f'Marcador original divergente: {chave}')
            proveniencia = taxa['proveniencia']
            conferir(proveniencia['sha256'] == referencia[str(ano)]['zip_sha256']
                     and proveniencia['arquivo'] == f'TDI_{ano}_MUNICIPIOS.zip'
                     and proveniencia['planilha'] == f'TDI_{ano}_MUNICIPIOS/TDI_MUNICIPIOS_{ano}.xlsx'
                     and proveniencia['linha'] >= 10, f'Proveniência divergente: {chave}')
            for amostra in referencia[str(ano)]['amostras'].values():
                if chave == (amostra['codigo'], ano, amostra['localizacao'],
                              amostra['dependencia'], amostra['campo']):
                    conferir(proveniencia['linha'] == amostra['linha'],
                             f'Linha física da amostra DAD09 divergente: {chave}')
            fatos.append([*chave, valor, estado, original])
            zeros += valor == '0'
            marcadores += valor is None
        return fatos, ausentes, zeros, marcadores

    totais = dict(requisicoes_visao_geral=0, medidas_publicadas=0, sem_registro=0, zeros=0, marcadores=0)
    anuais = {}
    for titulo, ref in referencia.items():
        ano = int(titulo)
        resultados = await asyncio.gather(*(consultar(m, ano, d.value, l.value)
            for m in municipios for d in DependenciaTdi for l in LocalizacaoTdi))
        fatos = [fato for resultado in resultados for fato in resultado[0]]
        digest = fingerprint(fatos)
        conferir(len(fatos) == ref['medidas'] and digest == ref['sha256_medidas'],
                 f'{ano}: resposta HTTP diverge do hash integral DAD09')
        anuais[titulo] = dict(medidas=len(fatos), sha256_medidas_http=digest,
                             sha256_medidas_dad09=ref['sha256_medidas'])
        totais['requisicoes_visao_geral'] += len(resultados)
        totais['medidas_publicadas'] += len(fatos)
        for chave, pos in [('sem_registro', 1), ('zeros', 2), ('marcadores', 3)]:
            totais[chave] += sum(r[pos] for r in resultados)
        print(f'{ano}: {len(fatos)} medidas e {len(resultados)} recortes HTTP conciliados', flush=True)

    # Exercita filtros opcionais, ano padrão e erros na aplicação real.
    for m in municipios:
        for ano in map(int, referencia):
            response = await cliente.get(base + '/filtros', params={'co_municipio': m['co_municipio'], 'ano': ano})
            conferir(response.status_code == 200, 'Filtro municipal indisponível')
            data = response.json()['data']
            conferir(data['anos'] == [ano] and data['municipios'] == [m], 'Filtro municipal divergente')
            conferir(data['fonte']['data_carga'] == datas_carga[(m['co_municipio'], ano)],
                     'Data de carga do catálogo filtrado divergente')
    response = await cliente.get(base + '/municipios/1500107')
    conferir(response.status_code == 200 and response.json()['data']['filtros']['ano'] == 2025,
             'Ano padrão divergente')
    for path, params, status in [('/municipios/9999999', {}, 404),
                                ('/municipios/1500107', {'ano': 2021}, 422),
                                ('/municipios/1500107', {'dependencia': 'Publica'}, 422)]:
        conferir((await cliente.get(base + path, params=params)).status_code == status,
                 f'Tratamento HTTP divergente: {path}/{params}')
    totais['catalogos_filtrados'] = len(municipios) * len(referencia)
    return dict(totais=totais, exercicios=anuais)


async def validar(args):
    load_dotenv(args.env_file, override=True)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import asyncpg
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import URL, text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from app.core.config import settings
    from app.core.dependencies import get_distorcao_idade_serie_repository
    from app.repositories.distorcao_idade_serie_repository import DistorcaoIdadeSerieRepository
    from main import app

    logging.getLogger('httpx').setLevel(logging.WARNING)
    conferir(settings.db_host in ('127.0.0.1', 'localhost', '::1'), 'Validação requer banco local')
    referencia = json.loads((args.dad10_dir / 'referencia_dad09.json').read_text(encoding='utf-8-sig'))
    esperados, hashes_csv = ler_referencia(args.dad09_dir, referencia)
    paths = [args.zips_dir / f'TDI_{ano}_MUNICIPIOS.zip' for ano in referencia]
    for ano, path in zip(referencia, paths, strict=True):
        conferir(hashlib.sha256(path.read_bytes()).hexdigest() == referencia[ano]['zip_sha256'],
                 f'{ano}: edição do ZIP difere da DAD09')
    spec = importlib.util.spec_from_file_location('pipeline_dad10', args.dad10_dir / 'carregar.py')
    pipeline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pipeline)
    acesso = dict(host=settings.db_host, port=settings.db_port, user=settings.db_user,
                  password=settings.db_pass, timeout=5, command_timeout=30)
    usar_banco_local = args.usar_banco_local
    nome = settings.db_name if usar_banco_local else 'be16_integracao_' + uuid4().hex
    admin = await asyncpg.connect(database=settings.db_name, **acesso)
    engine, criada = None, False
    try:
        async with admin.transaction(readonly=True):
            dim = await admin.fetch('SELECT co_municipio,no_municipio FROM gold.dim_municipio ORDER BY 1')
            tdi_sie = await admin.fetchval("SELECT to_regclass('gold.fato_tdi_municipal') IS NOT NULL")
        conferir(all([r[0] for r in dim] == ref['codigos'] for ref in referencia.values()),
                 'Dimensão SIE difere do recorte DAD09')
        if usar_banco_local:
            conferir(tdi_sie, 'Carregue a DAD10 no PostgreSQL local antes da conferência')
            async with admin.transaction(readonly=True):
                antes = await snapshot(admin)
            print('Conferindo a carga existente no SIE local, somente leitura...', flush=True)
        else:
            await admin.execute(f'CREATE DATABASE "{nome}" TEMPLATE template0')
            criada = True
            conn = await asyncpg.connect(database=nome, **acesso)
            try:
                await conn.execute('CREATE SCHEMA gold; CREATE SCHEMA silver; '
                    'CREATE TABLE gold.dim_municipio(co_municipio integer PRIMARY KEY,no_municipio text NOT NULL)')
                await conn.copy_records_to_table('dim_municipio', schema_name='gold', records=dim)
                print('Executando o pipeline DAD10 em base temporária exclusiva...', flush=True)
                cargas = await pipeline.carregar(conn, paths,
                    hashes={ano: ref['zip_sha256'] for ano, ref in referencia.items()})
                conferir(cargas == {int(a): r['medidas'] for a, r in referencia.items()}, 'Carga incompleta')
                antes = await snapshot(conn)
            finally:
                await conn.close()
        engine = create_async_engine(URL.create('postgresql+asyncpg', username=settings.db_user,
            password=settings.db_pass, host=settings.db_host, port=settings.db_port, database=nome),
            pool_size=4, max_overflow=0, connect_args={'timeout': 5, 'server_settings': {
                'default_transaction_read_only': 'on', 'statement_timeout': '15000',
                'application_name': 'be16_integracao_readonly'}})
        repo = DistorcaoIdadeSerieRepository(async_sessionmaker(engine), semaphore=asyncio.Semaphore(4))
        app.dependency_overrides[get_distorcao_idade_serie_repository] = lambda: repo
        async with engine.connect() as session:
            readonly = await session.scalar(text("SHOW transaction_read_only"))
            versao = await session.scalar(text('SHOW server_version'))
            cargas = (await session.execute(text('SELECT co_municipio,ano,carregado_em FROM gold.tdi_carga_municipal'))).mappings().all()
        datas_carga = {(r['co_municipio'], r['ano']): r['carregado_em'].astimezone(timezone.utc).date().isoformat()
                      for r in cargas}
        conferir(set(datas_carga) == {(r[0], int(ano)) for r in dim for ano in referencia},
                 'Metadados de carga incompletos para os 22 municípios e quatro anos')
        conferir(readonly == 'on', 'API precisa de conexões somente leitura')
        async with AsyncClient(transport=ASGITransport(app=app), base_url='http://validacao-local') as cliente:
            resultado = await reconciliar_api(cliente, referencia, esperados, [dict(r) for r in dim], datas_carga)
        async with engine.connect() as session:
            rows = (await session.execute(text('SELECT to_jsonb(t)::text AS payload '
                            'FROM gold.fato_tdi_municipal t ORDER BY payload'))).mappings()
            depois = fingerprint([r['payload'] for r in rows])
        conferir(antes == depois, 'Dados da Gold mudaram durante as consultas')
        return dict(resultado='aprovado', data_utc=datetime.now(timezone.utc).isoformat(),
            postgresql=versao, api_somente_leitura=readonly,
            aplicacao=('main.app com repositório em modo somente leitura no SIE local' if usar_banco_local
                       else 'main.app com dependência de repositório isolada'),
            **resultado, sha256_gold_antes=antes, sha256_gold_depois=depois,
            metadados_carga=dict(registros=len(cargas), data_minima=min(datas_carga.values()),
                                data_maxima=max(datas_carga.values()), rf38_conferida=True),
            sha256_csv_dad09=hashes_csv, sha256_pipeline_dad10={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (args.dad10_dir / 'carregar.py', args.dad10_dir / 'modelo.sql')},
            tdi_disponivel_no_banco_sie=tdi_sie,
            ambiente='sie_local' if usar_banco_local else 'base_temporaria',
            base_temporaria_removida=None if usar_banco_local else True,
            limite='Validação técnica local; implantação em outros ambientes e homologação metodológica não fazem parte desta execução.')
    finally:
        app.dependency_overrides.pop(get_distorcao_idade_serie_repository, None)
        if engine is not None:
            await engine.dispose()
        try:
            if criada:
                await admin.execute(f'DROP DATABASE "{nome}"')
        finally:
            await admin.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('env-file', 'dad10-dir', 'dad09-dir', 'zips-dir', 'output'):
        parser.add_argument('--' + option, required=True, type=Path)
    parser.add_argument('--usar-banco-local', action='store_true',
                        help='Apenas consulta a carga já existente no SIE local; não cria nem altera objetos.')
    args = parser.parse_args()
    resultado = asyncio.run(validar(args))
    args.output.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(resultado['totais'], ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
