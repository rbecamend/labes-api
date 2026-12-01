# BE17 — API de análise temporal da Distorção Idade-Série municipal

## Objetivo

Consultar a evolução anual da taxa oficial de Distorção Idade-Série para um município, mantendo fixos a dependência administrativa (rede), a localização, a etapa e a série selecionadas durante todo o período.

## Endpoint

`GET /distorcao-idade-serie/municipios/{co_municipio}/serie-temporal`

### Parâmetros

| Parâmetro | Obrigatório | Valores / regra | Descrição |
|---|---|---|---|
| `co_municipio` | Sim | Código IBGE com sete dígitos | Município consultado |
| `ano_inicio` | Sim | 2022–2025 | Primeiro exercício, inclusive |
| `ano_fim` | Sim | 2022–2025 | Último exercício, inclusive; pelo menos dois anos no intervalo |
| `dependencia` | Não | `Total`, `Pública`, `Federal`, `Estadual`, `Municipal`, `Privada` | Agregado oficial da rede; padrão `Total` |
| `localizacao` | Não | `Total`, `Urbana`, `Rural` | Recorte geográfico; padrão `Total` |
| `etapa` | Sim | `fundamental` ou `medio` | Etapa de ensino |
| `serie` | Sim | Chave pública de um item do catálogo TDI, compatível com a etapa | Ex.: `fundamental_total`, `fundamental_1_ano`, `medio_2_serie` |

O intervalo é inclusivo: `ano_inicio=2023&ano_fim=2024` é válido porque contém dois exercícios. Ano inicial maior que o final, exercício fora de 2022–2025 e intervalo de apenas um ano retornam HTTP 422.

A chave `serie` usa o catálogo público já exposto pela BE16. A etapa deve corresponder ao indicador selecionado: `fundamental_*` pertence a `fundamental`; `medio_*` pertence a `medio`. Não há recomposição de taxas de total ou de subetapa a partir das séries.

### Exemplo

```http
GET /distorcao-idade-serie/municipios/1500107/serie-temporal?ano_inicio=2022&ano_fim=2025&dependencia=Total&localizacao=Total&etapa=fundamental&serie=fundamental_total
```

## Resposta

Envelope: `descricao=serie_temporal_distorcao_idade_serie_municipio`, com `data.municipio`, `data.filtros`, `data.serie`, `data.variacao`, `data.fonte` e `data.metodologia`.

Cada ponto de `data.serie` contém `ano` e `taxa`, que reutiliza o contrato de taxa da BE16 (taxa percentual, estado, valor original e proveniência). Todos os anos do intervalo são devolvidos em ordem cronológica, inclusive quando não há linha na Gold.

Estados:

| Estado | Significado | Taxa |
|---|---|---|
| `disponivel` | Célula oficial numérica, inclusive zero | Número original |
| `nao_informado` | Linha publicada com marcador literal `--` | `null` |
| `sem_registro` | Não existe linha para município/ano/rede/localização/série | `null` |

Não se converte ausência em zero nem se interpola lacunas. Os filtros são mantidos iguais em todos os anos; as taxas agregadas oficiais `Total` e `Pública` são consultadas como publicadas, sem recomposição.

## Variação em pontos percentuais

`data.variacao.pontos_percentuais` é a taxa final menos a taxa inicial. Só é calculada quando os dois extremos possuem `estado=disponivel` e taxa numérica. Caso contrário, `estado=indisponivel` e o valor é `null`. Zero é taxa numérica válida. A variação não é uma variação percentual relativa.

Exemplo conciliado na DAD09: Abaetetuba, Fundamental total, localização Total e dependência Total passou de 19,5% (2022) para 17,0% (2025), variação de −2,5 pontos percentuais. A precisão Decimal da fonte é preservada; não há arredondamento adicional das taxas.

## Metadados e metodologia

A resposta inclui os metadados da fonte INEP, URL, exercícios de referência e última data de carga conhecida dentro do período. Cada ponto publicado preserva SHA-256 do arquivo, origem, nome do ZIP, planilha e linha. A metodologia permanece explicitamente provisória (`homologada=false`), conforme a DAD09; a API não declara homologação.

## Erros

- `404 not_found`: município ausente da dimensão municipal.
- `422 validation_error`: intervalo, etapa, série ou filtros inválidos/incompatíveis.
- `503 warehouse_unavailable`: nenhum exercício TDI carregado ou falha de consulta ao warehouse.
- `503 source_data_inconsistent`: chave duplicada ou taxa/disponibilidade/proveniência incompatível.
- `500 internal_error`: falha inesperada, sem detalhes internos na resposta.

## Testes BE17

`tests/tdi/test_be17_serie_temporal.py` cobre período integral e reduzido, filtros, valores positivos, zero, marcador, ausência de linha, variação disponível/indisponível, parâmetros inválidos, município inexistente e OpenAPI. Usa as amostras independentes DAD09; nenhuma conexão PostgreSQL é feita pelo teste SQLite.

## Validação desta implementação

A versão atual adiciona 19 testes BE17 em `tests/tdi/test_be17_serie_temporal.py`. Eles usam a fixture SQLite e as 12 amostras independentes DAD09 já mantidas pela BE16; a série 2022–2025 de Abaetetuba/Fundamental total reconcilia 19,5%, 19,5%, 18,9% e 17,0%, com variação de −2,5 p.p. O período reduzido 2023–2024 também é verificado.

No ambiente de preparação (Python 3.13.5), a suíte completa teve 281 aprovados e 1 ignorado; a mesma suíte na cópia original teve 262 aprovados e 1 ignorado. O driver `asyncpg` não estava instalado no ambiente, então foi usado um módulo mínimo apenas para permitir a importação do engine; os testes não abriram conexão PostgreSQL. **A validação PostgreSQL 18.6 e a execução no Python 3.12 da equipe continuam pendentes.**
