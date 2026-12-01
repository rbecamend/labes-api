from dataclasses import asdict
from datetime import timezone

from pydantic import ValidationError
from app.core.exceptions import AppError, NotFoundError, SourceDataInconsistentError, WarehouseUnavailableError
from app.domain.distorcao_idade_serie import (
    ANOS_TDI, CATALOGO_TDI, DependenciaTdi, EtapaTdi, FONTE_TDI_NOME, FONTE_TDI_URL,
    INDICADORES_TDI, LocalizacaoTdi, POR_CAMPO_INEP,
)
from app.repositories.distorcao_idade_serie_repository import DistorcaoIdadeSerieRepository
from app.schemas.distorcao_idade_serie import (
    FiltrosTdiResponse, TaxaTdi, VisaoGeralTdiResponse, PontoTemporalTdi,
    SerieTemporalTdiResponse,
)


class FiltroTdiInvalidoError(AppError):
    status_code = 422
    code = 'validation_error'


def _fonte(anos, data_carga):
    if data_carga is not None:
        # PostgreSQL fornece timestamptz; SQLite dos testes não preserva o fuso.
        data_carga = data_carga.replace(tzinfo=timezone.utc) if data_carga.tzinfo is None else data_carga
        data_carga = data_carga.astimezone(timezone.utc).date()
    return dict(nome=FONTE_TDI_NOME, url=FONTE_TDI_URL, anos_referencia=anos, data_carga=data_carga)


class DistorcaoIdadeSerieService:
    def __init__(self, repository: DistorcaoIdadeSerieRepository):
        self._repository = repository

    async def _municipio(self, codigo):
        municipio = await self._repository.find_municipio(codigo)
        if municipio is None:
            raise NotFoundError(f'Município {codigo} não encontrado no recorte do SIE.')
        return municipio

    @staticmethod
    def _validar_ano(ano, anos):
        if ano not in ANOS_TDI or ano not in anos:
            raise FiltroTdiInvalidoError('Ano não disponível para a Distorção Idade-Série.')

    async def build_filtros(self, *, co_municipio=None, ano=None) -> FiltrosTdiResponse:
        if co_municipio is not None:
            await self._municipio(co_municipio)
        anos = await self._repository.find_anos_disponiveis()
        if not anos:
            raise WarehouseUnavailableError('Nenhum exercício TDI está carregado no recorte do SIE.')
        if ano is not None:
            self._validar_ano(ano, anos)
        registros = await self._repository.find_disponibilidade(co_municipio=co_municipio, ano=ano)
        data_carga = await self._repository.find_data_carga(co_municipio=co_municipio, ano=ano)
        municipios = {}
        for r in registros:
            if (r['indicador'] not in POR_CAMPO_INEP or r['dependencia'] not in DependenciaTdi
                    or r['localizacao'] not in LocalizacaoTdi):
                raise SourceDataInconsistentError('Catálogo TDI contém dimensões desconhecidas.')
            municipios[r['co_municipio']] = r['no_municipio']
        campos = {r['indicador'] for r in registros}
        catalogo = []
        for ordem, indicador in enumerate(CATALOGO_TDI, 1):
            if indicador.campo_inep in campos:
                catalogo.append({**asdict(indicador), 'ordem': ordem})
        data = dict(
            municipios=[dict(co_municipio=c, no_municipio=municipios[c]) for c in sorted(municipios)],
            anos=sorted({r['ano'] for r in registros}),
            dependencias=[d.value for d in DependenciaTdi if d.value in {r['dependencia'] for r in registros}],
            localizacoes=[l.value for l in LocalizacaoTdi if l.value in {r['localizacao'] for r in registros}],
            indicadores=catalogo, fonte=_fonte(anos, data_carga),
        )
        return FiltrosTdiResponse(descricao='filtros_distorcao_idade_serie', data=data)

    async def build_serie_temporal(
        self, *, co_municipio: int, ano_inicio: int, ano_fim: int,
        dependencia='Total', localizacao='Total', etapa='fundamental', serie='fundamental_total',
    ) -> SerieTemporalTdiResponse:
        """Retorna taxa oficial por ano com filtros fixos e variação em p.p.

        Uma lacuna no banco vira `sem_registro`; uma célula com marcador `--`
        vira `nao_informado`. Nenhuma ausência é convertida em zero ou interpolada.
        A variação compara somente a taxa final com a inicial, sem recomposição.
        """
        if ano_inicio not in ANOS_TDI or ano_fim not in ANOS_TDI:
            raise FiltroTdiInvalidoError('Os anos devem estar entre 2022 e 2025.')
        if ano_inicio > ano_fim:
            raise FiltroTdiInvalidoError('ano_inicio deve ser menor ou igual a ano_fim.')
        if ano_fim - ano_inicio + 1 < 2:
            raise FiltroTdiInvalidoError('O período deve conter pelo menos dois anos inclusivos.')
        if dependencia not in DependenciaTdi or localizacao not in LocalizacaoTdi:
            raise FiltroTdiInvalidoError('Dependência administrativa ou localização inválida.')
        if etapa not in EtapaTdi:
            raise FiltroTdiInvalidoError('Etapa deve ser fundamental ou medio.')
        if serie not in INDICADORES_TDI:
            raise FiltroTdiInvalidoError('Série não pertence ao catálogo TDI.')
        definicao = INDICADORES_TDI[serie]
        if definicao.etapa != etapa:
            raise FiltroTdiInvalidoError('A série selecionada não pertence à etapa informada.')

        municipio = await self._municipio(co_municipio)
        anos_disponiveis = await self._repository.find_anos_disponiveis()
        if not anos_disponiveis:
            raise WarehouseUnavailableError('Nenhum exercício TDI está carregado no recorte do SIE.')

        indicador_fonte = definicao.campo_inep
        registros = await self._repository.find_taxas_periodo(
            co_municipio=co_municipio, ano_inicio=ano_inicio, ano_fim=ano_fim,
            dependencia=dependencia, localizacao=localizacao, indicador=indicador_fonte,
        )
        por_ano = {}
        for registro in registros:
            if (
                registro['co_municipio'] != co_municipio
                or not ano_inicio <= registro['ano'] <= ano_fim
                or registro['dependencia'] != dependencia
                or registro['localizacao'] != localizacao
                or registro['indicador'] != indicador_fonte
                or registro['ano'] in por_ano
            ):
                raise SourceDataInconsistentError('Chave duplicada ou recorte temporal TDI inconsistente.')
            por_ano[registro['ano']] = registro

        pontos = []
        precisao = 1
        for ano in range(ano_inicio, ano_fim + 1):
            registro = por_ano.get(ano)
            if registro is None:
                taxa = TaxaTdi(
                    indicador=serie, taxa_percentual=None, estado='sem_registro',
                    valor_original=None, proveniencia=None,
                )
            else:
                try:
                    estados = {'disponivel': 'disponivel', 'sem_taxa_publicada': 'nao_informado'}
                    taxa = TaxaTdi(
                        indicador=serie, taxa_percentual=registro['taxa'],
                        estado=estados[registro['disponibilidade']],
                        valor_original=registro['valor_original'],
                        proveniencia={k: registro[k] for k in ('sha256', 'origem', 'arquivo', 'planilha', 'linha')},
                    )
                except (ValidationError, KeyError, ArithmeticError) as exc:
                    raise SourceDataInconsistentError(
                        'Taxa, disponibilidade ou proveniência TDI inconsistente.'
                    ) from exc
            if taxa.taxa_percentual is not None:
                precisao = max(precisao, -taxa.taxa_percentual.normalize().as_tuple().exponent)
            pontos.append(PontoTemporalTdi(ano=ano, taxa=taxa))

        inicial = pontos[0].taxa
        final = pontos[-1].taxa
        if (inicial.estado == 'disponivel' and final.estado == 'disponivel'
                and inicial.taxa_percentual is not None and final.taxa_percentual is not None):
            variacao_valor = final.taxa_percentual - inicial.taxa_percentual
            variacao_estado = 'disponivel'
            precisao = max(precisao, -variacao_valor.normalize().as_tuple().exponent)
        else:
            variacao_valor = None
            variacao_estado = 'indisponivel'

        data_carga = await self._repository.find_data_carga_periodo(
            co_municipio=co_municipio, ano_inicio=ano_inicio, ano_fim=ano_fim,
        )
        return SerieTemporalTdiResponse(
            descricao='serie_temporal_distorcao_idade_serie_municipio',
            data=dict(
                municipio=municipio,
                filtros=dict(
                    ano_inicio=ano_inicio, ano_fim=ano_fim,
                    dependencia=dependencia, localizacao=localizacao,
                    etapa=etapa, serie=serie,
                ),
                serie=pontos,
                variacao=dict(
                    ano_inicio=ano_inicio, ano_fim=ano_fim,
                    pontos_percentuais=variacao_valor, estado=variacao_estado,
                ),
                fonte=_fonte(anos_disponiveis, data_carga),
                metodologia=dict(
                    versao='distorcao-idade-serie-v1-provisoria', homologada=False,
                    definicao='Percentual oficial de matrículas de estudantes com idade pelo menos dois anos superior à recomendada para a série.',
                    precisao_casas_decimais=precisao,
                    avisos=[
                        'Taxas oficiais do INEP, apresentadas sem recálculo.',
                        'A variação em pontos percentuais é a taxa final menos a inicial, com filtros fixos.',
                        'Zero é uma taxa válida; -- e ausência de linha são estados distintos e não equivalem a zero.',
                        'Não há interpolação de anos sem registro ou taxa publicada.',
                    ] + (['A variação não foi calculada porque a taxa inicial ou final está indisponível.']
                         if variacao_valor is None else []),
                ),
            ),
        )

    async def build_visao_geral(self, *, co_municipio: int, ano=None,
                               dependencia='Total', localizacao='Total', indicadores=None) -> VisaoGeralTdiResponse:
        if dependencia not in DependenciaTdi or localizacao not in LocalizacaoTdi:
            raise FiltroTdiInvalidoError('Dependência administrativa ou localização inválida.')
        selecionados = list(INDICADORES_TDI) if indicadores is None else list(indicadores)
        if (not selecionados or len(selecionados) != len(set(selecionados))
                or any(chave not in INDICADORES_TDI for chave in selecionados)):
            raise FiltroTdiInvalidoError('Selecione de 1 a 17 indicadores conhecidos, sem repetições.')
        # Ordem comum às telas, independente da ordem dos parâmetros repetidos.
        selecionados = [i.chave for i in CATALOGO_TDI if i.chave in selecionados]
        municipio = await self._municipio(co_municipio)
        anos = await self._repository.find_anos_disponiveis()
        if not anos:
            raise WarehouseUnavailableError('Nenhum exercício TDI está carregado no recorte do SIE.')
        ano = max(anos) if ano is None else ano
        self._validar_ano(ano, anos)
        registros = await self._repository.find_taxas(
            co_municipio=co_municipio, ano=ano, dependencia=dependencia, localizacao=localizacao,
            indicadores=[INDICADORES_TDI[chave].campo_inep for chave in selecionados],
        )
        data_carga = await self._repository.find_data_carga(co_municipio=co_municipio, ano=ano)
        por_indicador = {}
        for r in registros:
            campo = r['indicador']
            if (campo not in POR_CAMPO_INEP or POR_CAMPO_INEP[campo].chave not in selecionados
                    or campo in por_indicador or r['co_municipio'] != co_municipio
                    or r['ano'] != ano or r['dependencia'] != dependencia or r['localizacao'] != localizacao):
                raise SourceDataInconsistentError('Chave duplicada ou recorte TDI inconsistente.')
            por_indicador[campo] = r
        taxas = []
        precisao = 1
        for chave in selecionados:
            registro = por_indicador.get(INDICADORES_TDI[chave].campo_inep)
            if registro is None:
                taxas.append(TaxaTdi(indicador=chave, taxa_percentual=None, estado='sem_registro',
                                     valor_original=None, proveniencia=None))
                continue
            try:
                estados = {'disponivel': 'disponivel', 'sem_taxa_publicada': 'nao_informado'}
                estado = estados[registro['disponibilidade']]
                taxa = TaxaTdi(
                    indicador=chave, taxa_percentual=registro['taxa'], estado=estado,
                    valor_original=registro['valor_original'],
                    proveniencia={k: registro[k] for k in ('sha256', 'origem', 'arquivo', 'planilha', 'linha')},
                )
            except (ValidationError, KeyError, ArithmeticError) as exc:
                raise SourceDataInconsistentError('Taxa, disponibilidade ou proveniência TDI inconsistente.') from exc
            if taxa.taxa_percentual is not None:
                precisao = max(precisao, -taxa.taxa_percentual.normalize().as_tuple().exponent)
            taxas.append(taxa)
        return VisaoGeralTdiResponse(
            descricao='visao_geral_distorcao_idade_serie_municipio',
            data=dict(municipio=municipio,
                      filtros=dict(ano=ano, dependencia=dependencia, localizacao=localizacao, indicadores=selecionados),
                      taxas=taxas, fonte=_fonte(anos, data_carga),
                      metodologia=dict(
                          versao='distorcao-idade-serie-v1-provisoria', homologada=False,
                          definicao='Percentual de matrículas de estudantes com idade pelo menos dois anos superior à recomendada para a série.',
                          precisao_casas_decimais=precisao,
                          avisos=['Taxas oficiais do INEP, apresentadas sem recálculo.',
                                  'Total e Pública são agregados oficiais; não são médias das redes.',
                                  'Ausência de taxa e combinação sem registro não equivalem a zero.']
                                 + (['Data de carga desconhecida para registros anteriores à instrumentação.']
                                    if data_carga is None else []),
                      )),
        )
