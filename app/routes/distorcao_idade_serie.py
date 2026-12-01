import logging

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.exc import SQLAlchemyError

from app.core.dependencies import get_distorcao_idade_serie_service
from app.core.exceptions import AppError, WarehouseUnavailableError
from app.domain.distorcao_idade_serie import DependenciaTdi, EtapaTdi, IndicadorTdi, LocalizacaoTdi
from app.schemas.distorcao_idade_serie import (
    ErroTdiResponse, ErroValidacaoTdiResponse, FiltrosTdiResponse,
    VisaoGeralTdiResponse, SerieTemporalTdiResponse,
)
from app.services.distorcao_idade_serie_service import DistorcaoIdadeSerieService

logger = logging.getLogger(__name__)
router = APIRouter(prefix='/distorcao-idade-serie', tags=['distorcao-idade-serie'])
ERROS = {
    404: {'model': ErroTdiResponse, 'description': 'Município inexistente ou fora do recorte do SIE.'},
    422: {'model': ErroTdiResponse | ErroValidacaoTdiResponse,
          'description': 'Parâmetros inválidos: detail para validação FastAPI ou code/message para validação de disponibilidade.'},
    500: {'model': ErroTdiResponse, 'description': 'Falha interna inesperada.'},
    503: {'model': ErroTdiResponse, 'description': 'Warehouse indisponível ou dados da fonte inconsistentes.'},
}


async def _responder(operacao):
    try:
        return await operacao
    except AppError:
        raise
    except SQLAlchemyError as exc:
        logger.exception('Warehouse indisponível na consulta TDI')
        raise WarehouseUnavailableError('Não foi possível consultar os dados de Distorção Idade-Série.') from exc
    except Exception as exc:
        logger.exception('Falha interna na consulta TDI')
        raise AppError('Não foi possível processar a consulta de Distorção Idade-Série.') from exc


@router.get('/filtros', response_model=FiltrosTdiResponse, responses=ERROS,
            summary='Disponibilidade dos filtros da Distorção Idade-Série')
async def get_filtros_tdi(
    co_municipio: int | None = Query(None, ge=1_000_000, le=9_999_999),
    ano: int | None = Query(None, ge=2022, le=2025),
    service: DistorcaoIdadeSerieService = Depends(get_distorcao_idade_serie_service),
) -> FiltrosTdiResponse:
    """Lista opções existentes na Gold, incluindo células sem taxa publicada.

    O catálogo pode ser restringido por município e exercício. Ele inclui os
    17 indicadores disponíveis de etapa, subetapa e série, sem inventar combinações.
    """
    return await _responder(service.build_filtros(co_municipio=co_municipio, ano=ano))


@router.get(
    '/municipios/{co_municipio}/serie-temporal',
    response_model=SerieTemporalTdiResponse,
    responses=ERROS,
    summary='Série temporal da Distorção Idade-Série por município',
)
async def get_serie_temporal_tdi(
    co_municipio: int = Path(..., ge=1_000_000, le=9_999_999, description='Código IBGE de sete dígitos.'),
    ano_inicio: int = Query(..., ge=2022, le=2025, description='Primeiro exercício, de 2022 a 2025.'),
    ano_fim: int = Query(..., ge=2022, le=2025, description='Último exercício; o intervalo deve conter pelo menos dois anos inclusivos.'),
    dependencia: DependenciaTdi = Query(DependenciaTdi.TOTAL),
    localizacao: LocalizacaoTdi = Query(LocalizacaoTdi.TOTAL),
    etapa: EtapaTdi = Query(..., description='Etapa de ensino: fundamental ou medio.'),
    serie: IndicadorTdi = Query(..., description='Chave do indicador no catálogo TDI, compatível com a etapa selecionada.'),
    service: DistorcaoIdadeSerieService = Depends(get_distorcao_idade_serie_service),
) -> SerieTemporalTdiResponse:
    """Retorna a série oficial anual sem substituir ausências por zero.

    Mantém rede, localização, etapa e série fixos ao longo do período.
    A variação em p.p. é taxa final menos taxa inicial e só existe quando
    as duas taxas extremas estão publicadas como valores numéricos.
    """
    return await _responder(service.build_serie_temporal(
        co_municipio=co_municipio, ano_inicio=ano_inicio, ano_fim=ano_fim,
        dependencia=dependencia.value, localizacao=localizacao.value,
        etapa=etapa.value, serie=serie.value,
    ))


@router.get('/municipios/{co_municipio}', response_model=VisaoGeralTdiResponse, responses=ERROS,
            summary='Visão geral municipal da Distorção Idade-Série')
async def get_visao_geral_tdi(
    co_municipio: int = Path(..., ge=1_000_000, le=9_999_999, description='Código IBGE de sete dígitos.'),
    ano: int | None = Query(None, ge=2022, le=2025, description='Exercício; omitido usa o último disponível na base TDI.'),
    dependencia: DependenciaTdi = Query(DependenciaTdi.TOTAL),
    localizacao: LocalizacaoTdi = Query(LocalizacaoTdi.TOTAL),
    indicadores: list[IndicadorTdi] | None = Query(None, min_length=1, max_length=17,
        description='Seleção repetível de etapas/subetapas/séries. Omitida retorna os 17 indicadores. Repetições são rejeitadas.'),
    service: DistorcaoIdadeSerieService = Depends(get_distorcao_idade_serie_service),
) -> VisaoGeralTdiResponse:
    """Retorna a taxa oficial e sua proveniência para o recorte solicitado.

    Total e Pública são consultados diretamente, sem médias entre redes. Zero
    é válido. `--` vira `nao_informado` com NULL; ausência da combinação vira
    `sem_registro` com NULL, ambos com HTTP 200. A ordem segue o catálogo INEP.
    A fonte informa a última data UTC de carga persistida para o município/ano.
    """
    return await _responder(service.build_visao_geral(
        co_municipio=co_municipio, ano=ano, dependencia=dependencia.value,
        localizacao=localizacao.value,
        indicadores=[i.value for i in indicadores] if indicadores is not None else None,
    ))
