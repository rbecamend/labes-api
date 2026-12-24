from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.exc import SQLAlchemyError

from app.core.dependencies import get_medidas_educacao_service
from app.core.exceptions import WarehouseUnavailableError
from app.schemas.medidas_educacao import FiltrosMedidas, Municipio, RespostaMedidas
from app.services.medidas_educacao_service import MedidasEducacaoService

router = APIRouter(prefix="/gastos-educacao", tags=["gastos-educacao"])


@router.get("/municipios/{co_municipio}/medidas", response_model=RespostaMedidas,
            summary="Medida municipal anual ou série por conta e estágio",
            responses={404: {"description": "Município fora do SIE"},
                       503: {"description": "Fonte indisponível ou inconsistente"}})
async def consultar_medidas(
    co_municipio: Municipio,
    filtros: Annotated[FiltrosMedidas, Query()],
    service: Annotated[MedidasEducacaoService, Depends(get_medidas_educacao_service)],
):
    try:
        return await service.consultar(co_municipio, filtros)
    except SQLAlchemyError as exc:
        raise WarehouseUnavailableError("Não foi possível consultar a despesa municipal.") from exc
