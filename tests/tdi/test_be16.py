from decimal import Decimal
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import delete, insert, update
from sqlalchemy.exc import SQLAlchemyError

from app.core.dependencies import get_distorcao_idade_serie_service
from app.core.exceptions import AppError, app_error_handler
from app.domain.distorcao_idade_serie import CATALOGO_TDI, POR_CAMPO_INEP
from app.models.distorcao_idade_serie import fato_tdi_municipal, tdi_carga_municipal
from app.routes.distorcao_idade_serie import router
from app.schemas.distorcao_idade_serie import TaxaTdi
from app.services.distorcao_idade_serie_service import DistorcaoIdadeSerieService
from tests.tdi.conftest import AMOSTRAS, RepositorioSqlite, linha

BASE = '/distorcao-idade-serie'


@pytest.mark.parametrize('path,params,esperada', [
    ('/municipios/1500107', {'ano': 2022}, '2026-11-30'),
    ('/filtros', {'co_municipio': 1500107, 'ano': 2022}, '2026-11-30'),
    ('/filtros', {}, '2026-12-02'),
])
async def test_data_carga_persistida_respeita_municipio_e_ano(banco, path, params, esperada):
    with banco.begin() as conn:
        conn.execute(insert(tdi_carga_municipal), [
            dict(co_municipio=1500107, ano=2022, carregado_em=datetime(2026, 11, 30, 18, tzinfo=timezone.utc)),
            dict(co_municipio=1500602, ano=2022, carregado_em=datetime(2026, 12, 1, tzinfo=timezone.utc)),
            dict(co_municipio=1500107, ano=2025, carregado_em=datetime(2026, 12, 2, tzinfo=timezone.utc)),
        ])
    response = await get(banco, BASE + path, params)
    assert response.status_code == 200
    assert response.json()['data']['fonte']['data_carga'] == esperada


async def test_carga_anterior_sem_metadado_preserva_data_desconhecida(banco):
    response = await get(banco, f'{BASE}/municipios/1500107', {'ano': 2022})
    data = response.json()['data']
    assert data['fonte']['data_carga'] is None
    assert any('Data de carga desconhecida' in aviso for aviso in data['metodologia']['avisos'])


def app_com_servico(service):
    app = FastAPI()
    app.add_exception_handler(AppError, app_error_handler)
    app.include_router(router)

    async def get_service():
        return service

    app.dependency_overrides[get_distorcao_idade_serie_service] = get_service
    return app


async def get(banco, path, params=None):
    service = DistorcaoIdadeSerieService(RepositorioSqlite(banco))
    async with AsyncClient(transport=ASGITransport(app=app_com_servico(service), raise_app_exceptions=False),
                           base_url='http://testserver') as client:
        return await client.get(path, params=params)


@pytest.mark.parametrize('amostra', AMOSTRAS, ids=[f"{a['ano']}-{a['tipo']}" for a in AMOSTRAS])
async def test_concilia_12_amostras_independentes_dad09(banco, amostra):
    chave = POR_CAMPO_INEP[amostra['indicador']].chave
    response = await get(banco, f"{BASE}/municipios/{amostra['co_municipio']}", {
        'ano': amostra['ano'], 'dependencia': amostra['dependencia'],
        'localizacao': amostra['localizacao'], 'indicadores': chave,
    })
    assert response.status_code == 200
    data = response.json()['data']
    taxa = data['taxas'][0]
    assert taxa['indicador'] == chave
    assert taxa['estado'] == ('nao_informado' if amostra['taxa'] is None else 'disponivel')
    assert taxa['taxa_percentual'] == (float(amostra['taxa']) if amostra['taxa'] is not None else None)
    assert taxa['valor_original'] == amostra['valor_original']
    assert taxa['proveniencia']['sha256'] == amostra['sha256']
    assert taxa['proveniencia']['linha'] == amostra['linha']
    assert data['fonte']['data_carga'] is None
    assert data['metodologia']['homologada'] is False


async def test_padrao_ultimo_ano_e_17_indicadores_em_ordem(banco):
    response = await get(banco, f'{BASE}/municipios/1500107')
    assert response.status_code == 200
    data = response.json()['data']
    assert data['filtros']['ano'] == 2025
    assert len(data['taxas']) == 17
    assert [t['indicador'] for t in data['taxas']] == [i.chave for i in CATALOGO_TDI]
    assert len({i.campo_inep for i in CATALOGO_TDI}) == 17


async def test_catalogo_reflete_disponibilidade_e_aceita_marcadores(banco):
    response = await get(banco, f'{BASE}/filtros')
    assert response.status_code == 200
    data = response.json()['data']
    assert data['anos'] == [2022, 2023, 2024, 2025]
    assert data['dependencias'] == ['Total', 'Privada']
    assert data['localizacoes'] == ['Total', 'Rural']
    assert 'medio_4_serie' in [i['chave'] for i in data['indicadores']]
    assert 1501402 not in [m['co_municipio'] for m in data['municipios']]
    response = await get(banco, f'{BASE}/filtros', {'co_municipio': 1500107, 'ano': 2022})
    assert response.status_code == 200
    data = response.json()['data']
    assert data['anos'] == [2022]
    assert [m['co_municipio'] for m in data['municipios']] == [1500107]


async def test_municipio_da_dimensao_sem_registro_distingue_404(banco):
    response = await get(banco, f'{BASE}/municipios/1501402', {'ano': 2023})
    assert response.status_code == 200
    assert all(t['estado'] == 'sem_registro' and t['taxa_percentual'] is None
               and t['proveniencia'] is None for t in response.json()['data']['taxas'])
    assert (await get(banco, f'{BASE}/municipios/9999999')).status_code == 404
    assert (await get(banco, f'{BASE}/filtros', {'co_municipio': 9999999})).status_code == 404


@pytest.mark.parametrize('dependencia', ['Total', 'Pública', 'Municipal', 'Estadual', 'Federal', 'Privada'])
async def test_preserva_cada_agregado_oficial_sem_media(banco, dependencia):
    # Casos sintéticos complementam as 12 células oficiais; não são dados INEP.
    base = linha(AMOSTRAS[0])
    with banco.begin() as conn:
        for n, rede in enumerate(['Pública', 'Municipal', 'Estadual', 'Federal', 'Privada'], 1):
            conn.execute(insert(fato_tdi_municipal), [{**base, 'dependencia': rede,
                'taxa': n, 'valor_original': str(n), 'arquivo': 'SINTETICO.zip', 'sha256': 'a' * 64}])
    response = await get(banco, f'{BASE}/municipios/1500107', {
        'ano': 2022, 'dependencia': dependencia, 'indicadores': 'fundamental_total',
    })
    assert response.status_code == 200
    esperado = {'Total': 19.5, 'Pública': 1, 'Municipal': 2, 'Estadual': 3, 'Federal': 4, 'Privada': 5}
    assert response.json()['data']['taxas'][0]['taxa_percentual'] == esperado[dependencia]


@pytest.mark.parametrize('params', [
    {'ano': 2021}, {'ano': 2026}, {'ano': 'abc'}, {'dependencia': 'Publica'},
    {'localizacao': 'Todos'}, {'indicadores': 'FUN_CAT_0'}, {'indicadores': ''},
    [('indicadores', 'medio_total'), ('indicadores', 'medio_total')],
])
async def test_rejeita_parametros_invalidos(banco, params):
    response = await get(banco, f'{BASE}/municipios/1500107', params)
    assert response.status_code == 422


async def test_ano_na_faixa_mas_nao_carregado_retorna_422(banco):
    with banco.begin() as conn:
        conn.execute(delete(fato_tdi_municipal).where(fato_tdi_municipal.c.ano == 2023))
    response = await get(banco, f'{BASE}/municipios/1500107', {'ano': 2023})
    assert response.status_code == 422
    assert response.json()['code'] == 'validation_error'


@pytest.mark.parametrize('alteracoes', [
    {'taxa': 101, 'valor_original': '101'}, {'taxa': -1, 'valor_original': '-1'},
    {'taxa': None, 'disponibilidade': 'disponivel'},
    {'disponibilidade': 'desconhecida'}, {'valor_original': '999'}, {'sha256': 'invalido'},
])
async def test_fonte_inconsistente_nao_publica_taxa(banco, alteracoes):
    t = fato_tdi_municipal.c
    with banco.begin() as conn:
        conn.execute(update(fato_tdi_municipal).where(t.ano == 2022, t.co_municipio == 1500107,
            t.localizacao == 'Total', t.indicador == 'FUN_CAT_0').values(**alteracoes))
    response = await get(banco, f'{BASE}/municipios/1500107', {'ano': 2022})
    assert response.status_code == 503
    assert response.json()['code'] == 'source_data_inconsistent'


async def test_duplicata_na_fonte_retorna_503(banco):
    with banco.begin() as conn:
        conn.execute(insert(fato_tdi_municipal), [linha(AMOSTRAS[0])])
    response = await get(banco, f'{BASE}/municipios/1500107', {'ano': 2022})
    assert response.status_code == 503
    assert response.json()['code'] == 'source_data_inconsistent'


async def test_retorna_indicadores_escolhidos_em_ordem_de_catalogo(banco):
    response = await get(banco, f'{BASE}/municipios/1500107', [
        ('ano', '2022'), ('indicadores', 'medio_4_serie'), ('indicadores', 'fundamental_total'),
    ])
    assert response.status_code == 200
    assert [t['indicador'] for t in response.json()['data']['taxas']] == ['fundamental_total', 'medio_4_serie']


async def test_preserva_precisao_decimal_sem_arredondar_para_uma_casa(banco):
    with banco.begin() as conn:
        conn.execute(update(fato_tdi_municipal).where(fato_tdi_municipal.c.ano == 2022,
            fato_tdi_municipal.c.indicador == 'FUN_CAT_0').values(taxa=Decimal('19.125'), valor_original='19.125'))
    response = await get(banco, f'{BASE}/municipios/1500107', {'ano': 2022})
    assert response.status_code == 200
    assert response.json()['data']['taxas'][0]['taxa_percentual'] == 19.125
    assert response.json()['data']['metodologia']['precisao_casas_decimais'] == 3


@pytest.mark.parametrize('valor', ['NaN', 'Infinity', '-Infinity', '-0.1', '100.1'])
def test_schema_rejeita_percentual_nao_finito_ou_fora_do_dominio(valor):
    r = linha(AMOSTRAS[0])
    with pytest.raises(ValidationError):
        TaxaTdi(indicador='fundamental_total', taxa_percentual=valor, estado='disponivel',
                valor_original=valor, proveniencia={k: r[k] for k in
                    ('sha256', 'origem', 'arquivo', 'planilha', 'linha')})


@pytest.mark.parametrize('path', ['/municipios/1500107', '/filtros'])
async def test_fonte_vazia_nao_inventa_ano_padrao_ou_catalogo_valido(banco, path):
    with banco.begin() as conn:
        conn.execute(delete(fato_tdi_municipal))
    response = await get(banco, f'{BASE}{path}')
    assert response.status_code == 503
    assert response.json()['code'] == 'warehouse_unavailable'


async def test_soma_de_filtros_sem_combinacao_retorna_sem_registro(banco):
    response = await get(banco, f'{BASE}/municipios/1500107', {
        'ano': 2022, 'dependencia': 'Federal', 'localizacao': 'Urbana',
    })
    assert response.status_code == 200
    assert all(t['estado'] == 'sem_registro' and t['taxa_percentual'] is None
               for t in response.json()['data']['taxas'])


@pytest.mark.parametrize('erro,code,status', [
    (SQLAlchemyError('credencial_nao_pode_vazar'), 'warehouse_unavailable', 503),
    (RuntimeError('credencial_nao_pode_vazar'), 'internal_error', 500),
])
async def test_erros_preservam_envelope_e_nao_expoem_detalhes(erro, code, status):
    class Servico:
        async def build_filtros(self, **kwargs):
            raise erro
    async with AsyncClient(transport=ASGITransport(app=app_com_servico(Servico()), raise_app_exceptions=False),
                           base_url='http://testserver') as client:
        response = await client.get(f'{BASE}/filtros')
    assert response.status_code == status
    assert response.json()['code'] == code
    assert 'credencial' not in response.text


async def test_rotas_integradas_e_contrato_openapi():
    from main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://testserver') as client:
        response = await client.get('/openapi.json')
    schema = response.json()
    assert f'{BASE}/filtros' in schema['paths']
    op = schema['paths'][f'{BASE}/municipios/{{co_municipio}}']['get']
    assert set(op['responses']) >= {'200', '404', '422', '500', '503'}
    assert {p['name'] for p in op['parameters']} >= {'co_municipio', 'ano', 'dependencia', 'localizacao', 'indicadores'}
    assert '/infraestrutura/painel' in schema['paths']
    assert '/conectividade/painel' in schema['paths']
    assert '/acessibilidade/painel' in schema['paths']
