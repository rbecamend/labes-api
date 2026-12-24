import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.exc import SQLAlchemyError

from app.core.dependencies import (
    get_gastos_comparacao_service,
    get_gastos_educacao_service,
    get_gastos_escola_service,
)
from app.core.exceptions import AppError, WarehouseUnavailableError
from app.domain.gastos_educacao import ContaEducacao
from app.domain.gastos_comparacao import EstagioDespesa
from app.schemas.gastos_educacao import (
    ConsultaAnualGastosResponse,
    ErroGastosResponse,
    FiltrosGastosResponse,
    SerieTemporalGastosResponse,
)
from app.schemas.gastos_comparacao import ComparacaoMunicipalGastosResponse
from app.schemas.gastos_escola import (
    ConsultaGastosEscola, ContaEscola, EscolasElegiveisResponse, GastosEscolaResponse, IndicadorEscola,
)
from app.services.gastos_escola_service import GastosEscolaService
from app.services.gastos_comparacao_service import GastosComparacaoService
from app.services.gastos_educacao_service import GastosEducacaoService


logger = logging.getLogger(__name__)
router = APIRouter(prefix='/gastos-educacao', tags=['gastos-educacao'])
ERROS = {
    404: {'model': ErroGastosResponse, 'description': 'Município inexistente ou fora do recorte do SIE.'},
    500: {'model': ErroGastosResponse, 'description': 'Falha interna inesperada.'},
    503: {'model': ErroGastosResponse, 'description': 'Warehouse indisponível ou dados da fonte inconsistentes.'},
}


async def _responder(operacao):
    try:
        return await operacao
    except AppError:
        raise
    except (SQLAlchemyError, OSError) as exc:
        logger.exception('Warehouse indisponível na consulta de gastos com Educação')
        raise WarehouseUnavailableError('Não foi possível consultar os gastos com Educação.') from exc
    except Exception as exc:
        logger.exception('Falha interna na consulta de gastos com Educação')
        raise AppError('Não foi possível processar a consulta de gastos com Educação.') from exc


@router.get('/municipios/{co_municipio}', response_model=ConsultaAnualGastosResponse, responses=ERROS)
async def get_consulta_anual(
    co_municipio: Annotated[int, Path(ge=1_000_000, le=9_999_999)],
    ano: Annotated[int, Query(ge=1000, le=9999)],
    service: Annotated[GastosEducacaoService, Depends(get_gastos_educacao_service)],
) -> ConsultaAnualGastosResponse:
    return await _responder(service.consulta_anual(co_municipio, ano))


@router.get(
    '/municipios/{co_municipio}/escolas',
    response_model=EscolasElegiveisResponse, responses=ERROS,
    summary='Escolas municipais com Ensino Fundamental em pelo menos um ano do período',
)
async def get_escolas_elegiveis(
    co_municipio: Annotated[int, Path(ge=1_000_000, le=9_999_999)],
    ano_inicio: Annotated[int, Query(ge=2022, le=2025)],
    ano_fim: Annotated[int, Query(ge=2022, le=2025)],
    service: Annotated[GastosEscolaService, Depends(get_gastos_escola_service)],
) -> EscolasElegiveisResponse:
    """Mantém escolas com lacunas financeiras e informa os anos com vínculo escolar elegível."""
    if ano_fim <= ano_inicio:
        raise HTTPException(422, detail='Selecione pelo menos dois exercícios em ordem crescente.')
    return await _responder(service.listar_escolas(co_municipio, ano_inicio, ano_fim))


@router.get('/filtros', response_model=FiltrosGastosResponse, responses=ERROS)
async def get_filtros_gastos(
    co_municipio: Annotated[int, Query(ge=1_000_000, le=9_999_999)],
    service: Annotated[GastosEducacaoService, Depends(get_gastos_educacao_service)],
) -> FiltrosGastosResponse:
    return await _responder(service.filtros(co_municipio))


@router.get(
    '/municipios/{co_municipio}/serie-temporal',
    response_model=SerieTemporalGastosResponse,
    responses=ERROS,
    summary='Série temporal municipal de gastos com Educação por classificação',
)
async def get_serie_temporal_gastos(
    co_municipio: Annotated[int, Path(ge=1_000_000, le=9_999_999)],
    ano_inicio: Annotated[int, Query(ge=2022, le=2025, description='Primeiro exercício do intervalo auditado.')],
    ano_fim: Annotated[int, Query(ge=2022, le=2025, description='Último exercício do intervalo; deve ser maior que ano_inicio.')],
    conta: Annotated[ContaEducacao, Query(description='Classificação DCA: 12, 12.361, 12.362 ou 12.364.')],
    service: Annotated[GastosEducacaoService, Depends(get_gastos_educacao_service)],
) -> SerieTemporalGastosResponse:
    """Retorna uma classificação por vez, preservando os estados de cada exercício."""
    if ano_inicio >= ano_fim:
        raise HTTPException(
            status_code=422,
            detail='O intervalo temporal deve conter pelo menos dois exercícios em ordem crescente.',
        )
    return await _responder(service.serie_temporal(
        co_municipio=co_municipio,
        ano_inicio=ano_inicio,
        ano_fim=ano_fim,
        conta=conta,
    ))


@router.get(
    '/escolas/{co_entidade}/comparacao',
    response_model=GastosEscolaResponse,
    responses={
        **ERROS,
        404: {'model': ErroGastosResponse, 'description': 'Escola sem vínculo elegível no período.'},
        503: {'model': ErroGastosResponse, 'description': 'Base indisponível ou inconsistente.'},
    },
    summary='Gastos municipais e regionais e indicadores por escola',
)
async def get_comparacao_escola(
    co_entidade: Annotated[int, Path(ge=10_000_000, le=99_999_999)],
    ano_inicio: Annotated[int, Query(ge=2022, le=2025)],
    ano_fim: Annotated[int, Query(ge=2022, le=2025)],
    conta: Annotated[ContaEscola, Query()],
    indicador: Annotated[IndicadorEscola, Query()],
    service: Annotated[GastosEscolaService, Depends(get_gastos_escola_service)],
) -> GastosEscolaResponse:
    """A despesa é municipal. A comparação com a escola é descritiva, sem rateio ou inferência causal."""
    if ano_fim <= ano_inicio:
        raise HTTPException(422, detail='Selecione pelo menos dois exercícios em ordem crescente.')
    filtros = ConsultaGastosEscola(
        co_entidade=co_entidade, ano_inicio=ano_inicio, ano_fim=ano_fim,
        conta=conta, indicador=indicador,
    )
    return await _responder(service.consultar(filtros))


@router.get(
    "/comparacao-municipios",
    response_model=ComparacaoMunicipalGastosResponse,
    responses=ERROS,
    summary="Compara dois municípios com as médias regional e do conjunto SIE",
)
async def get_comparacao_municipios(
    co_municipio_a: Annotated[int, Query(ge=1_000_000, le=9_999_999)],
    co_municipio_b: Annotated[int, Query(ge=1_000_000, le=9_999_999)],
    exercicio: Annotated[int, Query(ge=2022, le=2025)],
    estagio: Annotated[EstagioDespesa, Query(description="Medida da despesa: empenhada, liquidada ou paga.")],
    service: Annotated[GastosComparacaoService, Depends(get_gastos_comparacao_service)],
) -> ComparacaoMunicipalGastosResponse:
    """Compara dois municípios, suas referências regionais e a média dos 22 municípios do SIE."""
    if co_municipio_a == co_municipio_b:
        raise HTTPException(422, detail="Informe dois municípios diferentes.")
    return await _responder(
        service.comparar(
            co_municipio_a=co_municipio_a,
            co_municipio_b=co_municipio_b,
            exercicio=exercicio,
            estagio=estagio.value,
        )
    )

