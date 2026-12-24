import asyncio

from app.core.exceptions import NotFoundError, SourceDataInconsistentError
from app.domain.conectividade_temporal import (
    METRIC_KEYS,
    METRIC_TYPES,
    METRIC_FORMULAS,
    agregar_registros_municipais,
    comparar_metrica,
    detalhar_escola,
    informacao_disponivel,
)
from app.repositories.conectividade_temporal_repository import (
    ConectividadeTemporalRepository,
)

REDES_VALIDAS = {"Federal", "Estadual", "Municipal", "Privada"}
DESCRICAO_MUNICIPIO = "analise_temporal_conectividade_municipio"
DESCRICAO_COMPARACAO = "comparacao_conectividade_escola_municipio"
VERSAO_MUNICIPIO = "conectividade-municipio-v1-provisoria"
VERSAO_COMPARACAO = "conectividade-escola-municipio-v1-provisoria"
AVISOS_METODOLOGIA = [
    "Metodologia descritiva provisória, pendente de homologação pela equipe de Dados.",
    "O vínculo histórico escola/município usa CO_ENTIDADE + NU_ANO_CENSO da silver.infraestrutura_comum.",
    "IN_* é presença 0/1; TP_REDE_LOCAL é categoria; QT_* são quantidades absolutas.",
    "O marcador 88888 de valor extremo é preservado e excluído de soma e média de equipamentos.",
]


class ConectividadeTemporalService:
    def __init__(self, repository: ConectividadeTemporalRepository):
        self._repository = repository

    @staticmethod
    def _resolver_filtros(
        *,
        ano_inicio: int,
        ano_fim: int,
        indicadores: list[str] | None,
        rede_ensino: list[str] | None,
        minimo_dois_anos_de_diferenca: bool,
    ) -> tuple[list[str], list[str] | None]:
        if ano_inicio > ano_fim:
            raise ValueError("O ano inicial não pode ser posterior ao ano final.")
        if minimo_dois_anos_de_diferenca:
            if ano_fim - ano_inicio < 2:
                raise ValueError(
                    "O intervalo solicitado deve abranger pelo menos dois anos completos."
                )
        elif ano_inicio == ano_fim:
            raise ValueError("Selecione no mínimo dois anos, incluindo os extremos.")

        metricas = list(dict.fromkeys(indicadores if indicadores is not None else METRIC_KEYS))
        if not metricas:
            raise ValueError("Informe ao menos uma métrica de conectividade.")
        invalidas = sorted(set(metricas) - set(METRIC_KEYS))
        if invalidas:
            raise ValueError(f"Métricas de conectividade inválidas: {invalidas}")

        if rede_ensino is not None:
            invalidas_rede = sorted(set(rede_ensino) - REDES_VALIDAS)
            if invalidas_rede:
                raise ValueError(f"Redes de ensino inválidas: {invalidas_rede}")
            rede_ensino = list(dict.fromkeys(rede_ensino)) or None
        return metricas, rede_ensino

    @staticmethod
    def _validar_unicidade(registros: list[dict], *, contexto: str) -> None:
        chaves = [
            (int(registro["co_entidade"]), int(registro["nu_ano_censo"]))
            for registro in registros
        ]
        if len(chaves) != len(set(chaves)):
            raise SourceDataInconsistentError(
                f"Há registros duplicados de Conectividade em {contexto}."
            )

    @staticmethod
    def _validar_registro(
        registro: dict,
        *,
        metricas: list[str],
        ano: int | None = None,
    ) -> None:
        if ano is not None and int(registro["nu_ano_censo"]) != ano:
            raise SourceDataInconsistentError(
                "A fonte retornou registro fora do ano solicitado."
            )
        try:
            detalhar_escola(registro["indicadores"], metricas)
        except ValueError as exc:
            raise SourceDataInconsistentError(
                f"A fonte retornou valor inválido em Conectividade: {exc}"
            ) from exc

    async def build_visao_temporal_municipio(
        self,
        *,
        co_municipio: int,
        ano_inicio: int,
        ano_fim: int,
        indicadores: list[str] | None = None,
        rede_ensino: list[str] | None = None,
        pibid: bool | None = None,
    ) -> dict:
        metricas, redes = self._resolver_filtros(
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            indicadores=indicadores,
            rede_ensino=rede_ensino,
            minimo_dois_anos_de_diferenca=False,
        )
        municipio = await self._repository.find_identificacao_municipio(
            co_municipio=co_municipio
        )
        if municipio is None:
            raise NotFoundError(f"Município {co_municipio} não encontrado.")

        registros = await self._repository.find_registros_municipio(
            co_municipio=co_municipio,
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            rede_ensino=redes,
            pibid=pibid,
        )
        self._validar_unicidade(registros, contexto="município/ano")
        por_ano: dict[int, list[dict]] = {ano: [] for ano in range(ano_inicio, ano_fim + 1)}
        for registro in registros:
            ano = int(registro["nu_ano_censo"])
            if ano not in por_ano:
                raise SourceDataInconsistentError(
                    "A fonte retornou ano fora do intervalo solicitado."
                )
            self._validar_registro(registro, metricas=metricas, ano=ano)
            por_ano[ano].append(registro)

        serie = []
        for ano in range(ano_inicio, ano_fim + 1):
            try:
                agregado = agregar_registros_municipais(por_ano[ano], metricas)
            except ValueError as exc:
                raise SourceDataInconsistentError(str(exc)) from exc
            serie.append({"ano": ano, **agregado})

        return {
            "descricao": DESCRICAO_MUNICIPIO,
            "data": {
                "municipio": {
                    "co_municipio": int(municipio["co_municipio"]),
                    "no_municipio": municipio["no_municipio"],
                },
                "filtros": {
                    "rede_ensino": redes or [],
                    "pibid": pibid,
                    "ano_inicio": ano_inicio,
                    "ano_fim": ano_fim,
                    "indicadores": metricas,
                },
                "metodologia": {
                    "versao": VERSAO_MUNICIPIO,
                    "homologada": False,
                    "formula": "agregacao_por_tipo_de_metrica",
                    "tipos_metricas": {
                        key: METRIC_TYPES[key] for key in metricas
                    },
                    "avisos": AVISOS_METODOLOGIA,
                },
                "serie": serie,
            },
        }

    async def build_comparacao_municipio(
        self,
        *,
        co_entidade: int,
        ano_inicio: int,
        ano_fim: int,
        indicadores: list[str] | None = None,
        rede_ensino: list[str] | None = None,
        pibid: bool | None = None,
    ) -> dict:
        metricas, redes = self._resolver_filtros(
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
            indicadores=indicadores,
            rede_ensino=rede_ensino,
            minimo_dois_anos_de_diferenca=True,
        )
        identificacao = await self._repository.find_identificacao_escola(
            co_entidade=co_entidade
        )
        if identificacao is None:
            raise NotFoundError(
                f"Escola {co_entidade} não encontrada na base de Conectividade."
            )

        anos = sorted(set(await self._repository.find_anos_disponiveis(
            ano_inicio=ano_inicio,
            ano_fim=ano_fim,
        )))
        if any(ano < ano_inicio or ano > ano_fim for ano in anos):
            raise SourceDataInconsistentError(
                "A fonte retornou ano fora do intervalo solicitado."
            )

        historico = await self._repository.find_historico_escola(
            co_entidade=co_entidade,
            anos=anos,
        )
        self._validar_unicidade(historico, contexto="da escola selecionada")
        por_ano: dict[int, dict] = {}
        for registro in historico:
            ano = int(registro["nu_ano_censo"])
            if ano not in anos:
                raise SourceDataInconsistentError(
                    "O histórico da escola contém ano fora dos anos disponíveis."
                )
            self._validar_registro(registro, metricas=metricas, ano=ano)
            por_ano[ano] = registro

        registros_com_municipio = [
            (ano, por_ano[ano])
            for ano in anos
            if ano in por_ano and por_ano[ano]["co_municipio"] is not None
        ]
        pares_por_resultado = await asyncio.gather(
            *(
                self._repository.find_pares_municipais(
                    co_entidade_excluida=co_entidade,
                    co_municipio=int(registro["co_municipio"]),
                    ano=ano,
                    rede_ensino=redes,
                    pibid=pibid,
                )
                for ano, registro in registros_com_municipio
            )
        )
        pares_por_ano = {
            ano: pares
            for (ano, _registro), pares in zip(
                registros_com_municipio, pares_por_resultado, strict=True
            )
        }

        serie = []
        for ano in anos:
            registro = por_ano.get(ano)
            if registro is None:
                serie.append(self._ponto_sem_dados(ano, metricas))
                continue

            indicadores_escola = detalhar_escola(
                registro["indicadores"], metricas
            )
            if registro["co_municipio"] is None:
                serie.append({
                    "ano": ano,
                    "situacao": "municipio_historico_indisponivel",
                    "municipio_referencia": None,
                    "pibid_escola": (
                        bool(registro["pibid"]) if registro["pibid"] is not None else None
                    ),
                    "quantidade_pares_elegiveis": 0,
                    "quantidade_pares_com_informacao": 0,
                    "indicadores_escola": indicadores_escola,
                    "comparacao_municipal": None,
                })
                continue

            pares = pares_por_ano.get(ano, [])
            self._validar_unicidade(pares, contexto=f"dos pares municipais no ano {ano}")
            for par in pares:
                self._validar_registro(par, metricas=metricas, ano=ano)
                if int(par["co_municipio"]) != int(registro["co_municipio"]):
                    raise SourceDataInconsistentError(
                        "A fonte retornou par fora do município histórico da escola."
                    )

            quantidade_com_info = sum(
                informacao_disponivel(par["indicadores"], metricas)
                for par in pares
            )
            tem_info_escola = informacao_disponivel(
                registro["indicadores"], metricas
            )
            if not tem_info_escola:
                situacao = "escola_sem_dados"
            elif not pares:
                situacao = "sem_pares_municipio"
            elif quantidade_com_info == 0:
                situacao = "sem_pares_validos"
            else:
                situacao = "disponivel"

            comparacao = {
                key: comparar_metrica(
                    key,
                    registro["indicadores"].get(key),
                    [par["indicadores"].get(key) for par in pares],
                )
                for key in metricas
            }
            serie.append({
                "ano": ano,
                "situacao": situacao,
                "municipio_referencia": {
                    "co_municipio": int(registro["co_municipio"]),
                    "no_municipio": registro["no_municipio"],
                },
                "pibid_escola": (
                    bool(registro["pibid"]) if registro["pibid"] is not None else None
                ),
                "quantidade_pares_elegiveis": len(pares),
                "quantidade_pares_com_informacao": quantidade_com_info,
                "indicadores_escola": indicadores_escola,
                "comparacao_municipal": comparacao,
            })

        return {
            "descricao": DESCRICAO_COMPARACAO,
            "data": {
                "escola": identificacao,
                "filtros": {
                    "rede_ensino": redes or [],
                    "pibid": pibid,
                    "ano_inicio": ano_inicio,
                    "ano_fim": ano_fim,
                    "indicadores": metricas,
                },
                "metodologia": {
                    "versao": VERSAO_COMPARACAO,
                    "homologada": False,
                    "anos": anos,
                    "tipos_metricas": {
                        key: METRIC_TYPES[key] for key in metricas
                    },
                    "regra_escola": (
                        "A escola consultada permanece como alvo, independentemente "
                        "dos filtros de rede e PIBID aplicados às referências."
                    ),
                    "fonte_vinculo_historico": "silver.infraestrutura_comum",
                    "avisos": AVISOS_METODOLOGIA,
                },
                "serie": serie,
            },
        }

    @staticmethod
    def _ponto_sem_dados(ano: int, metricas: list[str]) -> dict:
        return {
            "ano": ano,
            "situacao": "escola_sem_dados",
            "municipio_referencia": None,
            "pibid_escola": None,
            "quantidade_pares_elegiveis": 0,
            "quantidade_pares_com_informacao": 0,
            "indicadores_escola": {
                key: {
                    "tipo": METRIC_TYPES[key],
                    "unidade": (
                        "resposta_0_1" if METRIC_TYPES[key] == "presenca"
                        else "codigo_categoria" if METRIC_TYPES[key] == "categoria"
                        else "equipamentos"
                    ),
                    "regra_calculo": METRIC_FORMULAS[key],
                    "valor": None,
                    "informacao_disponivel": False,
                    "descricao_valor": None,
                    **({"descricao_categoria": None} if METRIC_TYPES[key] == "categoria" else {}),
                    **({"valor_extremo": False} if METRIC_TYPES[key] == "quantidade" else {}),
                }
                for key in metricas
            },
            "comparacao_municipal": None,
        }
