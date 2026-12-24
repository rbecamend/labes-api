import asyncio
from typing import AsyncGenerator

from fastapi import Depends
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.auth import get_current_user
from app.core.config import settings
from app.repositories.acessibilidade_repository import AcessibilidadeRepository
from app.repositories.acessibilidade_comparacao_repository import AcessibilidadeComparacaoRepository
from app.repositories.conectividade_repository import ConectividadeRepository
from app.repositories.conectividade_temporal_repository import ConectividadeTemporalRepository
from app.repositories.infraestrutura_repository import InfraestruturaRepository
from app.repositories.distorcao_idade_serie_repository import DistorcaoIdadeSerieRepository
from app.repositories.gastos_educacao_repository import GastosEducacaoRepository
from app.repositories.gastos_comparacao_repository import GastosComparacaoRepository
from app.repositories.gastos_escola_repository import GastosEscolaRepository
from app.services.gastos_escola_service import GastosEscolaService
from app.services.acessibilidade_service import AcessibilidadeService
from app.services.acessibilidade_comparacao_service import AcessibilidadeComparacaoService
from app.services.conectividade_service import ConectividadeService
from app.services.conectividade_temporal_service import ConectividadeTemporalService
from app.services.filtros_service import FiltrosService
from app.services.infraestrutura_service import InfraestruturaService
from app.services.distorcao_idade_serie_service import DistorcaoIdadeSerieService
from app.services.gastos_educacao_service import GastosEducacaoService
from app.services.gastos_comparacao_service import GastosComparacaoService


async_engine = create_async_engine(
    settings.warehouse_dsn,
    pool_pre_ping=True,
    pool_size=settings.warehouse_pool_size,
    max_overflow=settings.warehouse_max_overflow,
    future=True,
)

SessionLocal = async_sessionmaker(
    bind=async_engine,
    expire_on_commit=False,
    class_=AsyncSession,
)

# Semáforo global (singleton de módulo, vive no event loop do uvicorn) que
# limita o total de queries de warehouse em voo entre TODOS os requests/painéis.
# Segura o burst do asyncio.gather antes de pedir conexão, então excesso vira
# latência em vez de TimeoutError de pool. Ver docs/CONCORRENCIA-WAREHOUSE.md.
warehouse_query_semaphore = asyncio.Semaphore(
    settings.warehouse_max_concurrent_queries
)


async def get_warehouse_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session


def get_acessibilidade_repository() -> AcessibilidadeRepository:
    return AcessibilidadeRepository(
        SessionLocal, semaphore=warehouse_query_semaphore
    )


def get_acessibilidade_service(
    repository: AcessibilidadeRepository = Depends(get_acessibilidade_repository),
) -> AcessibilidadeService:
    return AcessibilidadeService(repository)


def get_acessibilidade_comparacao_repository() -> AcessibilidadeComparacaoRepository:
    return AcessibilidadeComparacaoRepository(
        SessionLocal, semaphore=warehouse_query_semaphore
    )


def get_acessibilidade_comparacao_service(
    repository: AcessibilidadeComparacaoRepository = Depends(
        get_acessibilidade_comparacao_repository
    ),
) -> AcessibilidadeComparacaoService:
    return AcessibilidadeComparacaoService(repository)


def get_conectividade_repository() -> ConectividadeRepository:
    return ConectividadeRepository(
        SessionLocal, semaphore=warehouse_query_semaphore
    )


def get_conectividade_service(
    repository: ConectividadeRepository = Depends(get_conectividade_repository),
) -> ConectividadeService:
    return ConectividadeService(repository)


def get_conectividade_temporal_repository() -> ConectividadeTemporalRepository:
    return ConectividadeTemporalRepository(
        SessionLocal, semaphore=warehouse_query_semaphore
    )


def get_conectividade_temporal_service(
    repository: ConectividadeTemporalRepository = Depends(
        get_conectividade_temporal_repository
    ),
) -> ConectividadeTemporalService:
    return ConectividadeTemporalService(repository)


def get_infraestrutura_repository() -> InfraestruturaRepository:
    return InfraestruturaRepository(
        SessionLocal, semaphore=warehouse_query_semaphore
    )


def get_infraestrutura_service(
    repository: InfraestruturaRepository = Depends(get_infraestrutura_repository),
) -> InfraestruturaService:
    return InfraestruturaService(repository)


def get_filtros_service(
    repository: AcessibilidadeRepository = Depends(get_acessibilidade_repository),
) -> FiltrosService:
    return FiltrosService(repository)


def get_distorcao_idade_serie_repository() -> DistorcaoIdadeSerieRepository:
    return DistorcaoIdadeSerieRepository(SessionLocal, semaphore=warehouse_query_semaphore)


def get_distorcao_idade_serie_service(
    repository: DistorcaoIdadeSerieRepository = Depends(get_distorcao_idade_serie_repository),
) -> DistorcaoIdadeSerieService:
    return DistorcaoIdadeSerieService(repository)


def get_gastos_educacao_service() -> GastosEducacaoService:
    return GastosEducacaoService(GastosEducacaoRepository(SessionLocal, warehouse_query_semaphore))


def get_gastos_comparacao_service() -> GastosComparacaoService:
    return GastosComparacaoService(
        GastosComparacaoRepository(SessionLocal, warehouse_query_semaphore)
    )


def get_gastos_escola_service(
    gastos: GastosEducacaoService = Depends(get_gastos_educacao_service),
) -> GastosEscolaService:
    fonte = GastosEscolaRepository(SessionLocal, warehouse_query_semaphore, settings.dad14_csv)
    return GastosEscolaService(gastos, fonte)


__all__ = [
    "get_gastos_escola_service",
    "get_gastos_comparacao_service",
    "get_current_user",
    "get_warehouse_session",
    "get_acessibilidade_repository",
    "get_acessibilidade_service",
    "get_acessibilidade_comparacao_repository",
    "get_acessibilidade_comparacao_service",
    "get_conectividade_repository",
    "get_conectividade_service",
    "get_conectividade_temporal_repository",
    "get_conectividade_temporal_service",
    "get_infraestrutura_repository",
    "get_infraestrutura_service",
    "get_filtros_service",
    "get_distorcao_idade_serie_repository",
    "get_distorcao_idade_serie_service",
    "get_gastos_educacao_service",
    "async_engine",
    "SessionLocal",
    "warehouse_query_semaphore",
]
