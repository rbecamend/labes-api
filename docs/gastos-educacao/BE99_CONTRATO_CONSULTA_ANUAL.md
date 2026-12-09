# #99 — Contrato preliminar da consulta anual de gastos com Educação

Proposta para a [história #97](https://tree.taiga.io/project/rebecamendonca-sie-v2/us/97) e para alinhamento com [Frontend #100](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/100), [QA #101](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/101) e [série temporal #104](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/104). O envelope, o filtro municipal por código IBGE e a separação entre ausência e falha seguem a [BE16](../distorcao-idade-serie/BE16_API_VISAO_GERAL.md). As rotas aqui descritas são propostas.

## Consulta anual

`GET /gastos-educacao/municipios/{co_municipio}?ano={ano}`

- `co_municipio` é o código IBGE de sete dígitos. O frontend reutiliza o seletor municipal.
- `ano` é o exercício obrigatório, com quatro dígitos. A cobertura depende da carga validada da [#50](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/50).
- Para preencher o seletor de exercícios, propõe-se `GET /gastos-educacao/filtros?co_municipio={co_municipio}`, com `descricao: "filtros_gastos_educacao"` e `data.anos` em ordem crescente. Um exercício com zero declarado continua elegível. Para um município conhecido sem exercícios carregados, a lista é vazia.

### Exemplo sintético para Frontend e QA

`GET /gastos-educacao/municipios/1500107?ano=2024`

Os valores, a data de carga e o recorte abaixo são ilustrativos. O estágio `liquidada` representa a proposta em discussão na [#51](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/51).

```json
{
  "descricao": "consulta_anual_gastos_educacao",
  "data": {
    "municipio": {"co_municipio": 1500107, "no_municipio": "Abaetetuba"},
    "filtros": {"ano": 2024},
    "fonte": {"nome": "DCA/Siconfi", "anexo": "I-E", "data_carga": "2026-12-07"},
    "estagio": "liquidada",
    "recorte_contabil": "recorte_sintetico",
    "unidade": "BRL",
    "total_educacao": {"conta": "12", "valor": "1000.00", "estado": "disponivel"},
    "subfuncoes": [
      {"conta": "12.361", "valor": "400.00", "estado": "disponivel", "participacao_percentual": 40},
      {"conta": "12.362", "valor": "0.00", "estado": "disponivel", "participacao_percentual": 0},
      {"conta": "12.364", "valor": null, "estado": "sem_informacao", "participacao_percentual": null}
    ]
  }
}
```

| Conta | Classificação |
| --- | --- |
| `12` | Educação, total oficial da função |
| `12.361` | Ensino Fundamental |
| `12.362` | Ensino Médio |
| `12.364` | Ensino Superior |

A resposta traz as três subfunções nessa ordem, inclusive quando houver ausência. `valor` é uma string decimal em reais nominais com duas casas, ou `null`. A string preserva os centavos no transporte. O frontend formata a moeda para exibição. `fonte.data_carga` é a data UTC registrada pela carga daquele recorte em formato `AAAA-MM-DD`, ou `null` quando esse metadado estiver indisponível.

### Participação e disponibilidade

Para cada subfunção, `participacao_percentual` é um número JSON calculado como `100 × valor / total oficial da função 12`. O cálculo usa valores decimais do mesmo município, exercício, estágio e recorte contábil. A proposta arredonda somente o percentual, a duas casas decimais, com empates arredondados para longe de zero. O saldo da função pode incluir outras subfunções, por isso os percentuais exibidos podem somar menos de 100%.

| Situação | Valor e estado da conta | Participação da subfunção |
| --- | --- | --- |
| Valor disponível e total positivo | Valor em reais e `disponivel` | Percentual calculado |
| Zero declarado e total positivo | `"0.00"` e `disponivel` | `0` |
| Subfunção sem valor | `null` e `sem_informacao` | `null` |
| Subfunção disponível e total ausente, zero ou negativo | Valor da subfunção e `disponivel` | `null` |

### Recortes vazios e erros

| HTTP | Comportamento proposto |
| --- | --- |
| 200 | Consulta bem-sucedida. Para município conhecido e exercício válido sem dados no recorte, os quatro valores são `null` com estado `sem_informacao`. |
| 404 | Município desconhecido ou fora do recorte do SIE, com `code: "not_found"`. |
| 422 | Parâmetro obrigatório ausente ou inválido, com o `detail` padrão do FastAPI. |
| 503 | Falha de consulta ao warehouse ou inconsistência da fonte, com `code: "warehouse_unavailable"` ou `code: "source_data_inconsistent"`. |
| 500 | Falha inesperada, com `code: "internal_error"`. |

Erros da aplicação usam o envelope `{"code": "...", "message": "..."}`. Se a consulta falhar, a interface exibe o erro e retira os valores da seleção anterior.

## Pendências para fechar o contrato

- **#50** entrega o mapeamento da carga por código IBGE e exercício, a cobertura, o metadado da carga e a amostra reproduzível para conciliação até os centavos.
- **#51 e [#34](https://tree.taiga.io/project/rebecamendonca-sie-v2/us/34)** confirmam o estágio da despesa e o tratamento das despesas intraorçamentárias no recorte contábil.
- A integração da rota e do repositório com a base DCA fica para depois dessas decisões. A conciliação com a série da #104 usará a mesma base e os exercícios auditados na [#103](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/103).

Os testes do contrato usam registros sintéticos e rodam com `uv run pytest tests/schemas/test_gastos_educacao.py -q`.
