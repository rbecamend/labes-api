import asyncio
from contextlib import asynccontextmanager

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.distorcao_idade_serie import ANOS_TDI
from app.models.distorcao_idade_serie import dim_municipio, fato_tdi_municipal, tdi_carga_municipal


class DistorcaoIdadeSerieRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession],
                 semaphore: asyncio.Semaphore | None = None):
        self._sessionmaker = sessionmaker
        self._semaphore = semaphore

    @asynccontextmanager
    async def _limit(self):
        if self._semaphore is None:
            yield
        else:
            async with self._semaphore:
                yield

    async def _execute(self, stmt):
        async with self._limit():
            async with self._sessionmaker() as session:
                return await session.execute(stmt)

    async def find_municipio(self, co_municipio: int) -> dict | None:
        d = dim_municipio.c
        result = await self._execute(select(d.co_municipio, d.no_municipio)
                                     .where(d.co_municipio == co_municipio))
        row = result.mappings().first()
        return dict(row) if row is not None else None

    def _origem(self):
        return fato_tdi_municipal.join(
            dim_municipio, fato_tdi_municipal.c.co_municipio == dim_municipio.c.co_municipio,
        )

    async def find_data_carga(self, *, co_municipio=None, ano=None):
        c = tdi_carga_municipal.c
        origem = tdi_carga_municipal.join(dim_municipio, c.co_municipio == dim_municipio.c.co_municipio)
        stmt = select(func.max(c.carregado_em).label('data_carga')).select_from(origem).where(c.ano.in_(ANOS_TDI))
        if co_municipio is not None:
            stmt = stmt.where(c.co_municipio == co_municipio)
        if ano is not None:
            stmt = stmt.where(c.ano == ano)
        row = (await self._execute(stmt)).mappings().first()
        return row['data_carga'] if row is not None else None

    async def find_anos_disponiveis(self) -> list[int]:
        t = fato_tdi_municipal.c
        result = await self._execute(select(t.ano).select_from(self._origem())
                                     .where(t.ano.in_(ANOS_TDI)).distinct().order_by(t.ano))
        return [r['ano'] for r in result.mappings()]

    async def find_disponibilidade(self, *, co_municipio=None, ano=None) -> list[dict]:
        t, d = fato_tdi_municipal.c, dim_municipio.c
        stmt = select(t.co_municipio, d.no_municipio, t.ano, t.dependencia,
                      t.localizacao, t.indicador).select_from(self._origem()).where(t.ano.in_(ANOS_TDI))
        if co_municipio is not None:
            stmt = stmt.where(t.co_municipio == co_municipio)
        if ano is not None:
            stmt = stmt.where(t.ano == ano)
        result = await self._execute(stmt.distinct().order_by(t.co_municipio, t.ano, t.indicador))
        return [dict(r) for r in result.mappings()]

    async def find_taxas(self, *, co_municipio: int, ano: int, dependencia: str,
                        localizacao: str, indicadores: list[str]) -> list[dict]:
        t = fato_tdi_municipal.c
        result = await self._execute(
            select(*t).select_from(self._origem()).where(
                t.co_municipio == co_municipio, t.ano == ano,
                t.dependencia == dependencia, t.localizacao == localizacao,
                t.indicador.in_(indicadores),
            ).order_by(t.indicador)
        )
        return [dict(r) for r in result.mappings()]

    async def find_taxas_periodo(self, *, co_municipio: int, ano_inicio: int, ano_fim: int,
                                 dependencia: str, localizacao: str, indicador: str) -> list[dict]:
        """Consulta uma mesma combinação de filtros em todos os anos do período."""
        t = fato_tdi_municipal.c
        stmt = (
            select(*t).select_from(self._origem())
            .where(
                t.co_municipio == co_municipio,
                t.ano.between(ano_inicio, ano_fim),
                t.dependencia == dependencia,
                t.localizacao == localizacao,
                t.indicador == indicador,
            )
            .order_by(t.ano.asc())
        )
        result = await self._execute(stmt)
        return [dict(row) for row in result.mappings()]

    async def find_data_carga_periodo(self, *, co_municipio: int, ano_inicio: int, ano_fim: int):
        """Retorna o último instante real de carga dentro do período consultado."""
        c = tdi_carga_municipal.c
        origem = tdi_carga_municipal.join(dim_municipio, c.co_municipio == dim_municipio.c.co_municipio)
        stmt = (
            select(func.max(c.carregado_em).label('data_carga'))
            .select_from(origem)
            .where(
                c.co_municipio == co_municipio,
                c.ano.between(ano_inicio, ano_fim),
            )
        )
        row = (await self._execute(stmt)).mappings().first()
        return row['data_carga'] if row is not None else None
