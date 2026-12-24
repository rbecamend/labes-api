import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.dependencies import get_conectividade_temporal_service
from app.core.exceptions import AppError, app_error_handler
from app.routes.conectividade import router


class ServicoComFalha:
    async def build_visao_temporal_municipio(self, **kwargs):
        raise SQLAlchemyError("warehouse offline")

    async def build_comparacao_municipio(self, **kwargs):
        raise SQLAlchemyError("warehouse offline")


def _aplicacao():
    app = FastAPI()
    app.add_exception_handler(AppError, app_error_handler)
    app.include_router(router)
    app.dependency_overrides[get_conectividade_temporal_service] = (
        lambda: ServicoComFalha()
    )
    return app


async def _get(caminho: str):
    async with AsyncClient(
        transport=ASGITransport(
            app=_aplicacao(),
            raise_app_exceptions=False,
        ),
        base_url="http://testserver",
    ) as cliente:
        return await cliente.get(caminho)


@pytest.mark.parametrize(
    "caminho",
    [
        "/conectividade/analise-temporal/municipios/1501402?ano_inicio=2023&ano_fim=2024",
        "/conectividade/analise-temporal/escolas/15014021/comparacao-municipio?ano_inicio=2022&ano_fim=2024",
    ],
)
async def test_rotas_mapeiam_falha_de_consulta_para_503(caminho):
    resposta = await _get(caminho)

    assert resposta.status_code == 503
    assert resposta.json()["code"] == "warehouse_unavailable"


@pytest.mark.parametrize(
    "caminho",
    [
        "/conectividade/analise-temporal/municipios/123",
        "/conectividade/analise-temporal/escolas/123/comparacao-municipio",
    ],
)
async def test_rotas_validam_formato_dos_codigos_antes_da_consulta(caminho):
    resposta = await _get(caminho)

    assert resposta.status_code == 422
