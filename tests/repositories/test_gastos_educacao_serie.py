import asyncio

import pytest
from sqlalchemy.dialects import postgresql

from app.repositories.gastos_educacao_repository import GastosEducacaoRepository


class ResultadoConsulta:
    def __init__(self, linhas):
        self._linhas = linhas

    def mappings(self):
        return self

    def all(self):
        return self._linhas


class SessaoFalsa:
    def __init__(self, linhas):
        self.linhas = linhas
        self.statement = None

    async def execute(self, statement):
        self.statement = statement
        return ResultadoConsulta(self.linhas)


class ContextoSessaoFalsa:
    def __init__(self, sessao):
        self.sessao = sessao

    async def __aenter__(self):
        return self.sessao

    async def __aexit__(self, *_args):
        return False


@pytest.mark.asyncio
async def test_repositorio_consulta_todas_as_disponibilidades_no_intervalo():
    linhas = [
        {'exercicio': 2022, 'conta': '12.361', 'estado_fonte': 'declarado'},
        {'exercicio': 2023, 'conta': '12.361', 'estado_fonte': 'sem_linha'},
        {'exercicio': 2024, 'conta': '12.361', 'estado_fonte': 'anexo_sem_linhas'},
    ]
    sessao = SessaoFalsa(linhas)
    repositorio = GastosEducacaoRepository(
        lambda: ContextoSessaoFalsa(sessao), asyncio.Semaphore(1)
    )

    obtidas = await repositorio.find_serie_temporal(1504604, 2022, 2024)

    assert obtidas == linhas
    sql = str(sessao.statement.compile(
        dialect=postgresql.dialect(), compile_kwargs={'literal_binds': True}
    ))
    assert 'silver.gasto_educacao_dca.estado_fonte' in sql
    assert 'silver.gasto_educacao_dca.exercicio >= 2022' in sql
    assert 'silver.gasto_educacao_dca.exercicio <= 2024' in sql
    assert 'ORDER BY silver.gasto_educacao_dca.exercicio' in sql
    assert 'valor_centavos IS NOT NULL' not in sql
