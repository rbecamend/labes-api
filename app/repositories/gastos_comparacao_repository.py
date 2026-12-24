"""Leitura consolidada da DAD16 para a comparação municipal BE22."""
import asyncio
import csv
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Integer, MetaData, Numeric, String, Table, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.exceptions import SourceDataInconsistentError, WarehouseUnavailableError
from app.domain.gastos_comparacao import (
    CONTAS_EDUCACAO,
    ESTADOS_FONTE_VALIDOS,
    RECORTE_CONTABIL,
    de_centavos,
)


DOCS = Path(__file__).resolve().parents[2] / "docs" / "gastos-educacao"

gastos_educacao_estagios = Table(
    "v_gasto_educacao_estagios",
    MetaData(schema="silver"),
    Column("co_municipio", Integer),
    Column("exercicio", Integer),
    Column("conta", String),
    Column("estagio", String),
    Column("recorte_contabil", String),
    Column("valor_centavos", BigInteger),
    Column("estado_fonte", String),
    Column("sha256", String),
    Column("url_dca", String),
    Column("data_carga", DateTime(timezone=True)),
    Column("disponivel", Boolean),
    Column("participacao_pct", Numeric),
)


@dataclass(frozen=True)
class MunicipioTerritorial:
    co_municipio: int
    no_municipio: str
    co_regiao_imediata: str
    no_regiao_imediata: str
    pares_possiveis: tuple[int, ...]


@dataclass(frozen=True)
class RegistroFinanceiro:
    co_municipio: int
    conta: str
    valor_brl: Decimal | None
    estado_fonte: str
    participacao_percentual: Decimal | None
    data_carga: date | None
    url_dca: str | None


@dataclass(frozen=True)
class DadosComparacao:
    municipios: dict[int, MunicipioTerritorial]
    registros: dict[tuple[int, str], RegistroFinanceiro]


def _linhas(caminho: Path):
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        yield from csv.DictReader(arquivo)


@lru_cache(maxsize=2)
def _ler_municipios_regioes(caminho: Path, mtime_ns: int) -> dict[int, MunicipioTerritorial]:
    """Lê o universo DAD15; o mtime invalida o cache após atualização do CSV."""
    municipios = {}
    for linha in _linhas(caminho):
        codigo = int(linha["co_municipio"])
        pares = tuple(int(item) for item in linha["pares_possiveis"].split("|") if item)
        item = MunicipioTerritorial(
            co_municipio=codigo,
            no_municipio=linha["no_municipio"],
            co_regiao_imediata=linha["co_regiao_imediata"],
            no_regiao_imediata=linha["no_regiao_imediata"],
            pares_possiveis=pares,
        )
        if codigo in municipios or codigo in pares or len(pares) != len(set(pares)):
            raise ValueError("Código municipal ou pares territoriais duplicados.")
        if int(linha["quantidade_pares_possiveis"]) != len(pares):
            raise ValueError(f"Quantidade de pares divergente para o município {codigo}.")
        municipios[codigo] = item

    if len(municipios) != 22:
        raise ValueError("O universo territorial da DAD15 deve conter 22 municípios do SIE.")

    for item in municipios.values():
        grupo = {
            codigo for codigo, outro in municipios.items()
            if outro.co_regiao_imediata == item.co_regiao_imediata and codigo != item.co_municipio
        }
        if set(item.pares_possiveis) != grupo:
            raise ValueError(f"Mapa de pares da DAD15 incompleto para {item.co_municipio}.")
        if any(
            par not in municipios
            or municipios[par].co_regiao_imediata != item.co_regiao_imediata
            for par in item.pares_possiveis
        ):
            raise ValueError(f"Par territorial fora da região imediata de {item.co_municipio}.")

    return municipios


def _catalogo() -> dict[int, MunicipioTerritorial]:
    caminho = DOCS / "municipios_regioes_ibge.csv"
    try:
        return _ler_municipios_regioes(caminho, caminho.stat().st_mtime_ns)
    except OSError as exc:
        raise WarehouseUnavailableError("Mapa territorial da DAD15 indisponível.") from exc
    except (ValueError, KeyError, TypeError, csv.Error) as exc:
        raise SourceDataInconsistentError("Mapa territorial da DAD15 inconsistente.") from exc


class GastosComparacaoRepository:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        semaphore: asyncio.Semaphore,
    ):
        self._sessionmaker = sessionmaker
        self._semaphore = semaphore

    async def carregar(self, exercicio: int, estagio: str) -> DadosComparacao:
        municipios = await asyncio.to_thread(_catalogo)
        codigos = sorted(municipios)
        g = gastos_educacao_estagios.c
        stmt = (
            select(
                g.co_municipio,
                g.exercicio,
                g.conta,
                g.estagio,
                g.recorte_contabil,
                g.valor_centavos,
                g.estado_fonte,
                g.url_dca,
                g.data_carga,
                g.disponivel,
                g.participacao_pct,
            )
            .where(
                g.co_municipio.in_(codigos),
                g.exercicio == exercicio,
                g.estagio == estagio,
                g.recorte_contabil == RECORTE_CONTABIL,
                g.conta.in_(CONTAS_EDUCACAO),
            )
            .order_by(g.co_municipio, g.conta)
        )

        async with self._semaphore, self._sessionmaker() as session:
            resultado = await session.execute(stmt)
            linhas = resultado.mappings().all()

        if not linhas:
            raise WarehouseUnavailableError(
                "A visão DAD16 não retornou dados. Verifique a publicação de "
                "silver.v_gasto_educacao_estagios."
            )

        registros: dict[tuple[int, str], RegistroFinanceiro] = {}
        for linha in linhas:
            codigo = int(linha["co_municipio"])
            conta = str(linha["conta"])
            if (
                codigo not in municipios
                or int(linha["exercicio"]) != exercicio
                or linha["estagio"] != estagio
                or linha["recorte_contabil"] != RECORTE_CONTABIL
                or conta not in CONTAS_EDUCACAO
            ):
                raise SourceDataInconsistentError("A visão DAD16 retornou uma chave fora do filtro solicitado.")

            chave = (codigo, conta)
            if chave in registros:
                raise SourceDataInconsistentError(f"Registro DAD16 duplicado para {codigo}/{conta}.")

            estado = str(linha["estado_fonte"])
            if estado == "lote_divergente":
                raise SourceDataInconsistentError(
                    f"Lote DAD16 divergente para o município {codigo}, conta {conta}."
                )
            if estado not in ESTADOS_FONTE_VALIDOS:
                raise SourceDataInconsistentError(
                    f"Estado de disponibilidade desconhecido para {codigo}/{conta}: {estado}."
                )

            try:
                valor = de_centavos(linha["valor_centavos"])
            except (ValueError, TypeError, ArithmeticError) as exc:
                raise SourceDataInconsistentError(
                    f"Valor em centavos inválido para {codigo}/{conta}."
                ) from exc
            if (estado == "declarado") != (valor is not None):
                raise SourceDataInconsistentError(
                    f"Estado e valor incompatíveis para {codigo}/{conta}."
                )
            disponivel = linha["disponivel"]
            if not isinstance(disponivel, bool) or disponivel != (estado == "declarado"):
                raise SourceDataInconsistentError(
                    f"Flag de disponibilidade incompatível para {codigo}/{conta}."
                )

            participacao_bruta = linha["participacao_pct"]
            try:
                participacao = (
                    Decimal(str(participacao_bruta))
                    if participacao_bruta is not None
                    else None
                )
            except (InvalidOperation, ValueError, TypeError) as exc:
                raise SourceDataInconsistentError(
                    f"Participação percentual inválida para {codigo}/{conta}."
                ) from exc
            if participacao is not None and not participacao.is_finite():
                raise SourceDataInconsistentError(
                    f"Participação não finita para {codigo}/{conta}."
                )
            if conta == "12" and participacao is not None:
                raise SourceDataInconsistentError("A função 12 não pode possuir participação percentual.")
            if estado != "declarado" and participacao is not None:
                raise SourceDataInconsistentError(
                    f"Conta indisponível com participação percentual para {codigo}/{conta}."
                )

            carga = linha["data_carga"]
            if isinstance(carga, datetime):
                carga = carga.date()
            elif carga is not None and not isinstance(carga, date):
                raise SourceDataInconsistentError(f"Data de carga inválida para {codigo}/{conta}.")

            registros[chave] = RegistroFinanceiro(
                co_municipio=codigo,
                conta=conta,
                valor_brl=valor,
                estado_fonte=estado,
                participacao_percentual=participacao,
                data_carga=carga,
                url_dca=linha["url_dca"],
            )

        # DAD16 publica uma grade completa de 22 municípios × 7 contas
        # para cada exercício e estágio. Uma linha ausente aqui sinaliza
        # publicação incompleta da visão, não uma ausência financeira válida.
        esperadas = len(codigos) * len(CONTAS_EDUCACAO)
        if len(registros) != esperadas:
            faltantes = [
                (codigo, conta)
                for codigo in codigos
                for conta in CONTAS_EDUCACAO
                if (codigo, conta) not in registros
            ]
            raise SourceDataInconsistentError(
                "Grade DAD16 incompleta para o exercício/estágio solicitado; "
                f"{len(faltantes)} de {esperadas} chaves ausentes."
            )

        # A participação da subfunção só existe se ela e a Função 12
        # estiverem declaradas e o total oficial for positivo.
        for codigo in codigos:
            total = registros[codigo, "12"]
            for conta in CONTAS_EDUCACAO:
                if conta == "12":
                    continue
                registro = registros[codigo, conta]
                aplicavel = (
                    registro.estado_fonte == "declarado"
                    and total.estado_fonte == "declarado"
                    and total.valor_brl is not None
                    and total.valor_brl > 0
                )
                if aplicavel != (registro.participacao_percentual is not None):
                    raise SourceDataInconsistentError(
                        "Disponibilidade da participação diverge da subfunção "
                        f"e do total oficial em {codigo}/{conta}."
                    )

        return DadosComparacao(municipios=municipios, registros=registros)
