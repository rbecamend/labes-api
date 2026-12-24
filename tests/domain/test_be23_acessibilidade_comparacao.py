from app.domain.acessibilidade_comparacao import (
    METRIC_KEYS,
    AcessibilidadeRegistroBruto,
    agregar_composicao_municipal,
    calcular_comparacao_acessibilidade_ano,
    normalizar_indicadores,
)


def _registro(codigo, valores, *, ano=2022, municipio=1501402):
    return AcessibilidadeRegistroBruto(
        co_entidade=codigo,
        no_entidade=f"Escola {codigo}",
        co_municipio=municipio,
        no_municipio="Belém",
        nu_ano_censo=ano,
        indicadores=valores,
    )


def _valores(valor):
    return {chave: valor for chave in METRIC_KEYS}


def test_normaliza_quantidades_em_presenca_e_preserva_null():
    valores = _valores(0)
    valores["qt_prof_psicologo"] = 3
    valores["tp_aee"] = None

    resultado = normalizar_indicadores(valores)

    assert resultado["qt_prof_psicologo"] == 1
    assert resultado["tp_aee"] is None
    assert resultado["in_acessibilidade_rampas"] == 0


def test_media_municipal_da_peso_igual_a_cada_escola():
    escola = _registro(1, _valores(1))
    par_100 = _registro(2, _valores(1))
    par_50_values = _valores(None)
    par_50_values["in_acessibilidade_rampas"] = 1
    par_50_values["in_acessibilidade_corrimao"] = 0
    par_50 = _registro(3, par_50_values)

    resultado = calcular_comparacao_acessibilidade_ano(
        escola, [par_100, par_50]
    )

    assert resultado.indice_escola_percentual == 100.0
    assert resultado.media_municipal_percentual == 75.0
    assert resultado.diferenca_pontos_percentuais == 25.0
    assert resultado.denominador_pares == 2
    assert resultado.quantidade_pares_validos == 2


def test_null_nao_entra_no_denominador_municipal():
    valores = _valores(None)
    valores["in_acessibilidade_rampas"] = 1
    par = _registro(2, valores)

    composicao = agregar_composicao_municipal([par])

    assert composicao["in_acessibilidade_rampas"]["quantidade_validos"] == 1
    assert composicao["in_acessibilidade_rampas"]["percentual_presentes"] == 100.0
    assert composicao["in_acessibilidade_corrimao"]["quantidade_sem_dados"] == 1
    assert composicao["in_acessibilidade_corrimao"]["percentual_presentes"] is None


def test_distingue_ausencia_de_pares_e_pares_sem_dados():
    escola = _registro(1, _valores(1))
    sem_pares = calcular_comparacao_acessibilidade_ano(escola, [])
    pares_sem_dados = calcular_comparacao_acessibilidade_ano(
        escola, [_registro(2, _valores(None))]
    )

    assert sem_pares.situacao == "sem_pares_municipio"
    assert pares_sem_dados.situacao == "sem_pares_validos"
    assert pares_sem_dados.denominador_pares == 1
    assert pares_sem_dados.quantidade_pares_validos == 0


def test_rejeita_pares_duplicados():
    escola = _registro(1, _valores(1))
    par = _registro(2, _valores(1))

    try:
        calcular_comparacao_acessibilidade_ano(escola, [par, par])
    except ValueError as exc:
        assert "duplicadas" in str(exc)
    else:
        raise AssertionError("Esperava rejeição de registros duplicados.")
