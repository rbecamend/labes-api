import pytest

from app.core.exceptions import SourceDataInconsistentError
from app.domain.acessibilidade_comparacao import (
    METRIC_KEYS,
    AcessibilidadeRegistroBruto,
)
from app.services.acessibilidade_comparacao_service import (
    AcessibilidadeComparacaoService,
)


def _registro(codigo, *, ano=2022, municipio=1501402, valor=1):
    return AcessibilidadeRegistroBruto(
        co_entidade=codigo,
        no_entidade=f"Escola {codigo}",
        co_municipio=municipio,
        no_municipio="Belém" if municipio == 1501402 else "Outro município",
        nu_ano_censo=ano,
        indicadores={chave: valor for chave in METRIC_KEYS},
    )


class FakeRepository:
    def __init__(self, historico=None, pares=None, anos=None):
        self.historico = historico or []
        self.pares = pares or {}
        self.anos = [2022, 2024] if anos is None else anos
        self.calls = []

    async def find_identificacao_escola(self, *, co_entidade):
        return {"co_entidade": co_entidade, "no_entidade": f"Escola {co_entidade}"}

    async def find_anos_disponiveis(self, *, ano_inicio, ano_fim):
        return [ano for ano in self.anos if ano_inicio <= ano <= ano_fim]

    async def find_historico_escola(self, *, co_entidade, anos):
        return [registro for registro in self.historico if registro.nu_ano_censo in anos]

    async def find_pares_municipais(
        self, *, co_entidade_excluida, co_municipio, ano, rede_ensino=None
    ):
        self.calls.append((co_municipio, ano, rede_ensino))
        return self.pares.get(ano, [])


async def test_serie_dinamica_usa_municipio_historico_e_preserva_lacuna():
    alvo = _registro(1, ano=2022, municipio=1501402, valor=1)
    par = _registro(2, ano=2022, municipio=1501402, valor=0)
    repo = FakeRepository(historico=[alvo], pares={2022: [par]})
    service = AcessibilidadeComparacaoService(repo)

    resultado = await service.build_comparacao_municipio(
        1, rede_ensino=["Municipal"], ano_inicio=2022, ano_fim=2025
    )

    serie = resultado["data"]["serie"]
    assert [ponto["ano"] for ponto in serie] == [2022, 2024]
    assert serie[0]["municipio_referencia"]["co_municipio"] == 1501402
    assert serie[0]["media_municipal_percentual"] == 0.0
    assert serie[1]["situacao"] == "escola_sem_dados"
    assert repo.calls == [(1501402, 2022, ["Municipal"])]


async def test_registro_sem_vinculo_historico_nao_usa_municipio_atual():
    alvo = _registro(1, ano=2022, municipio=None)
    repo = FakeRepository(historico=[alvo], pares={})
    service = AcessibilidadeComparacaoService(repo)

    resultado = await service.build_comparacao_municipio(
        1, ano_inicio=2022, ano_fim=2025
    )

    ponto = resultado["data"]["serie"][0]
    assert ponto["situacao"] == "municipio_historico_indisponivel"
    assert ponto["municipio_referencia"] is None
    assert repo.calls == []


async def test_duplicidade_no_historico_da_escola_bloqueia_resultado():
    alvo = _registro(1, ano=2022)
    repo = FakeRepository(historico=[alvo, alvo])
    service = AcessibilidadeComparacaoService(repo)

    with pytest.raises(SourceDataInconsistentError):
        await service.build_comparacao_municipio(
            1, ano_inicio=2022, ano_fim=2025
        )
