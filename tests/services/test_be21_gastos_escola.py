"""Amostras sintéticas da BE21 com o serviço municipal real, sem acessar o banco."""
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.core.exceptions import NotFoundError, SourceDataInconsistentError
from app.domain.gastos_educacao import ContaEducacao
from app.schemas.gastos_escola import ConsultaGastosEscola
from app.services.gastos_educacao_service import GastosEducacaoService
from app.services.gastos_escola_service import ContextoEscola, GastosEscolaService


ESCOLA = 15000001
MUNICIPIO = 1504604


def consulta(**alteracoes):
    base = dict(co_entidade=ESCOLA, ano_inicio=2023, ano_fim=2024,
                conta='12.361', indicador='infraestrutura')
    return ConsultaGastosEscola(**(base | alteracoes))


def montar(escolas, municipios):
    fonte = AsyncMock()
    fonte.contexto.return_value = ContextoEscola(
        MUNICIPIO, 'Escola teste', 'Região teste', 'IBGE (simulado)',
        'Censo Escolar (simulado)', escolas, municipios,
    )
    repo = AsyncMock()
    repo.find_serie_temporal.return_value = [
        dict(no_municipio='Mocajuba', exercicio=ano, conta=conta,
             valor_centavos=valor, estado_fonte='declarado', data_carga=None, url_dca=None)
        for ano in (2024, 2023)
        for conta, valor in [('12', 100000), ('12.361', 40000 if ano == 2024 else 0)]
    ]
    return GastosEscolaService(GastosEducacaoService(repo), fonte), repo, fonte


@pytest.mark.parametrize('indicador', ['infraestrutura', 'acessibilidade', 'conectividade'])
async def test_concilia_series_sem_incluir_alvos_nas_medias(indicador):
    escolas = {ESCOLA: Decimal(45), ESCOLA + 1: Decimal(80), ESCOLA + 2: Decimal(0)}
    municipios = {MUNICIPIO: Decimal(400), 1500001: Decimal('100.01'),
                  1500002: Decimal(0), 1500003: None}
    service, repo, fonte = montar({2023: escolas, 2024: escolas},
                                  {2023: municipios, 2024: municipios})
    filtros = consulta(indicador=indicador)
    resposta = await service.consultar(filtros)
    fonte.contexto.assert_awaited_once_with(filtros)
    repo.find_serie_temporal.assert_awaited_once_with(MUNICIPIO, 2023, 2024)
    primeiro, ultimo = resposta.model_dump(mode='json')['data']['pontos']
    assert primeiro['gasto_municipal']['ano'] == 2023
    assert primeiro['gasto_municipal']['valor'] == '0.00'
    assert ultimo['gasto_municipal']['valor'] == '400.00'
    assert ultimo['gasto_municipal']['participacao_percentual'] == 40
    assert ultimo['referencia_regional'] == {
        'media': '50.01', 'unidade': 'BRL', 'disponibilidade': 'disponivel',
        'pares_validos': 2, 'pares_elegiveis': 3,
    }
    assert ultimo['municipios_com_dados'] == [1500001, 1500002]
    assert ultimo['referencia_escolas']['media'] == '40.00'
    assert ultimo['indicador_escola_percentual'] == '45'


async def test_cobertura_parcial_sem_interpolar_ou_repetir_vinculo():
    service, repo, _ = montar({2023: {ESCOLA: None, ESCOLA + 1: None}},
                              {2023: {1500001: None}})
    repo.find_serie_temporal.return_value = repo.find_serie_temporal.return_value[2:]
    a, b = (await service.consultar(consulta(conta=ContaEducacao.TOTAL))).data.pontos
    assert a.gasto_municipal.valor == Decimal('1000.00')
    assert a.situacao_escola == 'sem_dados'
    assert a.referencia_escolas.disponibilidade == 'sem_pares_validos'
    assert a.referencia_regional.disponibilidade == 'sem_pares_validos'
    assert b.situacao_escola == 'sem_vinculo'
    assert b.referencia_escolas.media is None
    assert b.referencia_regional.pares_elegiveis is None
    assert b.gasto_municipal.disponibilidade == 'lacuna'
    assert b.gasto_municipal.valor is None


async def test_sem_pares_preserva_zero_escolar():
    service, _, _ = montar({2023: {ESCOLA: Decimal(0)}}, {2023: {MUNICIPIO: Decimal(0)}})
    ponto = (await service.consultar(consulta())).data.pontos[0]
    assert ponto.indicador_escola_percentual == 0
    assert ponto.situacao_escola == 'disponivel'
    for ref in (ponto.referencia_regional, ponto.referencia_escolas):
        assert ref.disponibilidade == 'sem_pares'
        assert ref.pares_elegiveis == 0
        assert ref.media is None


async def test_escola_sem_vinculo_nao_consulta_financeiro():
    service, repo, _ = montar({}, {})
    with pytest.raises(NotFoundError):
        await service.consultar(consulta())
    repo.find_serie_temporal.assert_not_awaited()


async def test_falha_da_fonte_nao_vira_lacuna():
    service, repo, _ = montar({2023: {ESCOLA: Decimal(90)}}, {})
    repo.find_serie_temporal.side_effect = OSError('fonte indisponível')
    with pytest.raises(OSError):
        await service.consultar(consulta())


async def test_indicador_inconsistente_nao_gera_media():
    service, _, _ = montar({2023: {ESCOLA: Decimal(50), ESCOLA + 1: Decimal(101)}}, {})
    with pytest.raises(SourceDataInconsistentError):
        await service.consultar(consulta())


@pytest.mark.parametrize('dados', [
    {'co_entidade': 123}, {'ano_fim': 2023}, {'ano_inicio': 2021},
    {'conta': '12.362'}, {'indicador': 'ideb'},
])
def test_filtros_invalidos(dados):
    with pytest.raises(ValidationError):
        consulta(**dados)
