import asyncio
from dataclasses import asdict

from app.core.exceptions import NotFoundError, SourceDataInconsistentError
from app.domain.acessibilidade_comparacao import (
    METRIC_KEYS,
    normalizar_indicadores,
    agregar_composicao_municipal,
    calcular_comparacao_acessibilidade_ano,
)
from app.repositories.acessibilidade_comparacao_repository import (
    AcessibilidadeComparacaoRepository,
)

DESCRICAO = "comparacao_acessibilidade_escola_municipio"
VERSAO_METODOLOGIA = "acessibilidade-escola-municipio-v1-provisoria"
REDES_VALIDAS = {"Federal", "Estadual", "Municipal", "Privada"}
AVISOS = [
    "Metodologia provisória, ainda pendente de homologação por Dados.",
    "A referência municipal usa o vínculo histórico escola/ano da silver.infraestrutura_comum.",
    "Os indicadores quantitativos e de tipo são convertidos em presença (> 0); NULL permanece sem informação.",
]


class AcessibilidadeComparacaoService:
    def __init__(self, repository: AcessibilidadeComparacaoRepository):
        self._repository = repository

    async def build_comparacao_municipio(
        self,
        co_entidade: int,
        *,
        rede_ensino: list[str] | None = None,
        ano_inicio: int = 2022,
        ano_fim: int = 2025,
    ) -> dict:
        if ano_fim - ano_inicio < 2:
            raise ValueError(
                "O intervalo solicitado deve abranger pelo menos dois anos completos."
            )
        if rede_ensino is not None:
            invalidas = sorted(set(rede_ensino) - REDES_VALIDAS)
            if invalidas:
                raise ValueError(f"Redes de ensino inválidas: {invalidas}")
            rede_ensino = list(dict.fromkeys(rede_ensino))

        identificacao = await self._repository.find_identificacao_escola(
            co_entidade=co_entidade
        )
        if identificacao is None:
            raise NotFoundError(f"Escola {co_entidade} não encontrada na base de Acessibilidade.")

        anos = sorted(set(await self._repository.find_anos_disponiveis(
            ano_inicio=ano_inicio, ano_fim=ano_fim
        )))
        if any(ano < ano_inicio or ano > ano_fim for ano in anos):
            raise SourceDataInconsistentError(
                "A fonte retornou ano fora do intervalo solicitado."
            )

        historico = await self._repository.find_historico_escola(
            co_entidade=co_entidade, anos=anos
        )
        por_ano = {}
        for registro in historico:
            ano = registro.nu_ano_censo
            if ano not in anos:
                raise SourceDataInconsistentError(
                    "O histórico da escola contém ano fora dos anos disponíveis."
                )
            if ano in por_ano:
                raise SourceDataInconsistentError(
                    f"Há registros duplicados de Acessibilidade para a escola {co_entidade} no ano {ano}."
                )
            por_ano[ano] = registro

        registros_mapeados = [
            (ano, registro)
            for ano, registro in por_ano.items()
            if registro.co_municipio is not None
        ]
        pares_por_resultado = await asyncio.gather(
            *(
                self._repository.find_pares_municipais(
                    co_entidade_excluida=co_entidade,
                    co_municipio=registro.co_municipio,
                    ano=ano,
                    rede_ensino=rede_ensino,
                )
                for ano, registro in registros_mapeados
            )
        )
        pares_por_ano = {
            ano: pares
            for (ano, _registro), pares in zip(
                registros_mapeados, pares_por_resultado, strict=True
            )
        }

        serie = []
        for ano in anos:
            registro = por_ano.get(ano)
            if registro is None:
                serie.append(self._ponto_sem_dados(ano))
                continue

            if registro.co_municipio is None:
                resultado = asdict(
                    calcular_comparacao_acessibilidade_ano(registro, [])
                )
                resultado["situacao"] = "municipio_historico_indisponivel"
                serie.append({
                    **resultado,
                    "municipio_referencia": None,
                    "registro_historico_disponivel": True,
                    "municipio_historico_disponivel": False,
                    "composicao_escola": normalizar_indicadores(registro.indicadores),
                    "composicao_municipal": None,
                })
                continue

            pares = pares_por_ano.get(ano, [])
            try:
                resultado = asdict(
                    calcular_comparacao_acessibilidade_ano(registro, pares)
                )
            except ValueError as exc:
                raise SourceDataInconsistentError(str(exc)) from exc
            serie.append({
                **resultado,
                "municipio_referencia": {
                    "co_municipio": registro.co_municipio,
                    "no_municipio": registro.no_municipio,
                },
                "registro_historico_disponivel": True,
                "municipio_historico_disponivel": True,
                "composicao_escola": normalizar_indicadores(registro.indicadores),
                "composicao_municipal": agregar_composicao_municipal(pares),
            })

        return {
            "descricao": DESCRICAO,
            "data": {
                "escola": identificacao,
                "filtros": {
                    "rede_ensino": rede_ensino or [],
                    "ano_inicio": ano_inicio,
                    "ano_fim": ano_fim,
                },
                "metodologia": {
                    "versao": VERSAO_METODOLOGIA,
                    "homologada": False,
                    "anos": anos,
                    "indicadores": list(METRIC_KEYS),
                    "total_indicadores": len(METRIC_KEYS),
                    "fonte_vinculo_historico": "silver.infraestrutura_comum",
                    "regra_indicadores_quantitativos": "presenca_quando_maior_que_zero",
                    "avisos": AVISOS,
                },
                "serie": serie,
            },
        }

    @staticmethod
    def _ponto_sem_dados(ano: int) -> dict:
        return {
            "ano": ano,
            "situacao": "escola_sem_dados",
            "municipio_referencia": None,
            "registro_historico_disponivel": False,
            "municipio_historico_disponivel": False,
            "indice_escola_percentual": None,
            "quantidade_indicadores_presentes": 0,
            "quantidade_indicadores_validos": 0,
            "total_indicadores": len(METRIC_KEYS),
            "cobertura_indicadores_percentual": 0.0,
            "media_municipal_percentual": None,
            "diferenca_pontos_percentuais": None,
            "quantidade_pares_validos": 0,
            "denominador_pares": 0,
            "cobertura_pares_percentual": None,
            "composicao_escola": {chave: None for chave in METRIC_KEYS},
            "composicao_municipal": None,
        }
