# BE22 — Comparação municipal das despesas com Educação

Taiga #117 · utiliza a consulta anual BE19/BE99, a referência regional DAD15/#114 e a visão por estágio DAD16/#127.

## Endpoint

```http
GET /gastos-educacao/comparacao-municipios
  ?co_municipio_a=1504604
  &co_municipio_b=1502103
  &exercicio=2024
  &estagio=liquidada
```

### Parâmetros

| Parâmetro | Regra |
|---|---|
| `co_municipio_a` | Código IBGE de sete dígitos do primeiro município do universo auditado do SIE. |
| `co_municipio_b` | Código IBGE de sete dígitos de outro município do universo auditado. Deve ser diferente do primeiro. |
| `exercicio` | Exercício de 2022 a 2025. |
| `estagio` | `empenhada`, `liquidada` ou `paga`. Corresponde à medida selecionada no Anexo I-E. |

A API retorna as sete contas para cada município: 12, 12.361, 12.362, 12.364, 12.365, 12.366 e 12.367. Não há rateio da despesa por escola.

## Regra contábil

A consulta usa exclusivamente a visão `silver.v_gasto_educacao_estagios`, na unidade município IBGE × exercício × conta × estágio × recorte contábil.

- Fonte: DCA/Siconfi, Anexo I-E.
- Estágios: Despesas Empenhadas, Despesas Liquidadas ou Despesas Pagas, em chamadas independentes.
- Recorte: despesas exceto intraorçamentárias.
- Unidade monetária: reais nominais (BRL), com centavos preservados.
- A conta 12 é o Total Geral da Despesa por Função. As contas 12.361, 12.362, 12.364, 12.365, 12.366 e 12.367 são apresentadas individualmente.
- Não somar estágios nem inferir que a lista de subfunções esgota a Função 12.

A participação municipal de cada subfunção é calculada pela própria visão DAD16 a partir do valor em centavos da subfunção e do total declarado da Função 12 no mesmo município, exercício, estágio e recorte. A participação só existe quando o total é positivo. Para a conta 12, percentual é inaplicável.

## Referências de comparação

Cada município selecionado tem duas referências independentes:

1. **Média regional:** média simples dos demais municípios do universo SIE na mesma Região Geográfica Imediata IBGE. O município comparado é excluído. A quantidade de pares possíveis é específica de cada região.
2. **Média do conjunto SIE:** média simples de todos os municípios do universo auditado com informação válida para a conta e medida. Inclui os dois municípios selecionados, quando possuem valor declarado. O denominador é 22.

Para ambas as referências:

- Média em reais = soma dos valores declarados / quantidade de municípios com valor declarado.
- Média percentual = média simples das participações individuais válidas. Não é a razão entre a soma das subfunções e a soma dos totais.
- Zero declarado participa das médias e da cobertura.
- `sem_linha`, `sem_valor`, `estagio_indisponivel`, `anexo_sem_linhas` e `sem_registro` não são convertidos em zero.
- A cobertura é `100 × municípios válidos / denominador`. Quando não há pares territoriais, a cobertura regional é `null`.
- Diferenças são calculadas como município selecionado menos referência, em reais e em pontos percentuais. Os valores são arredondados a duas casas somente na apresentação.

## Exemplo de referência — Mocajuba, 2024, liquidadas

Para Mocajuba (1504604), a matriz DAD16 de 2024 registra as sete contas nos três estágios:

| Conta | Classificação | Empenhada (R$) | Liquidada (R$) | Paga (R$) |
|---|---|---:|---:|---:|
| 12 | Educação | 81.320.923,06 | 81.320.923,06 | 81.288.311,72 |
| 12.361 | Ensino Fundamental | 68.799.916,83 | 68.799.916,83 | 68.799.916,83 |
| 12.362 | Ensino Médio | 1.311.732,56 | 1.311.732,56 | 1.311.732,56 |
| 12.364 | Ensino Superior | 82.715,35 | 82.715,35 | 82.715,35 |
| 12.365 | Educação Infantil | 5.088.757,69 | 5.088.757,69 | 5.088.757,69 |
| 12.366 | Educação de Jovens e Adultos | 435.108,50 | 435.108,50 | 435.108,50 |
| 12.367 | Educação Especial | sem linha | sem linha | sem linha |

As participações publicadas para as seis subfunções disponíveis são 84,60%, 1,61%, 0,10%, 6,26% e 0,54% para as contas declaradas nos estágios empenhada e liquidada; no estágio pago, a participação do Ensino Fundamental é 84,64%, enquanto as demais participações permanecem 1,61%, 0,10%, 6,26% e 0,54%. A conta 12.367 permanece `sem_linha` nos três estágios; ela não é convertida em zero.

Para a comparação regional da conta 12.361 em despesas liquidadas:

| Medida | Valor |
|---|---:|
| Despesa municipal | R$ 68.799.916,83 |
| Participação municipal | 84,60% |
| Média regional em R$ (Cametá, Limoeiro do Ajuru e Oeiras do Pará) | R$ 145.951.631,99 |
| Média regional das participações | 75,99% |
| Diferença para a média regional | -R$ 77.151.715,16 |
| Diferença em pontos percentuais | +8,61 p.p. |

A média regional utiliza os três municípios pares e exclui Mocajuba. A média do conjunto SIE utiliza os 22 municípios com informação válida, sem excluir Mocajuba.

## Disponibilidade

Estados provenientes da DAD16 são preservados:

| Estado | Significado |
|---|---|
| `declarado` | Valor disponível; zero continua sendo declarado. |
| `sem_linha` | Conta sem linha na fonte. |
| `estagio_indisponivel` | Estágio sem valor publicado para a conta. |
| `sem_valor` | Linha existente sem valor. |
| `anexo_sem_linhas` | Anexo sem linhas para o município/exercício. |
| `sem_registro` | Chave ausente na grade consultada; não é transformada em zero. |

Quando a visão sinaliza `lote_divergente`, a API interrompe a resposta com erro de consistência (503). A referência não deve ser calculada a partir de um lote que exige reconciliação.

A participação usa os estados `disponivel`, `nao_aplicavel`, `total_ausente` e `total_nao_positivo`, além dos estados de ausência da própria conta.

As referências retornam, por medida, a média, quantidade de municípios válidos, denominador, cobertura e os códigos IBGE efetivamente incluídos. A função 12 retorna participação e cobertura percentual como `null`, pois a medida não é aplicável.

## Fragmento de resposta

A resposta completa contém dois objetos em `data.municipios`, um para cada código recebido. Cada objeto contém as sete contas. Exemplo do item de Mocajuba para a conta 12.361, com os valores regionais conciliados:

```json
{
  "conta": "12.361",
  "classificacao": "Ensino Fundamental",
  "valor_municipal_brl": "68799916.83",
  "estado_fonte": "declarado",
  "participacao_municipal_percentual": "84.60",
  "estado_participacao": "disponivel",
  "data_carga": null,
  "url_dca": "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2024&no_anexo=DCA-Anexo+I-E&id_ente=1504604",
  "referencia_regional": {
    "media_valor_brl": "145951631.99",
    "municipios_validos_valor": 3,
    "denominador_municipios": 3,
    "cobertura_valor_percentual": "100.00",
    "municipios_considerados_valor": [1502103, 1504000, 1505205],
    "disponibilidade_valor": "completa",
    "media_participacao_percentual": "75.99",
    "municipios_validos_participacao": 3,
    "cobertura_participacao_percentual": "100.00",
    "municipios_considerados_participacao": [1502103, 1504000, 1505205],
    "disponibilidade_participacao": "completa"
  },
  "diferenca_regional_valor_brl": "-77151715.16",
  "diferenca_regional_pontos_percentuais": "8.61",
  "comparavel_regional_valor": true,
  "comparavel_regional_percentual": true
}
```

O item completo também contém `referencia_sie`, com a mesma estrutura de médias, quantidades válidas, denominador, cobertura e códigos utilizados. Nessa referência o denominador é 22 e os municípios selecionados permanecem incluídos quando possuem informação válida. O trecho acima é um fragmento de uma conta, não a resposta HTTP completa.
## Erros

- `404 not_found`: município fora do universo de 22 municípios auditados do SIE.
- `422`: código inválido, exercício fora de 2022–2025, estágio inválido ou os dois códigos municipais iguais.
- `503 warehouse_unavailable`: visão DAD16 indisponível ou mapa territorial ausente.
- `503 source_data_inconsistent`: chave duplicada, valor/estado incompatível, mapa DAD15 inconsistente ou lote DAD16 divergente.


## Dependência de publicação

A rota depende da visão `silver.v_gasto_educacao_estagios`, criada a partir dos objetos DAD16. O deploy da API não executa a carga nem a migração DAD16. Antes de disponibilizar o endpoint no ambiente integrado, confirmar que a visão e o complemento DAD16 foram publicados no PostgreSQL e que o papel de leitura da API possui permissão SELECT. Sem a visão, a rota retorna 503 e não substitui a ausência da infraestrutura por zero.
## Validação automatizada incluída

- Referência de Mocajuba/2024, conta 12.361, conciliada com a memória de cálculo DAD15.
- Inclusão de todos os 22 municípios no denominador SIE e exclusão do município-alvo da média regional.
- Sete contas na resposta e três estágios disponíveis como filtros.
- Função 12 com percentual inaplicável.
- Zero declarado preservado e incluído nas médias.
- Total nulo/zero/negativo torna a participação indisponível sem apagar o valor da subfunção.
- Estados de ausência e lacunas não convertidos em zero.
- Município fora do universo e parâmetros inválidos rejeitados.
