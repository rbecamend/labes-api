import asyncio

from sqlalchemy import create_engine, insert

from app.models.acessibilidade import dim_entidade, fato_acessibilidade
from app.models.infraestrutura import (
    dim_tp_dependencia,
    infraestrutura_comum,
)
from app.repositories.acessibilidade_comparacao_repository import (
    AcessibilidadeComparacaoRepository,
)


class _Mappings:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows

    def first(self):
        return self._rows[0] if self._rows else None


class _Rows:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return _Mappings(self._rows)


class _RepoLocal(AcessibilidadeComparacaoRepository):
    def __init__(self, engine):
        self.engine = engine

    async def _execute(self, stmt):
        with self.engine.connect() as connection:
            return _Rows(connection.execute(stmt).mappings().all())


def _acessibilidade(escola, ano, **metricas):
    registro = {
        "co_entidade": escola,
        "nu_ano_censo": ano,
        "pibid": 0,
    }
    registro.update({col.name: None for col in fato_acessibilidade.columns})
    registro.update({"co_entidade": escola, "nu_ano_censo": ano, "pibid": 0})
    registro.update(metricas)
    return registro


def _infra(escola, ano, municipio, dependencia=3):
    registro = {col.name: None for col in infraestrutura_comum.columns}
    registro.update({
        "CO_ENTIDADE": escola,
        "NU_ANO_CENSO": ano,
        "CO_MUNICIPIO": municipio,
        "NO_MUNICIPIO": f"Município {municipio}",
        "NO_ENTIDADE": f"Escola {escola}",
        "TP_DEPENDENCIA": dependencia,
    })
    return registro


def test_historico_de_acessibilidade_usa_municipio_da_infraestrutura_no_ano():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.exec_driver_sql("ATTACH DATABASE ':memory:' AS gold")
        conn.exec_driver_sql("ATTACH DATABASE ':memory:' AS silver")
        dim_entidade.create(conn)
        fato_acessibilidade.create(conn)
        infraestrutura_comum.create(conn)
        dim_tp_dependencia.create(conn)
        conn.execute(insert(dim_entidade), [{
            "co_entidade": 10000001,
            "no_entidade": "Escola alvo",
            "co_municipio": 1501402,
            "tp_dependencia": 3,
            "tp_localizacao": 1,
        }])
        conn.execute(insert(fato_acessibilidade), [
            _acessibilidade(10000001, 2022, in_acessibilidade_rampas=1),
            _acessibilidade(10000001, 2024, in_acessibilidade_rampas=1),
            _acessibilidade(10000002, 2022, in_acessibilidade_rampas=0),
            _acessibilidade(10000003, 2022, in_acessibilidade_rampas=1),
        ])
        conn.execute(insert(infraestrutura_comum), [
            _infra(10000001, 2022, 1501402),
            _infra(10000001, 2024, 1501403),
            _infra(10000002, 2022, 1501402),
            _infra(10000003, 2022, 1501402, dependencia=2),
        ])
        conn.execute(insert(dim_tp_dependencia), [
            {"co_tp_dependencia": 2, "no_tp_dependencia": "Estadual"},
            {"co_tp_dependencia": 3, "no_tp_dependencia": "Municipal"},
        ])

    try:
        repo = _RepoLocal(engine)
        historico = asyncio.run(
            repo.find_historico_escola(
                co_entidade=10000001, anos=[2022, 2024]
            )
        )
        pares = __import__("asyncio").run(
            repo.find_pares_municipais(
                co_entidade_excluida=10000001,
                co_municipio=1501402,
                ano=2022,
                rede_ensino=["Municipal"],
            )
        )

        assert [(r.nu_ano_censo, r.co_municipio) for r in historico] == [
            (2022, 1501402),
            (2024, 1501403),
        ]
        assert [r.co_entidade for r in pares] == [10000002]
        assert pares[0].indicadores["in_acessibilidade_rampas"] == 0
    finally:
        engine.dispose()
