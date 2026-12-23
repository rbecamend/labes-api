# #34 · Regra e amostra da carga #50 para conferência da #97

Propomos usar as despesas liquidadas em reais nominais do Anexo I-E da DCA/Siconfi, no bloco de despesas exceto intraorçamentárias. Em Belém, de 2022 a 2025, a soma das funções liquidadas confere até o centavo com o total desse bloco. A linha global de intraorçamentárias abrange todas as funções municipais. Solicitamos à equipe e ao professor a confirmação desse recorte.

## Amostra de referência

Belém (PA), IBGE 1501402. Filtrar por anexo `DCA-Anexo I-E`, coluna `Despesas Liquidadas`, rótulo `Total Geral da Despesa por Função` e `cod_conta=TotalDespesas`. A classificação aparece no campo `conta`. Capturas preservadas de 08/10/2026, com origem, horário e hash no [manifesto](amostra/manifesto.json).

| Exercício e consulta oficial | 12 Educação | 12.361 Fundamental | 12.362 Médio | 12.364 Superior |
| --- | ---: | ---: | ---: | --- |
| [2023](https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2023&no_anexo=DCA-Anexo+I-E&id_ente=1501402) | R$ 748.602.740,26 | R$ 437.726.017,38 (58,47%) | R$ 2.033.550,68 (0,27%) | Sem informação |
| [2024](https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2024&no_anexo=DCA-Anexo+I-E&id_ente=1501402) | R$ 862.847.902,51 | R$ 506.757.144,27 (58,73%) | R$ 1.991.762,94 (0,23%) | Sem informação |

A participação usa o total oficial da função no mesmo exercício. As demais subfunções também integram o total. Com total positivo, zero declarado gera R$ 0,00 e 0%. Uma conta ausente fica sem informação. Com total ausente ou zero, a participação fica indisponível.

## Reprodução

Na raiz de labes-api, com as dependências do projeto, executar `python dados/gastos_educacao/conferir_amostra.py`. A conferência carrega os quatro exercícios de Belém duas vezes em SQLite, compara os registros e os valores esperados em centavos e usa um caso sintético para conferir zero, ausência e a participação de 40%.

Para a carga no PostgreSQL configurado do SIE, a entrada é `python dados/gastos_educacao/carregar.py --env-file .env`. Para um único par, acrescentar, por exemplo, `--municipio 1501402 --ano 2024`. A coluna `data_carga` registra a gravação e `capturado_em` identifica a consulta à fonte.

A carga no PostgreSQL local processou 88 pares e a reexecução preservou os 352 registros. Para reproduzir com os arquivos do FINBRA, acrescentar ao comando de carga `--finbra-capturado-em CAPTURA_ISO8601 --finbra ZIP_2022 ZIP_2023 ZIP_2024 ZIP_2025`. Informe o instante real de extração do lote, com fuso horário. Se os arquivos foram extraídos em instantes diferentes, carregue cada exercício com `--ano` e seu próprio instante. A data de modificação local do arquivo não determina a versão. Um SHA-256 já gravado preserva inclusive a data da carga. Um arquivo de conteúdo diferente só substitui registros de uma captura anterior. Acará e Mocajuba apresentam anexo vazio em 2025. O teste de zero explícito usa dados sintéticos porque entre as 352 células verificadas não houve valor numérico zero.

Para testar as quatro contas com valores reais, usar Mocajuba (IBGE 1504604). Em 2024, a função 12 soma R$ 81.320.923,06, o Fundamental soma R$ 68.799.916,83, o Médio soma R$ 1.311.732,56 e o Superior soma R$ 82.715,35. A aprovação do recorte e a validação da interface no ambiente da apresentação seguem pendentes. [Consulta oficial de Mocajuba](https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2024&id_ente=1504604&no_anexo=DCA-Anexo+I-E)
