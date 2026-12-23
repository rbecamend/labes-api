"""DAD15. Fixtures sintéticas e integrações com arquivos locais, sem rede."""
import asyncio
import io
import json
import sys
from contextlib import asynccontextmanager
from fractions import Fraction
from urllib.error import HTTPError

import pytest

from dados.gastos_educacao import media_regional as m
from dados.gastos_educacao import regioes_ibge as ibge


def registro(codigo, valor, conta="12.361", ano=2024, estado="declarado", **extras):
    return dict(co_municipio=codigo, exercicio=ano, conta=conta,
                estagio=m.ESTAGIO, recorte_contabil=m.RECORTE, valor_centavos=valor,
                estado_fonte=estado, **extras)


@pytest.fixture
def localidades():
    # Nomes iguais, códigos distintos. E está na região, mas fora do SIE.
    return {c: dict(co_municipio=c, no_municipio="Homônimo", co_regiao_imediata=g)
            for c, g in zip("ABCDE", "11121")}


def linha(locais, registros, alvo="A", conta="12.361", sie="ABCD"):
    mapa = m.mapear(sie, locais)
    indice = m.indexar(registros, sie)
    return next(r for r in m.calcular(mapa, indice)
                if (r["co_municipio"], r["ano"], r["conta"]) == (alvo, 2024, conta))


def test_pares_por_codigo_excluem_alvo_outra_regiao_e_externos(localidades):
    r = linha(localidades, [registro("A", 5000), registro("B", 100, escolas=20),
                            registro("C", 300, escolas=1000), registro("D", 8000)])
    assert r["municipios_considerados_valor"] == ["B", "C"]
    assert r["media_regional_valor"] == 2 and r["diferenca_valor"] == 48
    assert r["cobertura_territorial"] == 75 and r["cobertura_financeira_valor"] == 100
    assert r["quantidade_municipios_regiao_ibge"] == 4


def test_media_simples_percentuais_sem_ponderar_totais(localidades):
    regs = [registro(c, n, conta) for c, v, t in [("A", 90, 100), ("B", 1, 3), ("C", 2, 300)]
            for conta, n in [("12.361", v), ("12", t)]]
    r = linha(localidades, regs)
    assert r["media_regional_percentual"] == 17
    assert r["diferenca_pontos_percentuais"] == 73
    assert r["media_regional_percentual"] != Fraction(300, 303)
    assert r["media_regional_valor"] == Fraction(3, 200)
    assert m.apresentar(r["media_regional_valor"]) == "0.02"
    assert m.apresentar(r["diferenca_valor"]) == "0.89"


def test_arredondamento_so_na_saida(localidades):
    regs = [registro("B", 1), registro("B", 3, "12"), registro("C", 1), registro("C", 8, "12")]
    r = linha(localidades, regs)
    assert r["media_regional_percentual"] == (Fraction(100, 3) + Fraction(100, 8)) / 2
    assert m.apresentar(Fraction(-1, 200)) == "-0.01"
    assert m.apresentar(Fraction(-1, 1000)) == "0.00"


def test_isolamento_por_exercicio_e_conta(localidades):
    r = linha(localidades, [registro("B", 10, ano=2023), registro("C", 3, conta="12.364")])
    assert r["media_regional_valor"] is None
    assert r["estado_regional_valor"] == "sem_pares_com_dados_validos"
    assert r["cobertura_financeira_valor"] == 0


def test_sem_pares_territoriais(localidades):
    r = linha(localidades, [registro("D", 1)], alvo="D")
    assert r["estado_regional_valor"] == "sem_pares_territoriais"
    assert r["cobertura_financeira_valor"] is None and r["media_regional_valor"] is None


@pytest.mark.parametrize("estado", ["sem_linha", "anexo_sem_linhas", "sem_valor"])
def test_ausencia_municipal_preserva_par_unico(localidades, estado):
    r = linha(localidades, [registro("A", None, estado=estado), registro("B", 123),
                            registro("B", 246, "12"), registro("C", None, estado=estado)])
    assert r["estado_fonte"] == estado and r["valor_municipal"] is None
    assert r["media_regional_valor"] == Fraction(123, 100)
    assert r["media_regional_percentual"] == 50 and r["cobertura_financeira_valor"] == 50
    assert r["estado_regional_valor"] == "par_unico_baixa_cobertura"
    assert r["diferenca_valor"] is None and r["diferenca_pontos_percentuais"] is None


@pytest.mark.parametrize("total", [None, 0, -10])
def test_total_invalido_so_afeta_percentual(localidades, total):
    regs = [registro("B", 10), registro("C", 0), registro("C", 100, "12")]
    if total is not None:
        regs.append(registro("B", total, "12"))
    r = linha(localidades, regs)
    assert r["municipios_considerados_valor"] == ["B", "C"]
    assert r["municipios_considerados_percentual"] == ["C"]
    assert r["media_regional_valor"] == Fraction(5, 100)
    assert r["media_regional_percentual"] == 0
    assert not linha(localidades, regs, alvo="B")["comparavel_percentual"]


def test_zero_municipal_e_total_sem_percentual(localidades):
    regs = [registro("A", 0), registro("A", 120, "12"), registro("B", 3), registro("B", 6, "12")]
    r = linha(localidades, regs)
    assert r["comparavel_valor"] and r["participacao_municipal"] == 0
    assert r["diferenca_pontos_percentuais"] == -50
    total = linha(localidades, regs, conta="12")
    assert total["estado_regional_percentual"] == "nao_aplicavel"
    assert total["quantidade_pares_validos_percentual"] is None
    assert total["comparavel_percentual"] is None and total["media_regional_percentual"] is None


def test_erros_de_vinculo_e_duplicidade(localidades):
    with pytest.raises(ValueError, match="sem vínculo"):
        m.mapear(["Z"], localidades)
    with pytest.raises(ValueError, match="duplicado"):
        m.mapear(["A", "A"], localidades)
    with pytest.raises(ValueError, match="duplicada"):
        m.indexar([registro("A", 0)] * 2, ["A"])


@pytest.mark.parametrize("erro", [dict(estagio="paga"), dict(recorte_contabil="outro"),
                                  dict(valor_centavos=None), dict(estado_fonte="sem_linha"),
                                  dict(exercicio=2021), dict(conta="12.999")])
def test_rejeita_financeiro_incompativel(erro):
    with pytest.raises(ValueError):
        m.indexar([registro("A", 2) | erro], ["A"])


def test_offline_com_integridade_e_contagens_ibge(tmp_path, monkeypatch):
    dados, meta = ibge.carregar()
    assert len(dados) == 144 and meta["url_ibge"] == ibge.URL
    contagens = m.Counter(r["co_regiao_imediata"] for r in dados.values())
    # Quadro sistemático da Divisão Regional de 2017, PA 150001 a 150021.
    assert [contagens[k] for k in sorted(contagens)] == [
        15, 4, 4, 14, 6, 9, 6, 4, 13, 4, 6, 8, 3, 4, 6, 7, 6, 7, 2, 10, 6
    ]
    bruto = (ibge.REFERENCIA / ibge.ARQUIVO).read_bytes()

    def simular(url, timeout):
        assert url == ibge.URL and timeout == 7
        return io.BytesIO(bruto)

    monkeypatch.setattr(ibge, "urlopen", simular)
    ibge.atualizar(tmp_path, 7)
    assert ibge.carregar(tmp_path)[0] == dados
    (tmp_path / ibge.ARQUIVO).write_bytes(bruto + b" ")
    with pytest.raises(ValueError, match="SHA-256"):
        ibge.carregar(tmp_path)


@pytest.mark.parametrize("falha", [TimeoutError(), HTTPError(ibge.URL, 503, "indisponível", {}, None)])
def test_falha_http_preserva_cache(tmp_path, monkeypatch, falha):
    def falhar(*args, **kwargs):
        raise falha

    monkeypatch.setattr(ibge, "urlopen", falhar)
    caminho = tmp_path / ibge.ARQUIVO
    caminho.write_bytes(b"anterior")
    with pytest.raises(RuntimeError):
        ibge.atualizar(tmp_path)
    assert caminho.read_bytes() == b"anterior"


def test_resposta_invalida():
    dados = json.loads((ibge.REFERENCIA / ibge.ARQUIVO).read_bytes())
    for conteudo in [None, [], [{}], dados[:-1], dados + dados[:1], [dict(dados[0], id=1600000)]]:
        with pytest.raises(ValueError):
            ibge.validar(json.dumps(conteudo))
    dados[0]["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"] = "XX"
    with pytest.raises(ValueError, match="UF"):
        ibge.validar(json.dumps(dados))

def test_mocajuba_e_ausencias_reais(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["media_regional", "--saida", str(tmp_path)])
    m.main()
    linhas = list(m.ler(tmp_path / "medias_regionais.csv"))
    indice = {(r["co_municipio"], r["ano"], r["conta"]): r for r in linhas}
    assert len(linhas) == len(indice) == 352
    assert len(list(m.ler(tmp_path / "cobertura_regional.csv"))) == 176
    for r in linhas:
        for coluna in ("pares_possiveis", "municipios_considerados_valor", "municipios_considerados_percentual"):
            assert r["co_municipio"] not in r[coluna].split("|")
    moc = indice["1504604", "2024", "12.361"]
    assert moc["no_regiao_imediata"] == "Cametá"
    assert moc["municipios_considerados_percentual"] == "1502103|1504000|1505205"
    assert moc["media_regional_valor"] == "145951631.99"
    assert moc["media_regional_percentual"] == "75.99"
    assert moc["diferenca_pontos_percentuais"] == "8.61"
    assert indice["1502103", "2025", "12.361"]["estado_regional_valor"] == "parcial"
    assert indice["1502400", "2024", "12.362"]["estado_regional_valor"] == "sem_pares_com_dados_validos"
    assert indice["1504604", "2024", "12.364"]["comparavel_valor"] == "False"
    for c, pct in [("1504604", "61.16"), ("1500206", "61.58")]:
        r = indice[c, "2025", "12.361"]
        assert r["estado_fonte"] == "anexo_sem_linhas" and r["diferenca_valor"] == ""
        assert r["media_regional_percentual"] == pct and r["comparavel_percentual"] == "False"


def test_postgres_em_transacao_de_leitura(tmp_path, monkeypatch):
    import asyncpg

    chamadas = []

    class Conexao:
        @asynccontextmanager
        async def transaction(self, *, isolation, readonly):
            assert isolation == "repeatable_read" and readonly
            chamadas.append("inicio")
            yield
            chamadas.append("fim")

        async def fetch(self, sql, *parametros):
            assert chamadas == ["inicio"]
            if not parametros:
                return [{"co_municipio": 1504604}]
            assert parametros == ([1504604],)
            assert "silver.gasto_educacao_dca" in sql and "exceto_intraorcamentarias" in sql
            return [registro(1504604, 0)]

        async def close(self):
            chamadas.append("fechada")

    async def conectar(**kwargs):
        return Conexao()

    monkeypatch.setattr(asyncpg, "connect", conectar)
    env = tmp_path / "teste.env"
    env.write_text("DB_HOST=teste\nDB_USER=teste\nDB_PASS=\nDB_NAME=teste\n")
    dados = asyncio.run(m.do_banco(env, ["1504604"]))
    assert dados == [registro(1504604, 0)]
    assert chamadas == ["inicio", "fim", "fechada"]


def test_contraprovacao_sql_detecta_desvios_e_chaves():
    linha = dict(co_municipio="1504604", ano=2024, conta="12.361", media_regional_valor=Fraction(0))
    sql = dict(co_municipio=1504604, exercicio=2024, conta="12.361", media_regional_valor="0.00")
    m.conferir_sql([linha], [sql])
    for resultados in [[], [sql, sql], [dict(sql, media_regional_valor=None)]]:
        with pytest.raises(ValueError):
            m.conferir_sql([linha], resultados)


def test_cobertura_grupo_nao_e_cobertura_dos_pares(tmp_path):
    locais, meta = ibge.carregar()
    mapa = m.mapear(m.universo(), locais)
    indice = m.indexar(m.da_matriz(m.MATRIZ), mapa)
    auditoria = m.relatorios(tmp_path, mapa, indice, meta, {})
    grupo = next(r for r in m.ler(tmp_path / "cobertura_regional.csv")
                 if (r["co_regiao_imediata"], r["ano"], r["conta"]) == ("150002", "2025", "12.361"))
    assert grupo["cobertura_grupo_valor"] == "75.00"
    assert grupo["medias_valor"] == "4" and grupo["comparacoes_valor"] == "3"
    assert auditoria["totais"]["medias_valor"] == 189
    assert auditoria["totais"]["medias_percentual"] == 121
    assert auditoria["totais"]["comparacoes_percentual"] == 90
    assert auditoria["totais"]["comparacoes_valor"] == 156
    r = next(r for r in m.ler(tmp_path / "medias_regionais.csv")
             if (r["co_municipio"], r["ano"], r["conta"]) == ("1502103", "2025", "12.361"))
    assert r["cobertura_financeira_valor"] == "66.67"
