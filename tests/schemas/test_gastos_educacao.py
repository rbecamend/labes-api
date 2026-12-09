import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi import Request
from pydantic import ValidationError

from app.core.exceptions import SourceDataInconsistentError, WarehouseUnavailableError, app_error_handler
from app.domain.gastos_educacao import ContaEducacao
from app.schemas.gastos_educacao import (
    ConsultaAnualGastosData,
    ConsultaAnualGastosResponse,
    FiltrosConsultaAnual,
    FonteGastosEducacao,
    MunicipioGastosEducacao,
)


def resposta_sintetica(valores, *, data_carga=date(2026, 12, 7)):
    dados = ConsultaAnualGastosData.de_valores(
        municipio=MunicipioGastosEducacao(co_municipio=1500107, no_municipio='Abaetetuba'),
        filtros=FiltrosConsultaAnual(ano=2024),
        fonte=FonteGastosEducacao(data_carga=data_carga),
        estagio='liquidada',
        recorte_contabil='recorte_sintetico',
        valores=valores,
    )
    return ConsultaAnualGastosResponse(data=dados).model_dump(mode='json')


def test_exemplo_documentado_calcula_percentual_sobre_total_oficial():
    contrato = (
        Path(__file__).resolve().parents[2]
        / 'docs' / 'gastos-educacao' / 'BE99_CONTRATO_CONSULTA_ANUAL.md'
    )
    markdown = contrato.read_text(encoding='utf-8')
    exemplo = markdown.split('```json\n', 1)[1].split('```', 1)[0]

    resposta = resposta_sintetica({
        ContaEducacao.TOTAL: Decimal('1000'),
        ContaEducacao.ENSINO_FUNDAMENTAL: Decimal('400'),
        ContaEducacao.ENSINO_MEDIO: Decimal('0'),
    })

    assert resposta == json.loads(exemplo)


@pytest.mark.parametrize('total,valor_total,estado_total', [
    (None, None, 'sem_informacao'),
    (Decimal('0'), '0.00', 'disponivel'),
    (Decimal('-100'), '-100.00', 'disponivel'),
])
def test_denominador_invalido_preserva_valor_e_estado_da_subfuncao(total, valor_total, estado_total):
    dados = resposta_sintetica({
        ContaEducacao.TOTAL: total,
        ContaEducacao.ENSINO_FUNDAMENTAL: Decimal('47.25'),
        ContaEducacao.ENSINO_MEDIO: Decimal('0'),
    })['data']

    assert dados['total_educacao'] == {'conta': '12', 'valor': valor_total, 'estado': estado_total}
    fundamental, medio, superior = dados['subfuncoes']
    assert fundamental == {
        'conta': '12.361', 'valor': '47.25', 'estado': 'disponivel', 'participacao_percentual': None,
    }
    assert medio == {
        'conta': '12.362', 'valor': '0.00', 'estado': 'disponivel', 'participacao_percentual': None,
    }
    assert superior == {
        'conta': '12.364', 'valor': None, 'estado': 'sem_informacao', 'participacao_percentual': None,
    }


def test_recorte_vazio_preserva_contas_e_data_de_carga_desconhecida():
    dados = resposta_sintetica({}, data_carga=None)['data']

    assert dados['fonte']['data_carga'] is None
    assert dados['total_educacao'] == {'conta': '12', 'valor': None, 'estado': 'sem_informacao'}
    assert dados['subfuncoes'] == [
        {'conta': conta, 'valor': None, 'estado': 'sem_informacao', 'participacao_percentual': None}
        for conta in ('12.361', '12.362', '12.364')
    ]


def test_mantem_centavos_de_valores_altos_no_json():
    dados = resposta_sintetica({
        ContaEducacao.TOTAL: Decimal('9007199254740994.03'),
        ContaEducacao.ENSINO_SUPERIOR: Decimal('9007199254740993.01'),
    })['data']

    assert dados['total_educacao']['valor'] == '9007199254740994.03'
    assert dados['subfuncoes'][2]['valor'] == '9007199254740993.01'


def test_arredonda_apenas_o_percentual():
    dados = resposta_sintetica({
        ContaEducacao.TOTAL: Decimal('200'),
        ContaEducacao.ENSINO_SUPERIOR: Decimal('2.01'),
    })['data']

    assert dados['subfuncoes'][2]['valor'] == '2.01'
    assert dados['subfuncoes'][2]['participacao_percentual'] == 1.01


def test_valor_com_fracao_de_centavo_e_invalido():
    with pytest.raises(ValidationError, match='decimal'):
        resposta_sintetica({ContaEducacao.TOTAL: Decimal('1000.001')})


@pytest.mark.parametrize('erro,code', [
    (WarehouseUnavailableError('Falha sintética na consulta.'), 'warehouse_unavailable'),
    (SourceDataInconsistentError('Recorte sintético inconsistente.'), 'source_data_inconsistent'),
])
async def test_handler_da_api_emite_erro_503_distinto_de_recorte_vazio(erro, code):
    resposta = await app_error_handler(Request({'type': 'http'}), erro)

    assert resposta.status_code == 503
    assert json.loads(resposta.body) == {'code': code, 'message': erro.message}
