"""HTTP + SQL com DAD13/DAD15 reais e uma população escolar sintética isolada."""
import base64
import csv
import hashlib
import json
import lzma
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, insert

from app.core import dependencies
from app.core.exceptions import SourceDataInconsistentError
from app.models.acessibilidade import dim_municipio, fato_acessibilidade
from app.models.conectividade import fato_conectividade
from app.models.infraestrutura import infraestrutura_comum
from app.repositories import gastos_escola_repository as repo
from app.repositories.gastos_educacao_repository import gasto_educacao_dca
from main import app

ROTA = '/gastos-educacao/escolas/15000001/comparacao'
PARAMS = dict(ano_inicio=2024, ano_fim=2025, conta='12.361', indicador='infraestrutura')


def gravar(destino, linhas):
    with destino.open('w', encoding='utf-8-sig', newline='') as arq:
        writer = csv.DictWriter(arq, fieldnames=list(linhas[0]))
        writer.writeheader()
        writer.writerows(linhas)


@pytest.fixture
async def api(tmp_path, monkeypatch):
    docs = repo.DOCS
    dados = list(repo._linhas(docs / 'matriz_finbra_postgresql.csv'))
    mapa = 'municipios_regioes_ibge.csv'
    (tmp_path / mapa).write_bytes((docs / mapa).read_bytes())
    escola = tmp_path / 'escolas_elegiveis.csv'
    linhas, resumo = [], []
    for ano in [2024, 2025]:
        for municipio, codigos in [(1504604, [15000001, 15000002, 15000003]), (1501709, [15000004])]:
            resumo.append(dict(ano=ano, co_municipio=municipio, registros=len(codigos),
                               elegiveis_escolares=len(codigos)))
            for codigo in codigos:
                linhas.append(dict(
                    ano=ano, co_entidade=codigo, co_municipio=municipio, no_entidade='Escola teste',
                    dependencia_administrativa=3, situacao_funcionamento=1,
                    oferece_ensino_fundamental=True, elegivel_escolar=True,
                    possui_dados_infraestrutura=True, possui_dados_acessibilidade=True,
                    possui_dados_conectividade=True,
                ))
    gravar(escola, linhas)
    gravar(tmp_path / 'resumo_elegibilidade_municipal.csv', resumo)
    monkeypatch.setattr(repo, 'DOCS', tmp_path)
    monkeypatch.setattr(dependencies.settings, 'dad14_csv', str(escola))

    engine = create_engine('sqlite://')
    with engine.begin() as db:
        for schema in ('gold', 'silver'):
            db.exec_driver_sql(f"ATTACH DATABASE ':memory:' AS {schema}")
        for table in (dim_municipio, gasto_educacao_dca, infraestrutura_comum,
                      fato_acessibilidade, fato_conectividade):
            table.create(db)
        municipios = {int(r['ibge']): r['municipio'] for r in dados}
        db.execute(insert(dim_municipio), [
            dict(co_municipio=c, no_municipio=n) for c, n in municipios.items()
        ])
        db.execute(insert(gasto_educacao_dca), [
            dict(co_municipio=int(r['ibge']), exercicio=int(r['exercicio']), conta=r['conta'],
                 estado_fonte=r['estado'], data_carga=datetime.fromisoformat(r['data_carga']),
                 url_dca=r['url_dca'],
                 valor_centavos=int(Decimal(r['valor_brl']) * 100) if r['valor_brl'] else None)
            for r in dados
        ])
        for codigo, valor in [(15000001, 1), (15000002, 0), (15000003, 1)]:
            db.execute(insert(infraestrutura_comum).values(
                CO_ENTIDADE=codigo, NU_ANO_CENSO=2024, CO_MUNICIPIO=1504604, IN_BANHEIRO=valor,
            ))
            db.execute(insert(fato_acessibilidade).values(
                co_entidade=codigo, nu_ano_censo=2024, in_acessibilidade_rampas=valor,
            ))
            db.execute(insert(fato_conectividade).values(
                co_entidade=codigo, nu_ano_censo=2024, in_internet=valor,
            ))

        class Sessao:
            async def execute(self, stmt):
                return db.execute(stmt)

        @asynccontextmanager
        async def fabrica():
            yield Sessao()

        monkeypatch.setattr(dependencies, 'SessionLocal', fabrica)
        async with AsyncClient(transport=ASGITransport(app=app), base_url='http://teste') as client:
            yield client, db, escola, docs
    engine.dispose()


@pytest.mark.parametrize('area', ['infraestrutura', 'acessibilidade', 'conectividade'])
async def test_serie_real_dca_mocajuba_e_pares_escolares_simulados(api, area):
    client, _, _, docs = api
    resp = await client.get(ROTA, params=PARAMS | {'indicador': area})
    assert resp.status_code == 200, resp.text
    data = resp.json()['data']
    assert data['regiao_imediata'] == 'Cametá'
    a, b = data['pontos']
    assert a['comparavel'] is True
    assert b['comparavel'] is False
    assert a['gasto_municipal']['valor'] == '68799916.83'
    assert a['gasto_municipal']['participacao_percentual'] == 84.60
    assert a['referencia_regional']['media'] == '145951631.99'
    assert a['municipios_com_dados'] == [1502103, 1504000, 1505205]
    assert Decimal(a['indicador_escola_percentual']) == 100
    assert a['referencia_escolas']['media'] == '50.00'
    assert a['referencia_escolas']['pares_validos'] == 2
    assert b['gasto_municipal']['disponibilidade'] == 'anexo_sem_linhas'
    assert b['gasto_municipal']['valor'] is None
    assert b['situacao_escola'] == 'sem_dados'
    for ponto in data['pontos']:
        ano = ponto['gasto_municipal']['ano']
        ref = next(r for r in repo._linhas(docs / 'medias_regionais.csv')
                   if r['co_municipio'] == '1504604' and r['conta'] == '12.361' and int(r['ano']) == ano)
        assert ponto['referencia_regional']['media'] == ref['media_regional_valor']


async def test_sem_pares_e_municipio_conhecido_sem_linhas(api):
    client, db, _, _ = api
    db.execute(gasto_educacao_dca.delete().where(gasto_educacao_dca.c.co_municipio == 1501709))
    resp = await client.get(ROTA.replace('15000001', '15000004'), params=PARAMS | {'conta': '12'})
    assert resp.status_code == 200
    for p in resp.json()['data']['pontos']:
        assert p['referencia_regional']['disponibilidade'] == 'sem_pares'
        assert p['referencia_escolas']['disponibilidade'] == 'sem_pares'
        assert p['gasto_municipal']['disponibilidade'] == 'lacuna'


async def test_rejeita_amostra_e_falha_de_configuracao(api, monkeypatch):
    client, _, _, docs = api
    for caminho in (None, str(docs / 'amostra_escolas_elegiveis.csv')):
        monkeypatch.setattr(dependencies.settings, 'dad14_csv', caminho)
        resp = await client.get(ROTA, params=PARAMS)
        assert resp.status_code == 503
    monkeypatch.setattr(repo, 'DOCS', docs)
    with pytest.raises(SourceDataInconsistentError):
        repo._catalogo(str(docs / 'amostra_escolas_elegiveis.csv'))


async def test_catalogo_no_ambiente_equivale_ao_arquivo(api, monkeypatch):
    client, _, arquivo, _ = api
    esperado = await client.get(ROTA, params=PARAMS)
    assert esperado.status_code == 200
    dados = arquivo.read_bytes()
    pacote = base64.b64encode(lzma.compress(dados)).decode('ascii')
    fonte = 'env:xz:2:' + hashlib.sha256(dados).hexdigest()
    monkeypatch.setenv('DAD14_XZ_01', pacote[:50])
    monkeypatch.setenv('DAD14_XZ_02', pacote[50:])
    monkeypatch.setattr(dependencies.settings, 'dad14_csv', fonte)
    arquivo.unlink()
    resposta = await client.get(ROTA, params=PARAMS)
    assert resposta.status_code == 200
    assert resposta.json() == esperado.json()


async def test_pacote_dad14_invalido_retorna_503(api, monkeypatch):
    client, _, arquivo, _ = api
    dados = arquivo.read_bytes()
    pacote = base64.b64encode(lzma.compress(dados)).decode('ascii')
    fonte = 'env:xz:2:' + hashlib.sha256(dados).hexdigest()
    monkeypatch.setenv('DAD14_XZ_01', pacote[:50])
    monkeypatch.delenv('DAD14_XZ_02', raising=False)
    for origem, parte in [(fonte, None), (fonte, '!!'), (fonte, pacote[50:-4]),
                          ('env:xz:2:' + '0' * 64, pacote[50:])]:
        if parte is not None:
            monkeypatch.setenv('DAD14_XZ_02', parte)
        monkeypatch.setattr(dependencies.settings, 'dad14_csv', origem)
        resposta = await client.get(ROTA, params=PARAMS)
        assert resposta.status_code == 503
        assert resposta.json()['code'] == 'source_data_inconsistent'
        assert pacote[:50] not in resposta.text


async def test_filtros_e_escola_inexistente(api):
    client, *_ = api
    for erro in [{'ano_inicio': 2025}, {'conta': '12.362'}, {'indicador': 'outro'}]:
        assert (await client.get(ROTA, params=PARAMS | erro)).status_code == 422
    assert (await client.get(ROTA.replace('15000001', '15999999'), params=PARAMS)).status_code == 404


async def test_municipio_ausente_no_cadastro_financeiro_e_inconsistencia(api):
    client, db, *_ = api
    db.execute(dim_municipio.delete().where(dim_municipio.c.co_municipio == 1504604))
    resp = await client.get(ROTA, params=PARAMS)
    assert resp.status_code == 503
    assert resp.json()['code'] == 'source_data_inconsistent'


async def test_troca_de_rede_e_lacuna_escolar_nao_repetem_indicador(api):
    client, _, arquivo, _ = api
    linhas = list(repo._linhas(arquivo))
    for r in linhas:
        if r['ano'] == '2025' and r['co_entidade'] == '15000001':
            r.update(elegivel_escolar='False', dependencia_administrativa='2')
    gravar(arquivo, linhas)
    resumo = arquivo.parent / 'resumo_elegibilidade_municipal.csv'
    grupos = list(repo._linhas(resumo))
    for r in grupos:
        if r['ano'] == '2025' and r['co_municipio'] == '1504604':
            r['elegiveis_escolares'] = 2
    gravar(resumo, grupos)
    resp = await client.get(ROTA, params=PARAMS)
    ultimo = resp.json()['data']['pontos'][-1]
    assert ultimo['situacao_escola'] == 'sem_vinculo'
    assert ultimo['indicador_escola_percentual'] is None
    assert ultimo['referencia_escolas']['disponibilidade'] == 'lacuna'
    lista = await client.get('/gastos-educacao/municipios/1504604/escolas',
                             params={'ano_inicio': 2024, 'ano_fim': 2025})
    assert lista.json()['data'][0]['anos_elegiveis'] == [2024]


async def test_seletor_fe24_filtra_periodo_municipio_e_preserva_lacuna_dca(api):
    client, *_ = api
    url = '/gastos-educacao/municipios/1504604/escolas'
    params = {'ano_inicio': 2024, 'ano_fim': 2025}
    resposta = await client.get(url, params=params, headers={'Origin': 'http://localhost:4200'})
    assert resposta.status_code == 200
    assert resposta.headers['access-control-allow-origin'] == 'http://localhost:4200'
    assert resposta.json()['data'] == [
        {'co_entidade': codigo, 'no_entidade': 'Escola teste', 'anos_elegiveis': [2024, 2025]}
        for codigo in (15000001, 15000002, 15000003)
    ]
    assert (await client.get(url, params=params | {'ano_fim': 2024})).status_code == 422
    assert (await client.get(url.replace('1504604', '1599999'), params=params)).status_code == 404
    assert (await client.get(url, params={'ano_inicio': 2022, 'ano_fim': 2023})).json()['data'] == []


@pytest.mark.parametrize('area,tabela,extras,total', [
    ('acessibilidade', fato_acessibilidade, {
        'in_acessibilidade_elevador': 0, 'in_acessibilidade_inexistente': 1,
        'qt_salas_utilizadas_acessiveis': 3, 'tp_aee': 2,
    }, 10),
    ('conectividade', fato_conectividade, {
        'in_computador': 0, 'in_redes_sociais': 9, 'qt_tablet_aluno': 6, 'tp_rede_local': 9,
    }, 13),
])
async def test_presenca_binaria_tem_cobertura_e_ignora_codigos_e_contagens(api, area, tabela, extras, total):
    client, db, *_ = api
    db.execute(tabela.update().where(tabela.c.co_entidade == 15000001).values(**extras))
    resp = await client.get(ROTA, params=PARAMS | {'indicador': area})
    assert resp.status_code == 200
    data = resp.json()['data']
    assert area in data['fonte_escolar']
    a, b = data['pontos']
    assert a['cobertura_indicador'] == {'positivos': 1, 'validos': 2, 'total': total}
    assert Decimal(a['indicador_escola_percentual']) == 50
    assert b['indicador_escola_percentual'] is None and b['cobertura_indicador'] is None


def test_respostas_invalidas_nao_sao_zeros():
    valor, cobertura = repo._medir([None, 9, 2, -1])
    assert valor is None and cobertura.validos == 0
    valor, cobertura = repo._medir([0, None, 9])
    assert valor == 0 and cobertura.validos == 1


def contrato_be21():
    """Recorte autocontido para gerar o cliente da FE24, sem rotas de outros painéis."""
    spec = app.openapi()
    caminhos = {k: v for k, v in spec['paths'].items()
                if k.startswith('/gastos-educacao/') and '/escolas' in k}
    modelos = {}

    def coletar(objeto):
        if isinstance(objeto, list):
            for item in objeto:
                coletar(item)
        elif isinstance(objeto, dict):
            if '$ref' in objeto:
                nome = objeto['$ref'].split('/')[-1]
                if nome not in modelos:
                    modelos[nome] = spec['components']['schemas'][nome]
                    coletar(modelos[nome])
            for item in objeto.values():
                coletar(item)

    coletar(caminhos)
    return {'openapi': spec['openapi'], 'info': spec['info'], 'paths': caminhos,
            'components': {'schemas': modelos}}


def test_contrato_publicado_da_fe24_acompanha_as_rotas():
    contrato = json.loads((repo.DOCS / 'openapi-be21.json').read_text(encoding='utf-8'))
    assert len(contrato['paths']) == 2
    assert contrato == contrato_be21()
