import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

CONSULTA = text("""
    SELECT co_municipio, exercicio, valor_centavos, participacao_pct, estado_fonte,
           url_dca, populacao, unidade_populacao, ano_referencia, data_referencia,
           data_malha, tipo_referencia, fonte_populacao, url_populacao, sha256_populacao,
           estado_populacao, gasto_brl_por_habitante, estado_calculo
    FROM silver.v_gasto_educacao_por_habitante
    WHERE co_municipio = ANY(CAST(:codigos AS integer[]))
      AND exercicio BETWEEN :inicio AND :fim AND conta = :conta
      AND estagio = :estagio AND recorte_contabil = :recorte
    ORDER BY co_municipio, exercicio
""")


class MedidasEducacaoRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession], semaphore: asyncio.Semaphore):
        self.sessionmaker = sessionmaker
        self.semaphore = semaphore

    async def buscar(self, *, codigos, inicio, fim, conta, estagio, recorte):
        async with self.semaphore, self.sessionmaker() as session:
            resultado = await session.execute(CONSULTA, dict(
                codigos=codigos, inicio=inicio, fim=fim, conta=conta, estagio=estagio, recorte=recorte))
            return resultado.mappings().all()
