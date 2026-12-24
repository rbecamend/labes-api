# BE24 — Consultas temporais de Conectividade

## Endpoints

### Série municipal por código IBGE

`GET /conectividade/analise-temporal/municipios/{co_municipio}`

Parâmetros:
- `ano_inicio`, `ano_fim`: intervalo inclusivo; no mínimo dois anos.
- `rede_ensino`: filtro repetível com `Federal`, `Estadual`, `Municipal` ou `Privada`.
- `pibid`: `true` para escolas PIBID, `false` para não PIBID; omitido para panorama geral.
- `indicadores`: filtros repetíveis pelas 17 métricas; omitido para todas.

Exemplo:

```http
GET /conectividade/analise-temporal/municipios/1501402?ano_inicio=2022&ano_fim=2025&rede_ensino=Municipal&indicadores=in_internet&indicadores=qt_tablet_aluno
```

A resposta contém todos os anos do intervalo, inclusive anos sem escolas elegíveis. Em cada ano informa o denominador de escolas elegíveis, escolas com/sem informação e cobertura geral. Cada indicador também contém seu próprio denominador válido, cobertura, unidade e regra de cálculo.

### Comparação escolar por código INEP

`GET /conectividade/analise-temporal/escolas/{co_entidade}/comparacao-municipio`

Aceita os mesmos filtros de rede, PIBID, intervalo e indicadores. O código INEP identifica a escola-alvo; os filtros de rede/PIBID restringem somente as escolas de referência, mantendo a escola-alvo na resposta. A escola-alvo é excluída dos pares usados na comparação municipal.

Exemplo:

```http
GET /conectividade/analise-temporal/escolas/15014021/comparacao-municipio?ano_inicio=2022&ano_fim=2025&rede_ensino=Municipal&indicadores=in_internet&indicadores=tp_rede_local&indicadores=qt_tablet_aluno
```

## Natureza das métricas e cálculo

| Tipo | Métricas | Agregação e unidade |
|---|---|---|
| Presença | Campos `IN_*` | Contagem de respostas 1 e percentual sobre respostas válidas 0/1. Unidade: escolas/respondentes. |
| Categoria | `TP_REDE_LOCAL` | Distribuição por código de rede local; percentuais usam somente categorias válidas. Unidade: escolas. |
| Quantidade | `QT_DESKTOP_ALUNO`, `QT_COMP_PORTATIL_ALUNO`, `QT_TABLET_ALUNO` | Soma e média em equipamentos, nunca percentual. O marcador 88888 é contabilizado à parte e não entra na soma/média. |

Zero é resposta válida. `NULL` e códigos 9 de “não informado” são excluídos do denominador válido. Para `TP_REDE_LOCAL`, os códigos 0–3 são categorias válidas e 9 representa não informado. Nas métricas de dispositivos de acesso à internet que admitem o código 9, ele também representa não informado.

Para cada indicador, a cobertura é `escolas com resposta válida / escolas elegíveis × 100`. Na comparação escolar, a diferença em pontos percentuais só é calculada para indicadores de presença. Categorias são comparadas por distribuição e quantidades por diferença em unidades absolutas entre o valor da escola e a média das escolas de referência com quantidade utilizável.

## Fonte e integridade

As métricas vêm de `gold.fato_conectividade`. O município histórico é obtido por `CO_ENTIDADE + NU_ANO_CENSO` em `silver.infraestrutura_comum`, evitando usar o município atual para anos passados.

Duplicidades para escola/ano, códigos não suportados e valores inválidos retornam erro de integridade da fonte. Falhas SQL do warehouse retornam `503 warehouse_unavailable`. A metodologia está identificada como provisória e não homologada.
