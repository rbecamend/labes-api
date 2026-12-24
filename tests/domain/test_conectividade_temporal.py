import pytest

from app.domain.conectividade_temporal import (
    agregar_metrica,
    agregar_registros_municipais,
    comparar_metrica,
    normalizar_valor,
)


def test_presenca_preserva_zero_e_exclui_null_do_denominador():
    resultado = agregar_metrica(
        [0, None, 1],
        metrica="in_internet",
        quantidade_escolas_elegiveis=3,
    )

    assert resultado["quantidade_escolas_elegiveis"] == 3
    assert resultado["quantidade_escolas_validas"] == 2
    assert resultado["quantidade_escolas_sem_dados"] == 1
    assert resultado["quantidade_presentes"] == 1
    assert resultado["percentual_presentes"] == 50.0
    assert resultado["cobertura_percentual"] == 66.67


def test_tipo_rede_local_e_agregado_como_categoria():
    resultado = agregar_metrica(
        [1, 2, 2, None],
        metrica="tp_rede_local",
        quantidade_escolas_elegiveis=4,
    )

    assert resultado["tipo"] == "categoria"
    assert resultado["categorias"] == [
        {
            "codigo": 1,
            "descricao": "Rede local a cabo",
            "quantidade_escolas": 1,
            "percentual_validos": 33.33,
        },
        {
            "codigo": 2,
            "descricao": "Rede local wireless",
            "quantidade_escolas": 2,
            "percentual_validos": 66.67,
        },
    ]
    assert "percentual_presentes" not in resultado


def test_quantidade_de_equipamentos_permanece_absoluta_e_trata_extremo():
    resultado = agregar_metrica(
        [0, 4, 88888, None],
        metrica="qt_desktop_aluno",
        quantidade_escolas_elegiveis=4,
    )

    assert resultado["tipo"] == "quantidade"
    assert resultado["quantidade_total"] == 4
    assert resultado["quantidade_escolas_com_quantidade"] == 2
    assert resultado["quantidade_escolas_com_valor_extremo"] == 1
    assert resultado["media_por_escola"] == 2.0
    assert resultado["quantidade_escolas_sem_dados"] == 1
    assert "percentual_presentes" not in resultado


def test_comparacao_calcula_diferenca_apenas_para_presenca():
    presenca = comparar_metrica("in_internet", 1, [0, 1, None])
    quantidade = comparar_metrica("qt_tablet_aluno", 5, [0, 10, None])
    categoria = comparar_metrica("tp_rede_local", 2, [1, 2, 2])

    assert presenca["escola_percentual"] == 100.0
    assert presenca["percentual_presentes"] == 50.0
    assert presenca["diferenca_pontos_percentuais"] == 50.0
    assert quantidade["quantidade_total"] == 10
    assert quantidade["media_por_escola"] == 5.0
    assert quantidade["diferenca_para_media"] == 0.0
    assert categoria["escola_codigo_categoria"] == 2
    assert categoria["categorias"][1]["codigo"] == 2


def test_denominador_municipal_zero_e_representado_sem_percentual():
    resultado = agregar_registros_municipais([], ["in_internet"])
    assert resultado["situacao"] == "denominador_zero"
    assert resultado["quantidade_escolas_elegiveis"] == 0
    assert resultado["indicadores"]["in_internet"]["percentual_presentes"] is None


def test_valores_invalidos_nao_sao_convertidos_em_percentual():
    with pytest.raises(ValueError):
        normalizar_valor("in_internet", 2)
    with pytest.raises(ValueError):
        normalizar_valor("qt_tablet_aluno", -1)



def test_codigo_nao_informado_de_rede_local_nao_entra_na_cobertura():
    from app.domain.conectividade_temporal import informacao_disponivel

    resultado = agregar_metrica(
        [0, 1, 2, 3, 9, None],
        metrica="tp_rede_local",
        quantidade_escolas_elegiveis=6,
    )

    assert resultado["quantidade_escolas_validas"] == 4
    assert resultado["quantidade_escolas_sem_dados"] == 2
    assert [item["codigo"] for item in resultado["categorias"]] == [0, 1, 2, 3]
    assert resultado["categorias"][0]["descricao"] == "Sem rede local"
    assert informacao_disponivel({"tp_rede_local": 9}, ["tp_rede_local"]) is False
    assert informacao_disponivel({"tp_rede_local": 0}, ["tp_rede_local"]) is True



def test_codigos_nove_em_presenca_sao_informacao_ausente():
    from app.domain.conectividade_temporal import informacao_disponivel

    resultado = agregar_metrica(
        [0, 1, 9, None],
        metrica="in_aces_internet_disp_pessoais",
        quantidade_escolas_elegiveis=4,
    )
    comparacao = comparar_metrica(
        "in_aces_internet_disp_pessoais",
        9,
        [0, 1, 9],
    )

    assert resultado["quantidade_escolas_validas"] == 2
    assert resultado["quantidade_escolas_sem_dados"] == 2
    assert resultado["percentual_presentes"] == 50.0
    assert comparacao["valor_escola"] == 9
    assert comparacao["escola_percentual"] is None
    assert comparacao["diferenca_pontos_percentuais"] is None
    assert comparacao["escola_informacao_disponivel"] is False
    assert comparacao["descricao_valor_escola"] == "Não informado"
    assert informacao_disponivel(
        {"in_aces_internet_disp_pessoais": 9},
        ["in_aces_internet_disp_pessoais"],
    ) is False
