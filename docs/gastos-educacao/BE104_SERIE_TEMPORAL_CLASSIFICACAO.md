# BE104 — Série municipal de gastos com Educação por classificação

## Endpoint

`GET /gastos-educacao/municipios/{co_municipio}/serie-temporal`

Parâmetros obrigatórios:

| Parâmetro | Regra |
| --- | --- |
| `co_municipio` | Código IBGE municipal com sete dígitos. |
| `ano_inicio` | Primeiro exercício do intervalo, entre 2022 e 2025. |
| `ano_fim` | Último exercício do intervalo, entre 2022 e 2025; deve ser maior que `ano_inicio`. |
| `conta` | Uma classificação por chamada: `12`, `12.361`, `12.362` ou `12.364`. |

A rota retorna um ponto para cada exercício do intervalo, em ordem crescente e incluindo os extremos. Uma classificação é consultada por vez. O intervalo máximo da auditoria DAD13 é 2022–2025; as disponibilidades variam por município, exercício e conta.

## Contrato de resposta

```json
{
  "descricao": "serie_temporal_gastos_educacao",
  "data": {
    "municipio": {"co_municipio": 1504604, "no_municipio": "Mocajuba"},
    "filtros": {"ano_inicio": 2023, "ano_fim": 2024, "conta": "12.361"},
    "classificacao": {"conta": "12.361", "nome": "Ensino Fundamental"},
    "fonte": {
      "nome": "DCA/Siconfi",
      "anexo": "I-E",
      "estagio": "liquidada",
      "recorte_contabil": "exceto_intraorcamentarias",
      "unidade": "BRL"
    },
    "pontos": [
      {
        "ano": 2023,
        "valor": "70490549.16",
        "disponibilidade": "declarado",
        "participacao_percentual": 87.71,
        "data_carga": "2026-12-12",
        "url_dca": "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2023&id_ente=1504604&no_anexo=DCA-Anexo+I-E"
      },
      {
        "ano": 2024,
        "valor": "68799916.83",
        "disponibilidade": "declarado",
        "participacao_percentual": 84.60,
        "data_carga": "2026-12-12",
        "url_dca": "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2024&id_ente=1504604&no_anexo=DCA-Anexo+I-E"
      }
    ]
  }
}
```

Os valores monetários são strings decimais com duas casas para preservar os centavos. A unidade `BRL` representa reais nominais. A participação de uma subfunção usa a mesma regra da consulta anual (#99): valor da subfunção dividido pelo total oficial da Função 12 no mesmo município e exercício, multiplicado por 100. Para a conta `12`, a participação não se aplica.

## Estados de disponibilidade

| `disponibilidade` | Significado | `valor` |
| --- | --- | --- |
| `declarado` | A fonte declarou valor, inclusive zero. | Número em reais; `0.00` continua sendo zero. |
| `sem_linha` | O anexo contém dados, mas não possui linha para a conta selecionada. | `null` |
| `sem_valor` | Existe linha para a conta, mas a fonte não publicou valor. | `null` |
| `anexo_sem_linhas` | O Anexo I-E não possui linhas para aquele município/exercício. | `null` |
| `lacuna` | Não foi encontrado registro municipal/conta para aquele exercício no intervalo consultado. | `null` |

A API não interpola valores e não converte ausência em zero. Se apenas um exercício tiver valor declarado, esse valor é retornado normalmente; os demais pontos continuam presentes com seu estado de disponibilidade.

## Regras da auditoria DAD13

A matriz da DAD13 abrange 22 municípios, quatro exercícios (2022–2025) e quatro contas: 352 combinações. A auditoria identificou 221 valores declarados, 123 contas sem linha em anexos que contêm dados e oito contas associadas a anexos vazios de Acará e Mocajuba em 2025.

O relatório recomenda 2022–2025 para Educação (12) e Ensino Fundamental (12.361) em 20 municípios; para Acará e Mocajuba, o anexo de 2025 está vazio, então a série é indicada até 2024. Para Ensino Médio e Ensino Superior, o estado deve ser avaliado por célula, sem presumir cobertura uniforme.

## Amostra de conciliação — Mocajuba (IBGE 1504604)

Valores auditados na coluna “Despesas Liquidadas” do Anexo I-E:

| Exercício | 12 Educação | 12.361 Fundamental | 12.362 Médio | 12.364 Superior |
| --- | ---: | ---: | ---: | ---: |
| 2023 | R$ 80.367.001,92 | R$ 70.490.549,16 | R$ 1.293.688,75 | R$ 33.758,10 |
| 2024 | R$ 81.320.923,06 | R$ 68.799.916,83 | R$ 1.311.732,56 | R$ 82.715,35 |

Os valores de 2024 devem coincidir com a consulta anual da BE99 até os centavos. A amostra, os percentuais e as URLs oficiais estão registrados na auditoria DAD13 (`docs/gastos-educacao/AUDITORIA.md` e `matriz_finbra_postgresql.csv`, publicados na branch `feature/sprint7-dados` pela PR #35).

## Erros

- `404 not_found`: município desconhecido ou fora do recorte municipal do SIE.
- `422`: parâmetro ausente/inválido, conta fora das quatro classificações ou intervalo com menos de dois exercícios em ordem crescente.
- `503 warehouse_unavailable` ou `503 source_data_inconsistent`: indisponibilidade do warehouse ou inconsistência dos estados/valores gravados.

## Dependências e ressalvas

A implementação consulta `silver.gasto_educacao_dca`, a mesma tabela utilizada pela BE99. A tabela deve estar carregada conforme a DAD12 (#50), com leitura dos esquemas necessários. A auditoria DAD13 (#103) e sua matriz foram publicadas na PR #35 em `feature/sprint7-dados`; a BE104 utiliza suas regras e amostras sem copiar os artefatos de carga para esta branch.

O estágio de despesa liquidada e o recorte exceto intraorçamentárias seguem a decisão provisória registrada na REQ09/#51. A confirmação metodológica formal ainda precisa ser observada antes de tratar a regra como homologada.

## Validação local da BE104

- Suíte local: 311 testes aprovados e 1 ignorado.
- O teste ignorado (`tests/routes/test_dad04_conciliacao_oficial.py`) depende do pacote restrito DAD03B, externo ao Git.
- Ambiente disponível: Python 3.13.5; o projeto declara Python >=3.12. Como `asyncpg` não estava instalado neste ambiente, foi utilizado um shim somente para permitir a importação do engine durante os testes. Os testes não abriram conexão com PostgreSQL.
- A consulta SQL da série foi compilada com o dialeto PostgreSQL e os testes de rota/serviço usaram repositório simulado.
- Antes do merge, executar novamente em Python 3.12 com `asyncpg` instalado e validar a rota contra PostgreSQL 18.6 contendo a carga DAD12. A conciliação automatizada com a amostra Mocajuba/2023–2024 deve ser confirmada nesse ambiente.
