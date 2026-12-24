"""Validação HTTP do endpoint BE22."""
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.dependencies import get_gastos_comparacao_service
from main import app


@pytest.fixture
async def cliente(monkeypatch):
    service = AsyncMock()
    monkeypatch.setitem(
        app.dependency_overrides,
        get_gastos_comparacao_service,
        lambda: service,
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://teste"
    ) as client:
        yield client, service
    app.dependency_overrides.pop(get_gastos_comparacao_service, None)


async def test_rejeita_municipio_repetido(cliente):
    client, service = cliente
    resposta = await client.get(
        "/gastos-educacao/comparacao-municipios",
        params={
            "co_municipio_a": 1504604,
            "co_municipio_b": 1504604,
            "exercicio": 2024,
            "estagio": "liquidada",
        },
    )
    assert resposta.status_code == 422
    service.comparar.assert_not_awaited()


@pytest.mark.parametrize("parametros", [
    {"exercicio": 2021},
    {"exercicio": 2026},
    {"estagio": "realizada"},
])
async def test_rejeita_exercicio_ou_estagio_invalido(cliente, parametros):
    client, service = cliente
    base = {
        "co_municipio_a": 1504604,
        "co_municipio_b": 1502103,
        "exercicio": 2024,
        "estagio": "liquidada",
    }
    resposta = await client.get(
        "/gastos-educacao/comparacao-municipios",
        params=base | parametros,
    )
    assert resposta.status_code == 422
    service.comparar.assert_not_awaited()
