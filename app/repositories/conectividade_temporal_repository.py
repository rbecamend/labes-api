import asyncio
from contextlib import asynccontextmanager

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.conectividade_temporal import METRIC_KEYS
from app.models.conectividade import dim_entidade, fato_conectividade
from app.models.infraestrutura import dim_tp_dependencia, infraestrutura_comum


def _valor_inteiro(valor):
    return int(valor) if valor is not None else None


def _registro(row) -> dict:
    return {
        "co_entidade": int(row["co_entidade"]),
        "no_entidade": row["no_entidade"],
        "co_municipio": (
            int(row["co_municipio"]) if row["co_municipio"] is not None else None
        ),
        "no_municipio": row["no_municipio"],
        "nu_ano_censo": int(row["nu_ano_censo"]),
        "pibid": _valor_inteiro(row["pibid"]),
        "indicadores": {
            key: _valor_inteiro(row[key]) for key in METRIC_KEYS
        },
    }


class ConectividadeTemporalRepository:
    """Consulta a fato Gold e usa a Silver apenas para o vínculo histórico município/ano."""

    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        semaphore: asyncio.Semaphore | None = None,
    ):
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

    @staticmethod
    def _colunas():
        f = fato_conectividade.c
        i = infraestrutura_comum.c
        e = dim_entidade.c
        return [
            f.co_entidade.label("co_entidade"),
            e.no_entidade.label("no_entidade"),
            i.CO_MUNICIPIO.label("co_municipio"),
            i.NO_MUNICIPIO.label("no_municipio"),
            f.nu_ano_censo.label("nu_ano_censo"),
            f.pibid.label("pibid"),
            *[f[key].label(key) for key in METRIC_KEYS],
        ]

    @staticmethod
    def _join_historico():
        f = fato_conectividade
        i = infraestrutura_comum
        e = dim_entidade
        return (
            f.outerjoin(
                i,
                and_(
                    f.c.co_entidade == i.c.CO_ENTIDADE,
                    f.c.nu_ano_censo == i.c.NU_ANO_CENSO,
                ),
            )
            .outerjoin(e, f.c.co_entidade == e.c.co_entidade)
        )

    async def find_identificacao_escola(self, *, co_entidade: int) -> dict | None:
        f = fato_conectividade.c
        e = dim_entidade.c
        stmt = (
            select(
                f.co_entidade.label("co_entidade"),
                e.no_entidade.label("no_entidade"),
            )
            .select_from(f.outerjoin(e, f.co_entidade == e.co_entidade))
            .where(f.co_entidade == co_entidade)
            .order_by(f.nu_ano_censo.desc())
            .limit(1)
        )
        row = (await self._execute(stmt)).mappings().first()
        if row is None:
            return None
        return {
            "co_entidade": int(row["co_entidade"]),
            "no_entidade": row["no_entidade"] or str(co_entidade),
        }

    async def find_identificacao_municipio(self, *, co_municipio: int) -> dict | None:
        i = infraestrutura_comum.c
        stmt = (
            select(
                i.CO_MUNICIPIO.label("co_municipio"),
                i.NO_MUNICIPIO.label("no_municipio"),
            )
            .where(i.CO_MUNICIPIO == co_municipio)
            .order_by(i.NU_ANO_CENSO.desc().nulls_last())
            .limit(1)
        )
        row = (await self._execute(stmt)).mappings().first()
        return dict(row) if row is not None else None

    async def find_anos_disponiveis(
        self, *, ano_inicio: int, ano_fim: int
    ) -> list[int]:
        f = fato_conectividade.c
        stmt = (
            select(f.nu_ano_censo.label("ano"))
            .where(
                f.co_entidade.is_not(None),
                f.nu_ano_censo.is_not(None),
                f.nu_ano_censo.between(ano_inicio, ano_fim),
            )
            .distinct()
            .order_by(f.nu_ano_censo.asc())
        )
        result = await self._execute(stmt)
        return [int(row["ano"]) for row in result.mappings().all()]

    async def find_historico_escola(
        self, *, co_entidade: int, anos: list[int]
    ) -> list[dict]:
        if not anos:
            return []
        f = fato_conectividade.c
        stmt = (
            select(*self._colunas())
            .select_from(self._join_historico())
            .where(
                f.co_entidade == co_entidade,
                f.nu_ano_censo.in_(anos),
            )
            .order_by(f.nu_ano_censo.asc())
        )
        result = await self._execute(stmt)
        return [_registro(row) for row in result.mappings().all()]

    async def find_pares_municipais(
        self,
        *,
        co_entidade_excluida: int,
        co_municipio: int,
        ano: int,
        rede_ensino: list[str] | None = None,
        pibid: bool | None = None,
    ) -> list[dict]:
        f = fato_conectividade
        i = infraestrutura_comum
        e = dim_entidade
        origem = (
            f.join(
                i,
                and_(
                    f.c.co_entidade == i.c.CO_ENTIDADE,
                    f.c.nu_ano_censo == i.c.NU_ANO_CENSO,
                ),
            )
            .outerjoin(e, f.c.co_entidade == e.c.co_entidade)
        )
        if rede_ensino:
            origem = origem.join(
                dim_tp_dependencia,
                i.c.TP_DEPENDENCIA == dim_tp_dependencia.c.co_tp_dependencia,
            )
        stmt = (
            select(*self._colunas())
            .select_from(origem)
            .where(
                i.c.CO_MUNICIPIO == co_municipio,
                f.c.nu_ano_censo == ano,
                f.c.co_entidade != co_entidade_excluida,
                f.c.co_entidade.is_not(None),
            )
            .order_by(f.c.co_entidade.asc())
        )
        if rede_ensino:
            stmt = stmt.where(
                dim_tp_dependencia.c.no_tp_dependencia.in_(rede_ensino)
            )
        if pibid is not None:
            stmt = stmt.where(f.c.pibid == (1 if pibid else 0))
        result = await self._execute(stmt)
        return [_registro(row) for row in result.mappings().all()]

    async def find_registros_municipio(
        self,
        *,
        co_municipio: int,
        ano_inicio: int,
        ano_fim: int,
        rede_ensino: list[str] | None = None,
        pibid: bool | None = None,
    ) -> list[dict]:
        f = fato_conectividade
        i = infraestrutura_comum
        e = dim_entidade
        origem = (
            f.join(
                i,
                and_(
                    f.c.co_entidade == i.c.CO_ENTIDADE,
                    f.c.nu_ano_censo == i.c.NU_ANO_CENSO,
                ),
            )
            .outerjoin(e, f.c.co_entidade == e.c.co_entidade)
        )
        if rede_ensino:
            origem = origem.join(
                dim_tp_dependencia,
                i.c.TP_DEPENDENCIA == dim_tp_dependencia.c.co_tp_dependencia,
            )
        stmt = (
            select(*self._colunas())
            .select_from(origem)
            .where(
                i.c.CO_MUNICIPIO == co_municipio,
                f.c.nu_ano_censo.between(ano_inicio, ano_fim),
                f.c.co_entidade.is_not(None),
            )
            .order_by(f.c.nu_ano_censo.asc(), f.c.co_entidade.asc())
        )
        if rede_ensino:
            stmt = stmt.where(
                dim_tp_dependencia.c.no_tp_dependencia.in_(rede_ensino)
            )
        if pibid is not None:
            stmt = stmt.where(f.c.pibid == (1 if pibid else 0))
        result = await self._execute(stmt)
        return [_registro(row) for row in result.mappings().all()]
