"""Leitura da visão DAD16 e validação do mapa territorial usado pela BE22."""
import asyncio
import csv
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.dialects import postgresql

from app.core.exceptions import SourceDataInconsistentError
from app.repositories import gastos_comparacao_repository as repo


def escrever_mapa(pasta):
    codigos = list(range(1500001, 1500023))
    caminho = pasta / "municipios_regioes_ibge.csv"
    with caminho.open("w", encoding="utf-8-sig", newline="") as arquivo:
        campos = [
            "co_municipio", "no_municipio", "co_regiao_imediata",
            "no_regiao_imediata", "pares_possiveis", "quantidade_pares_possiveis",
        ]
        writer = csv.DictWriter(arquivo, fieldnames=campos)
        writer.writeheader()
        for codigo in codigos:
            pares = [str(item) for item in codigos if item != codigo]
            writer.writerow({
                "co_municipio": codigo,
                "no_municipio": f"Município {codigo}",
                "co_regiao_imediata": "150001",
                "no_regiao_imediata": "Região teste",
                "pares_possiveis": "|".join(pares),
                "quantidade_pares_possiveis": len(pares),
            })
    return codigos


class Resultado:
    def __init__(self, linhas):
        self._linhas = linhas

    def mappings(self):
        return self

    def all(self):
        return self._linhas


class Sessao:
    def __init__(self, linhas):
        self._linhas = linhas
        self.statement = None

    async def execute(self, statement):
        self.statement = statement
        return Resultado(self._linhas)


def fabricar_sessao(sessao):
    @asynccontextmanager
    async def fabrica():
        yield sessao
    return fabrica


@pytest.mark.asyncio
@pytest.mark.parametrize("estagio", ["empenhada", "liquidada", "paga"])
async def test_consulta_grade_dad16_e_preserva_estados_por_estagio(tmp_path, monkeypatch, estagio):
    codigos = escrever_mapa(tmp_path)
    monkeypatch.setattr(repo, "DOCS", tmp_path)
    repo._ler_municipios_regioes.cache_clear()
    linhas = []
    for codigo in codigos:
        for conta in repo.CONTAS_EDUCACAO:
            declarado = codigo == codigos[0] and conta == "12"
            linhas.append({
                "co_municipio": codigo,
                "exercicio": 2024,
                "conta": conta,
                "estagio": estagio,
                "recorte_contabil": "exceto_intraorcamentarias",
                "valor_centavos": 123456 if declarado else None,
                "estado_fonte": "declarado" if declarado else "sem_linha",
                "url_dca": "https://fonte/dca" if declarado else None,
                "data_carga": datetime(2026, 12, 23, tzinfo=timezone.utc),
                "disponivel": declarado,
                "participacao_pct": None,
            })
    sessao = Sessao(linhas)
    repositorio = repo.GastosComparacaoRepository(
        fabricar_sessao(sessao), asyncio.Semaphore(1)
    )

    dados = await repositorio.carregar(2024, estagio)

    assert len(dados.municipios) == 22
    assert dados.registros[codigos[0], "12"].valor_brl == Decimal("1234.56")
    assert dados.registros[codigos[0], "12"].estado_fonte == "declarado"
    assert dados.registros[codigos[0], "12"].data_carga.isoformat() == "2026-12-23"
    assert dados.registros[codigos[0], "12.361"].estado_fonte == "sem_registro"
    assert dados.registros[codigos[0], "12.361"].valor_brl is None
    sql = str(sessao.statement.compile(dialect=postgresql.dialect()))
    assert "silver.v_gasto_educacao_estagios" in sql
    parametros = sessao.statement.compile(dialect=postgresql.dialect()).params
    assert 2024 in parametros.values()
    assert estagio in parametros.values()
    assert "exceto_intraorcamentarias" in parametros.values()


@pytest.mark.asyncio
async def test_lote_dad16_divergente_bloqueia_comparacao(tmp_path, monkeypatch):
    codigos = escrever_mapa(tmp_path)
    monkeypatch.setattr(repo, "DOCS", tmp_path)
    repo._ler_municipios_regioes.cache_clear()
    sessao = Sessao([{
        "co_municipio": codigos[0],
        "exercicio": 2024,
        "conta": "12",
        "estagio": "liquidada",
        "recorte_contabil": "exceto_intraorcamentarias",
        "valor_centavos": None,
        "estado_fonte": "lote_divergente",
        "url_dca": None,
        "data_carga": None,
        "disponivel": False,
        "participacao_pct": None,
    }])
    repositorio = repo.GastosComparacaoRepository(
        fabricar_sessao(sessao), asyncio.Semaphore(1)
    )

    with pytest.raises(SourceDataInconsistentError, match="Lote DAD16 divergente"):
        await repositorio.carregar(2024, "liquidada")

@pytest.mark.asyncio
async def test_grade_dad16_incompleta_e_rejeitada(tmp_path, monkeypatch):
    codigos = escrever_mapa(tmp_path)
    monkeypatch.setattr(repo, "DOCS", tmp_path)
    repo._ler_municipios_regioes.cache_clear()
    sessao = Sessao([{
        "co_municipio": codigos[0],
        "exercicio": 2024,
        "conta": "12",
        "estagio": "liquidada",
        "recorte_contabil": "exceto_intraorcamentarias",
        "valor_centavos": 123456,
        "estado_fonte": "declarado",
        "url_dca": "https://fonte/dca",
        "data_carga": datetime(2026, 12, 23, tzinfo=timezone.utc),
        "disponivel": True,
        "participacao_pct": None,
    }])
    repositorio = repo.GastosComparacaoRepository(
        fabricar_sessao(sessao), asyncio.Semaphore(1)
    )
    with pytest.raises(SourceDataInconsistentError, match="Grade DAD16 incompleta"):
        await repositorio.carregar(2024, "liquidada")

