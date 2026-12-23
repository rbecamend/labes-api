# DAD14 · Escolas elegíveis para a comparação financeira

Sprint 7 · Taiga #113 · História #109 · Base `equipe/feature/sprint7-dados` em `65a84c9`

**Homologação técnica de 22/12/2026 com PostgreSQL e microdados anuais do INEP.** Há 1.978 escolas distintas elegíveis em pelo menos um exercício. Destas, 1.975 participam de pelo menos uma comparação. Em 7.587 registros escola/ano elegíveis, 7.405 têm dados para cada uma das três comparações. Os 182 restantes pertencem a Acará e Mocajuba em 2025, com anexos financeiros vazios.

A despesa municipal liquidada em Ensino Fundamental contextualiza as condições escolares no mesmo exercício. A fonte não identifica repasses por escola. Não há rateio, atribuição individual de valores ou inferência causal.

[Resumo municipal](resumo_elegibilidade_municipal.csv) · [Auditoria e identificação das fontes](auditoria_dad14.json) · [Amostra nominal](amostra_escolas_elegiveis.csv) · [Script](../../dados/gastos_educacao/escolas_elegiveis.py) · [Consultas SQL](../../dados/gastos_educacao/sql/escolas_elegiveis.sql)

## Resultados

| Unidade | Encontradas | Municipais | Municipais ativas | Municipais com Fundamental e elegíveis | Infraestrutura | Acessibilidade | Conectividade | Cobertura de cada comparação |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2022 | 3.583 | 2.370 | 2.141 | 1.920 | 1.920 | 1.920 | 1.920 | 100% |
| 2023 | 3.396 | 2.339 | 2.124 | 1.900 | 1.900 | 1.900 | 1.900 | 100% |
| 2024 | 3.393 | 2.331 | 2.119 | 1.883 | 1.883 | 1.883 | 1.883 | 100% |
| 2025 | 3.392 | 2.369 | 2.134 | 1.884 | 1.702 | 1.702 | 1.702 | 90,34% |
| Registros escola/ano | 13.764 | 9.409 | 8.518 | 7.587 | 7.405 | 7.405 | 7.405 | 97,60% |
| INEP distintos no período | 3.771 | 2.445 | 2.222 | 1.978 | 1.975 | 1.975 | 1.975 | 99,85% |

Os totais distintos contam cada INEP uma vez se cumprir o critério em algum ano. Nesta carga todas as municipais com matrícula positiva no Fundamental estão em atividade. Entre as elegíveis, 5.697 registros também têm matrícula observada na Educação Infantil ou no Ensino Médio.

### Municípios do SIE

Cada célula apresenta **elegíveis escolares / aptas para cada comparação**. Os resultados das três áreas coincidem após cálculo independente. O CSV traz as contagens e percentuais separados por área e a situação financeira de cada par.

| Município | 2022 | 2023 | 2024 | 2025 |
|---|---:|---:|---:|---:|
| Abaetetuba | 154 / 154 | 154 / 154 | 154 / 154 | 153 / 153 |
| Acará | 144 / 144 | 143 / 143 | 139 / 139 | 133 / 0 |
| Altamira | 134 / 134 | 128 / 128 | 124 / 124 | 133 / 133 |
| Ananindeua | 65 / 65 | 65 / 65 | 68 / 68 | 68 / 68 |
| Baião | 48 / 48 | 48 / 48 | 48 / 48 | 48 / 48 |
| Belém | 80 / 80 | 80 / 80 | 80 / 80 | 92 / 92 |
| Bragança | 127 / 127 | 127 / 127 | 121 / 121 | 120 / 120 |
| Breves | 233 / 233 | 228 / 228 | 227 / 227 | 223 / 223 |
| Cametá | 195 / 195 | 194 / 194 | 194 / 194 | 195 / 195 |
| Castanhal | 64 / 64 | 64 / 64 | 63 / 63 | 63 / 63 |
| Curuçá | 49 / 49 | 48 / 48 | 49 / 49 | 48 / 48 |
| Gurupá | 86 / 86 | 86 / 86 | 87 / 87 | 87 / 87 |
| Igarapé-Miri | 96 / 96 | 97 / 97 | 95 / 95 | 92 / 92 |
| Jacundá | 29 / 29 | 26 / 26 | 26 / 26 | 25 / 25 |
| Limoeiro do Ajuru | 47 / 47 | 47 / 47 | 47 / 47 | 47 / 47 |
| Mocajuba | 49 / 49 | 48 / 48 | 46 / 46 | 49 / 0 |
| Oeiras do Pará | 42 / 42 | 42 / 42 | 42 / 42 | 42 / 42 |
| Porto de Moz | 96 / 96 | 96 / 96 | 96 / 96 | 96 / 96 |
| Salinópolis | 24 / 24 | 24 / 24 | 24 / 24 | 24 / 24 |
| São Caetano de Odivelas | 31 / 31 | 31 / 31 | 32 / 32 | 30 / 30 |
| Tomé-Açu | 95 / 95 | 92 / 92 | 90 / 90 | 85 / 85 |
| Tucuruí | 32 / 32 | 32 / 32 | 31 / 31 | 31 / 31 |
| **Total** | **1.920 / 1.920** | **1.900 / 1.900** | **1.883 / 1.883** | **1.884 / 1.702** |

Mocajuba (1504604) tem 46 escolas comparáveis em 2024 e valor municipal declarado de R$ 68.799.916,83 na conta 12.361. Exemplo de escola elegível nesse ano, a EMEIF QUILOMBOLA ANGELA DE LEAO MENDONCA (15076440) tem 102 matrículas no Fundamental, 37 iniciais e 65 finais. Em 2025 as 49 elegíveis de Mocajuba e as 133 de Acará (1500206) permanecem na relação com `financeiro_anexo_sem_linhas`.

### Motivos de exclusão sem dupla contagem

Aplicando os filtros na ordem abaixo, cada registro fica associado à primeira restrição. No JSON, `motivos_na_base` conta todos os motivos aplicáveis e pode sobrepor categorias.

| Restrição | Registros escola/ano |
|---|---:|
| Rede federal | 59 |
| Rede estadual | 1.917 |
| Rede privada | 2.379 |
| Municipal fora de atividade | 891 |
| Municipal ativa com zero declarado de matrículas no Fundamental | 921 |
| Municipal ativa com matrícula sem informação na linha escolar | 8 |
| Municipal ativa sem linha na tabela de matrícula de 2025 | 2 |
| **Exclusões escolares** | **6.177** |
| Elegível escolar sem dado financeiro | 182 |
| Elegível com dado financeiro sem resposta válida na área avaliada | 0 em cada área |

As dez observações municipais ativas com etapa desconhecida são de Breves e Bragança nos quatro exercícios e Igarapé-Miri em 2022 e 2023. Não há evidência para afirmar ausência de oferta nesses casos. Na base completa, 1.818 registros têm zero informado, 1.025 têm contagem ausente na linha e 296 não têm linha na tabela de matrículas de 2025.

## Fontes e conciliação

O Docker Desktop estava ativo e o PostgreSQL 18.6 respondeu na porta local 5432 com a configuração `DB_*` do projeto. A sessão confirmou `transaction_read_only = on`. O catálogo contém public, silver e gold. Não há schema bronze. O histórico da DAD09 identifica o container como `sie-postgres`. O ambiente restringiu a CLI, a API do Docker e a listagem de redes, por isso o nome atual do container não foi confirmado pela CLI. Nenhum serviço precisou ser iniciado. Não foram feitas gravações no PostgreSQL.

| Fonte | Uso |
|---|---|
| [Universo DAD12](../../dados/gastos_educacao/universo.csv) e `gold.dim_municipio` | 22 municípios em cada um dos quatro anos. Checagem de vínculo único por IBGE e presença no recorte anual. |
| `silver.perfil_escolar_2022` a `silver.perfil_escolar_2025` | Cadastro anual por `NU_ANO_CENSO`, `CO_ENTIDADE`, `CO_MUNICIPIO`, com nome da escola, dependência, localização e funcionamento. Conferido registro a registro com o INEP. |
| `silver.infraestrutura_comum` | 17 campos escolares de infraestrutura e identificação municipal. Os campos cadastrais originais são comparados com o perfil antes da classificação. |
| `gold.fato_acessibilidade` e `gold.fato_conectividade` | 15 e 17 campos respectivamente, por INEP e ano. Os nomes completos estão no SQL e em `CAMPOS`. |
| `gold.dim_tp_dependencia` | Domínio confirmado de 1 federal, 2 estadual, 3 municipal, 4 privada. |
| `silver.gasto_educacao_dca` | `co_municipio` e `exercicio` inteiros, `conta` e `estado_fonte` textuais, `valor_centavos` bigint anulável. Estágio liquidada, exceto intraorçamentárias. |
| [Microdados do Censo Escolar do INEP](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar) | Arquivos anuais de escola e matrículas do Fundamental. Os cinco CSVs conferiram com os MD5 internos dos pacotes. Os SHA-256 dos dicionários correspondem à [matriz documental do projeto](../analise-temporal-infraestrutura/SIE_Matriz_Documental_INEP_17_Indicadores_2022_2025.md). |

O banco não contém as colunas `QT_MAT_FUND*`. A dimensão `silver.dim_entidade` tem `in_fund` sem exercício. A dimensão `gold.dim_entidade` tem apenas uma linha por escola no período. Nenhuma dessas dimensões foi projetada para anos anteriores.

### Evidência anual da etapa de ensino

| Ano | Aba do dicionário | Linha de IN_FUND | Linhas de QT_MAT_FUND, AI e AF | Dados do recorte |
|---|---|---:|---|---|
| 2022 | Cadastro_Escolas | 313 | 330, 331, 332 | 3.583 linhas |
| 2023 | microdados_unidade_coleta | 331 | 347, 348, 354 | 3.396 linhas |
| 2024 | microdados_unidade_coleta | 349 | 365, 366, 372 | 3.393 linhas |
| 2025 | Tabela_de_Matrícula | Ausente | 39, 40, 46 | 3.096 linhas de escola na tabela de matrícula e 3.392 no cadastro |

Entre 2022 e 2024, os CSVs `microdados_ed_basica_AAAA.csv` incluem os indicadores binários `IN_FUND`, `IN_FUND_AI` e `IN_FUND_AF`. Os dicionários definem presença da etapa como uma ou mais matrículas. Os três indicadores conferiram com suas contagens em todos os registros, preservando nulos. Em 2025, os arquivos V2 de escola e matrícula são separados. A contagem positiva mantém o critério operacional das edições anteriores. O dicionário de 2025 identifica as contagens, sem um indicador independente de oferta administrativa.

- INEP com oito dígitos e IBGE com sete, ambos com prefixo 15. Ano com quatro dígitos. Dependência 3 e situação 1 são exigidas na homologação. Os códigos de situação 2, 3 e 4 indicam paralisação ou extinção. Localização 1 urbana e 2 rural.
- A classificação usa total positivo ou, se ausente, um segmento positivo. Sem total, só dois segmentos zerados comprovam zero. Contagens incompatíveis ou desconhecidas bloqueiam a confirmação. `oferece_ensino_fundamental=False` significa ausência de matrícula observada pelo critério do Censo. O zero não prova que a escola não disponibiliza vagas. Não existe campo que permita contar separadamente ausência administrativa de oferta.
- `sem_etapa` identifica contagens ausentes e `sem_linha_matricula` uma chave sem registro complementar. Ambas mantêm a oferta em branco. A presença de outras etapas não exclui a escola.

### Divergências e integridade

| Comparação entre infraestrutura e perfil | 2022 | 2023 | 2024 | 2025 |
|---|---:|---:|---:|---:|
| Nome da escola | 0 | 105 | 666 | 0 |
| Rede | 0 | 0 | 2 | 0 |
| Localização | 0 | 2 | 2 | 0 |
| Funcionamento | 0 | 72 | 87 | 0 |
| Registros com alguma divergência | 0 | 179 | 751 | 0 |

As divergências atingem 930 registros distintos. Os perfis coincidem com os microdados nos quatro atributos e nas três chaves de todas as 13.764 observações. Por isso prevalecem na DAD14. Usar o funcionamento de infraestrutura excluiria indevidamente quatro elegíveis em 2023 e sete em 2024. A correção é restrita à leitura. O cadastro de origem continua divergente.

- Zero chaves duplicadas em cadastro, matrícula, infraestrutura e fatos, zero vínculos municipais inválidos, zero chaves fora do recorte e zero registros complementares órfãos. O painel tem 1.320 lacunas em relação à grade completa de 3.771 INEP por quatro anos. A ausência de linha não comprova encerramento da escola.
- Três INEP mudam de rede. 15149048 e 15155919 passam da estadual para a privada em 2024. 15176487 passa da estadual para a municipal em 2025.
- A [DAD13](AUDITORIA.md) foi reconferida com os ZIPs do FINBRA. As 352 chaves coincidem com a matriz anterior, com 221 declarações, 123 contas sem linha e oito células em anexos vazios. Em 12.361 há 86 declarações e dois anexos vazios. Das 13.764 observações, 13.511 têm disponibilidade financeira. Um zero numérico declarado é válido.
- Cada área tem 12.515 observações com pelo menos uma resposta válida entre todas as redes. Binários aceitam 0 ou 1, contagens aceitam inteiros não negativos, `TP_AEE` aceita 0 a 2 e `TP_REDE_LOCAL` aceita 0 a 3. O código 9 de rede local é desconhecido. A disponibilidade mínima não garante completude de um índice.
- O denominador de `cobertura_pct_*` e `cobertura_comparacao_pct_*` é o total escolar elegível. A primeira medida considera dados escolares disponíveis (100% em cada área). A segunda também exige 12.361 declarada (97,60%). Cada comparação avalia somente sua própria área.

## Reprodução

Usar Python 3.12 com as dependências do projeto e uma pasta nova para cada execução. Colocar na pasta de entrada os quatro ZIPs listados em `auditoria_dad14.json`, preservando o sublinhado final do arquivo de 2025. A opção `--censo-dir` lê os arquivos diretamente. Substituir os caminhos de exemplo conforme necessário.

```powershell
Set-Location C:\Projetos\SIE\labes-api-dad14
$script = 'dados/gastos_educacao/escolas_elegiveis.py'
$envSIE = '../labes-api/.env'
$fontes = Join-Path $HOME 'Downloads'
python $script --env-file $envSIE --inspecionar --saida .local/catalogo
python $script --env-file $envSIE --censo-dir $fontes --saida .local/nova-execucao
python -m pytest -q tests/test_dad14_escolas_elegiveis.py
python -m pytest -q -rs
python dados/gastos_educacao/conferir_amostra.py
$zips = @(Get-ChildItem $fontes -Filter 'finbra_MUN_DespesasporFuncao(AnexoI-E)*.zip' | Select-Object -ExpandProperty FullName)
python dados/gastos_educacao/conferir_finbra.py --env-file $envSIE --verificar-recarga --saida .local/finbra.csv $zips
```

O script faz consultas em uma transação `REPEATABLE READ READ ONLY`. A conferência de recarga financeira ocorre em SQLite descartável. Não versionar o catálogo, a base nominal integral, os ZIPs ou o arquivo de configuração. O modo `--referencias` usa agregados históricos e deve escrever em outra pasta. Sem as matrículas, o PostgreSQL isolado não permite homologar a etapa.

### Conferências pontuais

```sql
SELECT exercicio, co_municipio, estado_fonte, valor_centavos
FROM silver.gasto_educacao_dca
WHERE conta = '12.361' AND co_municipio IN (1504604, 1500206)
  AND exercicio IN (2024, 2025)
ORDER BY exercicio, co_municipio;

SELECT p."NU_ANO_CENSO", p."CO_ENTIDADE", p."TP_SITUACAO_FUNCIONAMENTO" AS perfil,
       i."TP_SITUACAO_FUNCIONAMENTO" AS infraestrutura
FROM silver.perfil_escolar_2024 p
JOIN silver.infraestrutura_comum i USING ("NU_ANO_CENSO", "CO_ENTIDADE", "CO_MUNICIPIO")
WHERE p."TP_SITUACAO_FUNCIONAMENTO" IS DISTINCT FROM i."TP_SITUACAO_FUNCIONAMENTO";
```

### Uso pelo Backend

A relação completa `escolas_elegiveis.csv` tem uma linha por INEP e ano nesta carga, inclusive inelegíveis. Selecionar por ano e IBGE e, para a escola, por INEP. Filtrar pela flag `elegivel_comparacao_*` da área desejada. Ler `True` e `False` explicitamente e preservar campos vazios. Exibir `estado_12361` e os motivos aplicáveis quando a comparação estiver indisponível. As razões separadas por `|` podem citar outras áreas. Nunca somar valores municipais após relacionar escolas.

A amostra contém o primeiro INEP apto em ordem crescente por município/ano, 86 linhas. O arquivo local `lacunas_escola_ano.csv` registra anos não observados. A auditoria identifica chaves e motivos. A execução não requer view nem alteração estrutural.

### Verificações de regressão

Os [41 testes DAD14](../../tests/test_dad14_escolas_elegiveis.py) passaram. Na suíte completa, 322 testes passaram e um teste DAD04 foi pulado por depender do pacote restrito `DAD03B_PACKAGE_DIR`. A amostra DAD12 reproduziu os 16 valores em duas cargas e preservou as regras de retificação. A conferência DAD13 reproduziu as 352 linhas da matriz versionada. Uma apuração independente por `IN_FUND` em 2022–2024 e contagem positiva em 2025 confirmou todas as chaves elegíveis, os 88 grupos e as 86 linhas da amostra. Consultas independentes confirmaram a disponibilidade de cada área por INEP e exercício.
