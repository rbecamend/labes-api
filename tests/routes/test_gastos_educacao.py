from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError

from app.core.dependencies import get_gastos_educacao_service
from app.repositories.gastos_educacao_repository import GastosEducacaoRepository
from app.services.gastos_educacao_service import GastosEducacaoService
from main import app


@pytest.fixture
async def api_gastos(monkeypatch):
    repository = AsyncMock(spec=GastosEducacaoRepository)
    monkeypatch.setitem(app.dependency_overrides, get_gastos_educacao_service,
                        lambda: GastosEducacaoService(repository))
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://testserver') as client:
        yield client, repository


async def test_consulta_converte_centavos_e_preserva_zero_e_data_carga(api_gastos):
    client, repository = api_gastos
    carga = datetime(2026, 12, 15, 1, tzinfo=timezone.utc)
    repository.find_consulta_anual.return_value = [
        dict(no_municipio='Belém', conta='12', valor_centavos=100000, data_carga=carga),
        dict(no_municipio='Belém', conta='12.362', valor_centavos=0, data_carga=carga),
    ]
    response = await client.get('/gastos-educacao/municipios/1501402', params={'ano': 2024})

    assert response.status_code == 200
    repository.find_consulta_anual.assert_awaited_once_with(1501402, 2024)
    data = response.json()['data']
    assert data['total_educacao']['valor'] == '1000.00'
    assert data['fonte']['data_carga'] == '2026-12-15'
    assert data['subfuncoes'][1]['valor'] == '0.00'
    assert data['subfuncoes'][1]['participacao_percentual'] == 0
    assert data['subfuncoes'][2]['estado'] == 'sem_informacao'


async def test_consulta_diferencia_recorte_vazio_municipio_desconhecido_e_falha(api_gastos):
    client, repository = api_gastos
    path = '/gastos-educacao/municipios/1501402?ano=2024'
    repository.find_consulta_anual.return_value = [
        dict(no_municipio='Belém', conta=None, valor_centavos=None, data_carga=None),
    ]
    response = await client.get(path)
    assert response.status_code == 200
    data = response.json()['data']
    assert data['total_educacao']['estado'] == 'sem_informacao'
    assert all(sub['estado'] == 'sem_informacao' for sub in data['subfuncoes'])
    assert data['fonte']['data_carga'] is None

    repository.find_consulta_anual.return_value = []
    response = await client.get(path)
    assert response.status_code == 404
    assert response.json()['code'] == 'not_found'

    repository.find_consulta_anual.side_effect = OperationalError(None, None, OSError())
    response = await client.get(path)
    assert response.status_code == 503
    assert response.json()['code'] == 'warehouse_unavailable'


async def test_consulta_exige_exercicio(api_gastos):
    client, repository = api_gastos
    response = await client.get('/gastos-educacao/municipios/1501402')
    assert response.status_code == 422
    repository.find_consulta_anual.assert_not_awaited()


@pytest.mark.parametrize('linhas,anos', [
    ([{'exercicio': 2022}, {'exercicio': 2024}], [2022, 2024]),
    ([{'exercicio': None}], []),
])
async def test_filtros_de_exercicios(api_gastos, linhas, anos):
    client, repository = api_gastos
    repository.find_exercicios.return_value = linhas
    response = await client.get('/gastos-educacao/filtros', params={'co_municipio': 1501402})

    assert response.status_code == 200
    assert response.json() == {'descricao': 'filtros_gastos_educacao', 'data': {'anos': anos}}
    repository.find_exercicios.assert_awaited_once_with(1501402)


MOCAJUBA_VALUES_CENTS = {
    2023: {'12': 8036700192, '12.361': 7049054916, '12.362': 129368875, '12.364': 3375810},
    2024: {'12': 8132092306, '12.361': 6879991683, '12.362': 131173256, '12.364': 8271535},
}


def linhas_mocajuba_2023_2024():
    carga = datetime(2026, 12, 12, tzinfo=timezone.utc)
    return [
        {
            'no_municipio': 'Mocajuba',
            'exercicio': ano,
            'conta': conta,
            'valor_centavos': valor,
            'estado_fonte': 'declarado',
            'data_carga': carga,
            'url_dca': f'https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio={ano}&id_ente=1504604',
        }
        for ano, contas in MOCAJUBA_VALUES_CENTS.items()
        for conta, valor in contas.items()
    ]


@pytest.mark.parametrize('conta,indice,valor_2023,valor_anual,percentual_2023,percentual_anual', [
    ('12', None, '80367001.92', '81320923.06', None, None),
    ('12.361', 0, '70490549.16', '68799916.83', 87.71, 84.60),
    ('12.362', 1, '1293688.75', '1311732.56', 1.61, 1.61),
    ('12.364', 2, '33758.10', '82715.35', 0.04, 0.10),
])
async def test_serie_temporal_concilia_dois_exercicios_com_dad13_e_2024_com_consulta_anual(
    api_gastos, conta, indice, valor_2023, valor_anual, percentual_2023, percentual_anual
):
    client, repository = api_gastos
    linhas = linhas_mocajuba_2023_2024()
    repository.find_consulta_anual.return_value = [
        {
            'no_municipio': 'Mocajuba',
            'conta': conta_linha,
            'valor_centavos': valor,
            'data_carga': datetime(2026, 12, 12, tzinfo=timezone.utc),
        }
        for conta_linha, valor in MOCAJUBA_VALUES_CENTS[2024].items()
    ]
    repository.find_serie_temporal.return_value = linhas

    anual = await client.get('/gastos-educacao/municipios/1504604', params={'ano': 2024})
    serie = await client.get(
        '/gastos-educacao/municipios/1504604/serie-temporal',
        params={'ano_inicio': 2023, 'ano_fim': 2024, 'conta': conta},
    )

    assert anual.status_code == 200
    assert serie.status_code == 200
    dados_anual = anual.json()['data']
    dados_serie = serie.json()['data']
    assert dados_serie['municipio']['co_municipio'] == 1504604
    assert dados_serie['filtros'] == {'ano_inicio': 2023, 'ano_fim': 2024, 'conta': conta}
    assert [p['ano'] for p in dados_serie['pontos']] == [2023, 2024]
    assert dados_serie['pontos'][0]['valor'] == valor_2023
    assert dados_serie['pontos'][0]['disponibilidade'] == 'declarado'
    assert dados_serie['pontos'][0]['participacao_percentual'] == percentual_2023
    assert dados_serie['pontos'][1]['valor'] == valor_anual
    assert dados_serie['pontos'][1]['disponibilidade'] == 'declarado'
    if conta == '12':
        assert dados_anual['total_educacao']['valor'] == valor_anual
        assert dados_serie['pontos'][1]['participacao_percentual'] is None
    else:
        subfuncao_anual = dados_anual['subfuncoes'][indice]
        assert subfuncao_anual['valor'] == valor_anual
        assert dados_serie['pontos'][1]['participacao_percentual'] == subfuncao_anual['participacao_percentual']
        assert dados_serie['pontos'][1]['participacao_percentual'] == percentual_anual


async def test_serie_preserva_lacuna_intermediaria_zero_e_unico_exercicio_valido(api_gastos):
    client, repository = api_gastos
    carga = datetime(2026, 12, 12, tzinfo=timezone.utc)
    repository.find_serie_temporal.return_value = [
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2022, 'conta': '12.362',
            'valor_centavos': 0, 'estado_fonte': 'declarado', 'data_carga': carga, 'url_dca': 'https://fonte/2022',
        },
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2022, 'conta': '12',
            'valor_centavos': 100000, 'estado_fonte': 'declarado', 'data_carga': carga, 'url_dca': 'https://fonte/2022',
        },
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2023, 'conta': '12.362',
            'valor_centavos': None, 'estado_fonte': 'sem_linha', 'data_carga': carga, 'url_dca': 'https://fonte/2023',
        },
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2023, 'conta': '12',
            'valor_centavos': 100000, 'estado_fonte': 'declarado', 'data_carga': carga, 'url_dca': 'https://fonte/2023',
        },
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2024, 'conta': '12',
            'valor_centavos': 100000, 'estado_fonte': 'declarado', 'data_carga': carga, 'url_dca': 'https://fonte/2024',
        },
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2024, 'conta': '12.362',
            'valor_centavos': None, 'estado_fonte': 'anexo_sem_linhas', 'data_carga': carga, 'url_dca': 'https://fonte/2024',
        },
    ]

    response = await client.get(
        '/gastos-educacao/municipios/1504604/serie-temporal',
        params={'ano_inicio': 2022, 'ano_fim': 2024, 'conta': '12.362'},
    )

    assert response.status_code == 200
    pontos = response.json()['data']['pontos']
    assert [p['ano'] for p in pontos] == [2022, 2023, 2024]
    assert pontos[0]['valor'] == '0.00'
    assert pontos[0]['disponibilidade'] == 'declarado'
    assert pontos[0]['participacao_percentual'] == 0.0
    assert pontos[1]['valor'] is None
    assert pontos[1]['disponibilidade'] == 'sem_linha'
    assert pontos[2]['valor'] is None
    assert pontos[2]['disponibilidade'] == 'anexo_sem_linhas'


async def test_serie_com_ano_sem_linha_fisica_marca_lacuna_e_retorna_unico_valor_valido(api_gastos):
    client, repository = api_gastos
    carga = datetime(2026, 12, 12, tzinfo=timezone.utc)
    repository.find_serie_temporal.return_value = [
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2022, 'conta': '12.361',
            'valor_centavos': 12345, 'estado_fonte': 'declarado', 'data_carga': carga, 'url_dca': None,
        },
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2024, 'conta': '12.361',
            'valor_centavos': None, 'estado_fonte': 'sem_linha', 'data_carga': carga, 'url_dca': None,
        },
    ]
    response = await client.get(
        '/gastos-educacao/municipios/1504604/serie-temporal',
        params={'ano_inicio': 2022, 'ano_fim': 2024, 'conta': '12.361'},
    )

    assert response.status_code == 200
    pontos = response.json()['data']['pontos']
    assert [p['disponibilidade'] for p in pontos] == ['declarado', 'lacuna', 'sem_linha']
    assert pontos[0]['valor'] == '123.45'
    assert pontos[1]['valor'] is None
    assert pontos[2]['valor'] is None


@pytest.mark.parametrize('params', [
    {'ano_inicio': 2024, 'ano_fim': 2024, 'conta': '12'},
    {'ano_inicio': 2025, 'ano_fim': 2023, 'conta': '12'},
    {'ano_inicio': 2021, 'ano_fim': 2024, 'conta': '12'},
    {'ano_inicio': 2022, 'ano_fim': 2024, 'conta': '12.363'},
])
async def test_serie_rejeita_intervalos_ou_classificacoes_invalidas(api_gastos, params):
    client, repository = api_gastos
    response = await client.get('/gastos-educacao/municipios/1504604/serie-temporal', params=params)
    assert response.status_code == 422
    repository.find_serie_temporal.assert_not_awaited()


async def test_serie_preserva_estado_sem_valor_e_rejeita_estado_desconhecido(api_gastos):
    client, repository = api_gastos
    carga = datetime(2026, 12, 12, tzinfo=timezone.utc)
    repository.find_serie_temporal.return_value = [
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2023, 'conta': '12.364',
            'valor_centavos': None, 'estado_fonte': 'sem_valor', 'data_carga': carga, 'url_dca': None,
        },
        {
            'no_municipio': 'Mocajuba', 'exercicio': 2023, 'conta': '12',
            'valor_centavos': 100000, 'estado_fonte': 'declarado', 'data_carga': carga, 'url_dca': None,
        },
    ]
    response = await client.get(
        '/gastos-educacao/municipios/1504604/serie-temporal',
        params={'ano_inicio': 2022, 'ano_fim': 2023, 'conta': '12.364'},
    )
    assert response.status_code == 200
    pontos = response.json()['data']['pontos']
    assert pontos[1]['disponibilidade'] == 'sem_valor'
    assert pontos[1]['valor'] is None

    repository.find_serie_temporal.return_value[0]['estado_fonte'] = 'estado_inesperado'
    response = await client.get(
        '/gastos-educacao/municipios/1504604/serie-temporal',
        params={'ano_inicio': 2022, 'ano_fim': 2023, 'conta': '12.364'},
    )
    assert response.status_code == 503
    assert response.json()['code'] == 'source_data_inconsistent'


async def test_serie_retorna_404_quando_municipio_nao_tem_registros_auditados(api_gastos):
    client, repository = api_gastos
    repository.find_serie_temporal.return_value = []
    response = await client.get(
        '/gastos-educacao/municipios/1509999/serie-temporal',
        params={'ano_inicio': 2022, 'ano_fim': 2024, 'conta': '12'},
    )
    assert response.status_code == 404
    assert response.json()['code'] == 'not_found'
