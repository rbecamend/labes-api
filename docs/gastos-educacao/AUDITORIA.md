# Despesa municipal liquidada em Educação · DCA/Siconfi

## Resultado atualizado · FINBRA e PostgreSQL local

A carga #50 processou os ZIPs municipais de 2022, 2023, 2024 e 2025, com o exercício identificado no cabeçalho de cada CSV. A conferência da tabela `silver.gasto_educacao_dca` confirmou 352 chaves, 221 valores numéricos, 123 contas sem linha em anexos com dados e 8 contas afetadas por dois anexos vazios. Nenhuma das contas selecionadas apresentou zero explícito. A repetição dos mesmos ZIPs preservou todas as linhas, inclusive valores, estados e datas. A matriz identifica cada arquivo por SHA-256. Na importação por ZIP, o operador informa o instante real de extração do lote. A data de carga é registrada separadamente. [Matriz conciliada](matriz_finbra_postgresql.csv) · [Conferência reproduzível](../../dados/gastos_educacao/conferir_finbra.py)

| Exercício | Municípios com total | Com Fundamental | Com Médio | Com Superior |
| --- | ---: | ---: | ---: | ---: |
| 2022 | 22 | 22 | 10 | 2 |
| 2023 | 22 | 22 | 10 | 3 |
| 2024 | 22 | 22 | 10 | 3 |
| 2025 | 20 | 20 | 9 | 2 |

Recomendamos 2022–2025 para total e Fundamental em 20 municípios, e 2022–2024 para Acará e Mocajuba, cujos anexos de 2025 estão vazios. Para Médio e Superior, usar o estado individual de cada célula. Nas 86 declarações com dados, a soma das funções liquidadas conferiu até os centavos com o total exceto intraorçamentárias, e a soma das subfunções de Educação, incluindo as demais, conferiu com o total da função. Nos arquivos examinados, a classificação e o estágio usados para as linhas presentes permitem a comparação nominal. As lacunas pedem aviso localizado.

### Referência com quatro valores para #104 e #106

Mocajuba (PA), IBGE 1504604, Anexo I-E, coluna Despesas Liquidadas, identificador `siconfi-cor_TotalDespesas`. Buscar o código funcional no início do texto da coluna Conta. Os percentuais usam como denominador a linha 12 de cada exercício.

| Exercício | 12 Educação | 12.361 Fundamental | 12.362 Médio | 12.364 Superior |
| --- | ---: | ---: | ---: | ---: |
| [2023](https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2023&id_ente=1504604&no_anexo=DCA-Anexo+I-E) | R$ 80.367.001,92 | R$ 70.490.549,16 (87,71%) | R$ 1.293.688,75 (1,61%) | R$ 33.758,10 (0,04%) |
| [2024](https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2024&id_ente=1504604&no_anexo=DCA-Anexo+I-E) | R$ 81.320.923,06 | R$ 68.799.916,83 (84,60%) | R$ 1.311.732,56 (1,61%) | R$ 82.715,35 (0,10%) |

## Reprodução e uso na #97

Na raiz do repositório, com as dependências do SIE e os quatro ZIPs municipais do FINBRA, execute a carga inicial no PostgreSQL local caso ainda não exista uma carga. Substitua os caminhos e informe o instante real de extração do lote em ISO 8601 com fuso horário. A conferência lê o PostgreSQL em uma transação somente leitura e grava uma nova matriz. Com `--verificar-recarga`, ela também repete a carga em um SQLite descartável e compara os registros e seus metadados.

```shell
python dados/gastos_educacao/carregar.py --env-file .env --finbra-capturado-em CAPTURA_ISO8601 --finbra ZIP_2022 ZIP_2023 ZIP_2024 ZIP_2025
python dados/gastos_educacao/conferir_finbra.py --env-file .env --saida matriz_conferencia.csv --verificar-recarga ZIP_2022 ZIP_2023 ZIP_2024 ZIP_2025
```

A API deve preservar o estado de cada conta. A interface exibe “sem informação” para a conta ausente e “percentual indisponível” quando falta o total da função ou ele vale zero. Com total positivo, um zero declarado corresponde a R$ 0,00 e 0%. Falhas de consulta exigem mensagem de erro e limpeza dos valores da seleção anterior. Os percentuais das três subfunções podem somar menos de 100%, pois a função 12 também inclui outras subfunções. Retificações da DCA podem alterar a cobertura em cargas futuras.

A regra proposta e a conferência da amostra de Belém estão no [registro para a #34](../../dados/gastos_educacao/REGISTRO_PARA_34.md).
