"""BE17: consulta temporal municipal, filtros fixos e variação em p.p."""

from decimal import Decimal
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import insert

from app.core.exceptions import AppError, app_error_handler
from app.core.dependencies import get_distorcao_idade_serie_service
from app.domain.distorcao_idade_serie import CATALOGO_TDI
from app.models.distorcao_idade_serie import fato_tdi_municipal, tdi_carga_municipal
from app.repositories.distorcao_idade_serie_repository import DistorcaoIdadeSerieRepository
from app.routes.distorcao_idade_serie import router
from app.services.distorcao_idade_serie_service import DistorcaoIdadeSerieService
from tests.tdi.conftest import AMOSTRAS, RepositorioSqlite, linha

BASE = '/distorcao-idade-serie/municipios'


def app_com_servico(servico):
    app = FastAPI()
    app.add_exception_handler(AppError, app_error_handler)
    app.include_router(router)

    async def get_service():
        return servico

    app.dependency_overrides[get_distorcao_idade_serie_service] = get_service
    return app


async def consultar(banco, codigo=1500107, params=None):
    servico = DistorcaoIdadeSerieService(RepositorioSqlite(banco))
    async with AsyncClient(
        transport=ASGITransport(app=app_com_servico(servico), raise_app_exceptions=False),
        base_url='http://testserver',
    ) as client:
        return await client.get(f'{BASE}/{codigo}/serie-temporal', params=params)


def parametros(**sobrescritos):
    return {
        'ano_inicio': 2022, 'ano_fim': 2025,
        'dependencia': 'Total', 'localizacao': 'Total',
        'etapa': 'fundamental', 'serie': 'fundamental_total',
        **sobrescritos,
    }


async def test_periodo_completo_ordenado_taxa_oficial_e_variacao_dad09(banco):
    response = await consultar(banco, params=parametros())
    assert response.status_code == 200
    data = response.json()['data']
    assert [p['ano'] for p in data['serie']] == [2022, 2023, 2024, 2025]
    assert [p['taxa']['taxa_percentual'] for p in data['serie']] == [19.5, 19.5, 18.9, 17.0]
    assert all(p['taxa']['estado'] == 'disponivel' for p in data['serie'])
    assert data['variacao'] == {
        'ano_inicio': 2022, 'ano_fim': 2025,
        'pontos_percentuais': -2.5, 'estado': 'disponivel',
    }
    assert data['metodologia']['homologada'] is False
    assert data['fonte']['nome']
    assert data['serie'][0]['taxa']['proveniencia']['sha256'] == AMOSTRAS[0]['sha256']


async def test_periodo_reduzido_2023_2024_e_aceito(banco):
    response = await consultar(banco, params=parametros(ano_inicio=2023, ano_fim=2024))
    assert response.status_code == 200
    data = response.json()['data']
    assert [p['ano'] for p in data['serie']] == [2023, 2024]
    assert data['variacao']['pontos_percentuais'] == -0.6


async def test_filtros_de_rede_localizacao_etapa_e_serie_sao_respeitados(banco):
    response = await consultar(banco, params=parametros(
        ano_inicio=2022, ano_fim=2023, dependencia='Total', localizacao='Rural',
        etapa='medio', serie='medio_4_serie',
    ))
    assert response.status_code == 200
    data = response.json()['data']
    assert data['filtros']['dependencia'] == 'Total'
    assert data['filtros']['localizacao'] == 'Rural'
    assert data['filtros']['etapa'] == 'medio'
    assert data['filtros']['serie'] == 'medio_4_serie'
    assert [p['taxa']['estado'] for p in data['serie']] == ['nao_informado', 'nao_informado']
    assert data['variacao']['estado'] == 'indisponivel'
    assert data['variacao']['pontos_percentuais'] is None


async def test_zero_e_taxa_valida_e_nao_e_transformada_em_ausencia(banco):
    response = await consultar(banco, codigo=1500602, params=parametros(
        ano_inicio=2022, ano_fim=2023, localizacao='Rural', etapa='medio',
        serie='medio_2_serie',
    ))
    assert response.status_code == 200
    pontos = response.json()['data']['serie']
    assert pontos[0]['taxa']['taxa_percentual'] == 0
    assert pontos[0]['taxa']['estado'] == 'disponivel'
    assert pontos[1]['taxa']['estado'] == 'sem_registro'
    assert response.json()['data']['variacao']['estado'] == 'indisponivel'


async def test_combinacao_sem_registro_nao_e_zero_nem_interpolada(banco):
    response = await consultar(banco, params=parametros(
        ano_inicio=2022, ano_fim=2023, dependencia='Federal',
        localizacao='Urbana',
    ))
    assert response.status_code == 200
    pontos = response.json()['data']['serie']
    assert [p['taxa']['estado'] for p in pontos] == ['sem_registro', 'sem_registro']
    assert all(p['taxa']['taxa_percentual'] is None for p in pontos)
    assert all(p['taxa']['proveniencia'] is None for p in pontos)
    assert response.json()['data']['variacao']['pontos_percentuais'] is None


async def test_variacao_indisponivel_quando_extremo_tem_marcador(banco):
    response = await consultar(banco, params=parametros(
        ano_inicio=2022, ano_fim=2023, localizacao='Rural',
        etapa='medio', serie='medio_4_serie',
    ))
    data = response.json()['data']
    assert data['serie'][0]['taxa']['estado'] == 'nao_informado'
    assert data['serie'][1]['taxa']['estado'] == 'nao_informado'
    assert data['variacao']['pontos_percentuais'] is None


@pytest.mark.parametrize('params', [
    {'ano_inicio': 2021, 'ano_fim': 2024},
    {'ano_inicio': 2022, 'ano_fim': 2026},
    {'ano_inicio': 2024, 'ano_fim': 2023},
    {'ano_inicio': 2023, 'ano_fim': 2023},
    {'dependencia': 'Publica'},
    {'localizacao': 'Todos'},
    {'etapa': 'infantil'},
    {'serie': 'indicador_inexistente'},
    {'etapa': 'fundamental', 'serie': 'medio_1_serie'},
])
async def test_rejeita_periodo_ou_filtros_invalidos(banco, params):
    response = await consultar(banco, params=parametros(**params))
    assert response.status_code == 422


async def test_municipio_inexistente_retorna_404(banco):
    response = await consultar(banco, codigo=9999999, params=parametros())
    assert response.status_code == 404
    assert response.json()['code'] == 'not_found'


async def test_openapi_documenta_rota_e_parametros():
    from main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://testserver') as client:
        schema = (await client.get('/openapi.json')).json()
    path = f'{BASE}/{{co_municipio}}/serie-temporal'
    assert path in schema['paths']
    operation = schema['paths'][path]['get']
    assert {p['name'] for p in operation['parameters']} >= {
        'co_municipio', 'ano_inicio', 'ano_fim', 'dependencia',
        'localizacao', 'etapa', 'serie',
    }
    assert {'200', '404', '422', '500', '503'} <= set(operation['responses'])


async def test_filtro_de_rede_nao_se_mistura_com_agregado_total(banco):
    # Registros sintéticos isolam o efeito da rede sem alterar as amostras oficiais.
    amostra_2022 = next(a for a in AMOSTRAS if a['ano'] == 2022 and a['tipo'] == 'positiva')
    amostra_2023 = next(a for a in AMOSTRAS if a['ano'] == 2023 and a['tipo'] == 'positiva')
    linhas = []
    for amostra, taxa in ((amostra_2022, '12.5'), (amostra_2023, '11.0')):
        row = linha(amostra)
        row.update(dependencia='Municipal', indicador='FUN_01_CAT_0',
                   taxa=Decimal(taxa), valor_original=taxa)
        linhas.append(row)
    with banco.begin() as conn:
        conn.execute(insert(fato_tdi_municipal), linhas)

    response = await consultar(banco, params=parametros(
        ano_inicio=2022, ano_fim=2023, dependencia='Municipal',
        etapa='fundamental', serie='fundamental_1_ano',
    ))
    assert response.status_code == 200
    data = response.json()['data']
    assert [p['taxa']['taxa_percentual'] for p in data['serie']] == [12.5, 11.0]
    assert data['variacao']['pontos_percentuais'] == -1.5


async def test_metadado_data_carga_considera_somente_municipio_e_periodo(banco):
    with banco.begin() as conn:
        conn.execute(insert(tdi_carga_municipal), [
            {'co_municipio': 1500107, 'ano': 2022,
             'carregado_em': datetime(2026, 11, 30, 12, tzinfo=timezone.utc)},
            {'co_municipio': 1500107, 'ano': 2024,
             'carregado_em': datetime(2026, 12, 1, 12, tzinfo=timezone.utc)},
            {'co_municipio': 1500602, 'ano': 2024,
             'carregado_em': datetime(2026, 12, 2, 12, tzinfo=timezone.utc)},
        ])
    response = await consultar(banco, params=parametros(ano_inicio=2022, ano_fim=2024))
    assert response.status_code == 200
    assert response.json()['data']['fonte']['data_carga'] == '2026-12-01'
