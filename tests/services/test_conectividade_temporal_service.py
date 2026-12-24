import pytest

from app.domain.conectividade_temporal import METRIC_KEYS
from app.schemas.conectividade_temporal import (
    ConectividadeComparacaoResponse,
    ConectividadeMunicipioTemporalResponse,
)
from app.services.conectividade_temporal_service import ConectividadeTemporalService


def registro(co_entidade, ano, *, municipio=1234567, indicadores=None, pibid=0):
    valores = {key: None for key in METRIC_KEYS}
    valores.update(indicadores or {})
    return {
        "co_entidade": co_entidade,
        "no_entidade": f"Escola {co_entidade}",
        "co_municipio": municipio,
        "no_municipio": "Município de Teste" if municipio is not None else None,
        "nu_ano_censo": ano,
        "pibid": pibid,
        "indicadores": valores,
    }


class RepositorioMunicipalFake:
    async def find_identificacao_municipio(self, *, co_municipio):
        return {"co_municipio": co_municipio, "no_municipio": "Município de Teste"}

    async def find_registros_municipio(self, **kwargs):
        return [
            registro(1, 2022, indicadores={"in_internet": 0}),
            registro(2, 2024, indicadores={"in_internet": 1}),
        ]


class RepositorioComparacaoFake:
    def __init__(self, duplicar_par=False):
        self.duplicar_par = duplicar_par

    async def find_identificacao_escola(self, *, co_entidade):
        return {"co_entidade": co_entidade, "no_entidade": "Escola Alvo"}

    async def find_anos_disponiveis(self, **kwargs):
        return [2022, 2023, 2024]

    async def find_historico_escola(self, **kwargs):
        return [
            registro(10_000_001, 2022, indicadores={"in_internet": 0}, pibid=1),
            registro(10_000_001, 2024, indicadores={"in_internet": 1}, pibid=1),
        ]

    async def find_pares_municipais(self, *, ano, **kwargs):
        if ano == 2022:
            par = registro(10_000_002, 2022, indicadores={"in_internet": 1})
            return [par, par] if self.duplicar_par else [par]
        return []


@pytest.mark.asyncio
async def test_serie_municipal_preserva_ano_sem_escolas_e_zero():
    service = ConectividadeTemporalService(RepositorioMunicipalFake())

    resultado = await service.build_visao_temporal_municipio(
        co_municipio=1234567,
        ano_inicio=2022,
        ano_fim=2024,
        indicadores=["in_internet", "tp_rede_local", "qt_desktop_aluno"],
    )
    resposta = ConectividadeMunicipioTemporalResponse.model_validate(resultado)

    serie = resposta.data.serie
    assert [ponto["ano"] for ponto in serie] == [2022, 2023, 2024]
    assert serie[0]["indicadores"]["in_internet"]["percentual_presentes"] == 0.0
    assert serie[0]["cobertura_informacao_percentual"] == 100.0
    assert serie[1]["situacao"] == "denominador_zero"
    assert serie[1]["cobertura_informacao_percentual"] is None
    assert serie[1]["indicadores"]["in_internet"]["percentual_presentes"] is None
    assert serie[2]["indicadores"]["in_internet"]["percentual_presentes"] == 100.0


@pytest.mark.asyncio
async def test_comparacao_escola_exclui_alvo_e_distingue_ano_sem_dados_e_sem_pares():
    service = ConectividadeTemporalService(RepositorioComparacaoFake())

    resultado = await service.build_comparacao_municipio(
        co_entidade=10_000_001,
        ano_inicio=2022,
        ano_fim=2024,
        indicadores=["in_internet", "tp_rede_local", "qt_desktop_aluno"],
        rede_ensino=["Municipal"],
        pibid=True,
    )
    resposta = ConectividadeComparacaoResponse.model_validate(resultado)

    serie = resposta.data.serie
    assert serie[0]["quantidade_pares_elegiveis"] == 1
    assert serie[0]["comparacao_municipal"]["in_internet"]["percentual_presentes"] == 100.0
    assert serie[0]["comparacao_municipal"]["in_internet"]["diferenca_pontos_percentuais"] == -100.0
    assert serie[1]["situacao"] == "escola_sem_dados"
    assert serie[2]["situacao"] == "sem_pares_municipio"
    assert serie[2]["comparacao_municipal"]["in_internet"]["percentual_presentes"] is None
    assert resposta.data.filtros.pibid is True


@pytest.mark.asyncio
async def test_serie_bloqueia_pares_duplicados():
    service = ConectividadeTemporalService(RepositorioComparacaoFake(duplicar_par=True))

    with pytest.raises(Exception, match="duplicados"):
        await service.build_comparacao_municipio(
            co_entidade=10_000_001,
            ano_inicio=2022,
            ano_fim=2024,
            indicadores=["in_internet"],
        )
