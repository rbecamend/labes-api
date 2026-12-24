# DAD17/BE25 · #128 · Continuidade da história #110

Primeira etapa offline. Calcular a despesa de cada conta e estágio em reais por
habitante do mesmo município e ano, preservando a matriz da DAD16.

Branch `feature/DAD17-gastos-por-habitante` no worktree `labes-api-dad17`.
Origem `equipe/feature/sprint7-dados`, commit `7083b363ccfa328d4b75dd178daaa703b20b9785`.
A DAD16 (`b650f2b`) já está integrada pelo PR #39. Sem dependência de merge adicional.

## Insumos

Arquivos fornecidos em `../DAD17-IBGE`. SIDRA 4714, variável 93, Censo de 2022,
e SIDRA 6579, variável 9324, estimativas de 2024 e 2025. Unidade em pessoas.
Manter 2023 sem referência anual validada. Não interpolar nem reaproveitar outro ano.

As três respostas JSON tiveram os SHA-256 conferidos contra fontes.json.
Cada tabela contém 144 municípios do Pará. Os cinco insumos foram copiados sem
alterações para `dados/gastos_educacao/ibge_populacao/`. O manifesto não traz
hash do CSV derivado. Seu SHA-256 local é
`6da55ea7c1295e037b663221386793402c4d90257c27a4d712a79683cf987360`.

## Implementação e conferência offline

Criados `dados/gastos_educacao/gastos_por_habitante.py`, o diretório
`dados/gastos_educacao/ibge_populacao/` com os cinco arquivos e .gitattributes
para preservar os hashes, este documento e [a matriz](matriz_gastos_por_habitante_dad17.csv).
Nenhum arquivo anterior modificado. A leitura valida nível N6, variável, unidade,
anos, unicidade e todos os campos do CSV contra as respostas e o universo SIE.
O índice populacional inclui URL e SHA-256 da fonte em fontes.json. Em 2023
a evidência é periodos_6579.json. Há 88 chaves, 66 válidas e 22 pendentes.

A matriz usa as colunas estado e valor_brl da matriz_cobertura_dad16.csv, já em reais.
Relacionamento muitos para um por IBGE e exercício. Conta, estágio e recorte
identificam cada linha financeira. Dividir o valor original pela população total
municipal em pessoas usando Decimal. ROUND_HALF_UP apenas na apresentação.
Se faltarem ambos, estado_calculo prioriza população e estado preserva a falta financeira.

| Ano | Linhas | Calculáveis |
|---|---:|---:|
| 2022 | 462 | 302 |
| 2023 | 462 | 0 |
| 2024 | 462 | 308 |
| 2025 | 462 | 276 |

Total de 1.848 linhas, 886 calculáveis, 462 sem referência anual e 500 sem despesa
com população válida. Conferência de 2024 para Educação (12), liquidada, em R$/habitante.

- Mocajuba (1504604) — 81.320.923,06 ÷ 28.821 = 2.821,59.
- Belém (1501402) — 862.847.902,51 ÷ 1.398.531 = 616,97.

## Retomada

Criado `tests/test_dad17_gastos_por_habitante.py`. Os 14 testes específicos passaram
com Python 3.12.14. Conferiram hashes, CSV, chaves, ausências, zero, arredondamento,
grade, amostras e reprodução com os arquivos internos. Nenhuma suíte completa executada.

Na raiz do worktree, com as dependências da branch instaladas, executar em PowerShell

```powershell
Set-Location C:/Projetos/SIE/labes-api-dad17
git status -sb
python dados/gastos_educacao/gastos_por_habitante.py
python -m pytest tests/test_dad17_gastos_por_habitante.py -q
```

Para conferir os originais externos, acrescentar `--fontes ../DAD17-IBGE` ao comando
de geração. Usar `--saida` com um caminho alternativo para preservar a matriz atual.

### Próximos passos, ainda não executados

1. Revisar a eventual referência oficial anual de 2023. Manter a lacuna se não houver
   fonte compatível e rastreável. Não bloquear os outros exercícios.
2. Definir persistência populacional no PostgreSQL com chave única por IBGE e exercício.
   Homologar carga idempotente e LEFT JOIN com silver.v_gasto_educacao_estagios.
   Conferir cardinalidade e valores contra a matriz offline. Converter valor_centavos
   em Decimal de reais antes de chamar gasto_por_habitante.
3. Implementar BE25 para seleção da medida em totais e séries. Preservar valor nominal,
   unidade, disponibilidade e filtros de conta, estágio, exercício e município.
4. Integrar ao explorador e à evolução temporal. Testar troca de medida sem perder
   filtros, lacunas de 2023, zero e as duas amostras. Rodar regressão completa depois.
5. Revisar evidências e critérios antes de propor commit ou PR. Esta etapa é parcial.

Sem alterações no banco, API, frontend ou Taiga. Os arquivos novos seguem locais,
sem commit. O documento de continuidade foi inicialmente salvo por engano no worktree
DAD16 e movido para este worktree. A DAD16 permaneceu limpa.

## Retomada da integração PostgreSQL e BE25

O banco local autenticado no PostgreSQL 18.6 contém 1.848 posições na visão da
DAD16, 1.189 declaradas, 22 municípios e chave primária em gold.dim_municipio.
Não havia tabela de população. A pasta DAD17-IBGE-2023 não estava visível ao
iniciar esta sessão. O padrão continua anual. A alternativa exige fonte validada.
A base da branch inclui os dados da Sprint 7. A main da equipe já contém BE99,
BE104 e BE21 em rotas próprias. Não foi localizado contrato implementado da BE22.

### Alternativa de 2023

Foram extraídos os 22 municípios da Portaria PR-870 no DOU de 31/08/2023, seção 1,
páginas 61, 74 e 75, consultado no acervo do TSE. O recorte pr870_2023.csv inclui
ordem e página. O JSON de mesmo nome identifica URL e SHA-256 do recorte criado.
O manifesto local informado para 2023 ainda não estava disponível.
Com --ibge-tcu-2023 e --saida separado, a prévia offline produziu 1.189 valores,
303 em 2023, incluindo Mocajuba 2.954,89 e Belém 574,34. Alternativa desativada
por padrão. O ano de referência permanece 2022, com malha de 30/04/2023.

### Publicação padrão

A carga local em silver foi executada duas vezes em transações independentes.
Tabela populacao_municipal_ibge com 88 chaves, visão v_gasto_educacao_por_habitante
com 1.848 posições, 886 cálculos. A simulação da portaria usou pg_temp e rollback.
As assinaturas de dados coincidiram entre as duas execuções de cada modalidade.
Reprodução a partir da raiz com ambiente Python do projeto

```powershell
$cfg = "../labes-api/.env"
python dados/gastos_educacao/carga_populacao.py --env-file $cfg
python dados/gastos_educacao/carga_populacao.py --env-file $cfg --ibge-tcu-2023
python dados/gastos_educacao/carga_populacao.py --env-file $cfg --publicar-local
```

### API e regressão

A rota GET /gastos-educacao/municipios/{co_municipio}/medidas aceita ano ou
ano_inicio e ano_fim, conta, estágio, medida e co_municipio_comparado opcional.
A rota não aceita ativação da alternativa. A integração foi exercitada com
ASGI e PostgreSQL em todos os 88 pares. Primeira execução com 35 testes DAD17
aprovados. Suíte com 422 aprovados e 1 pulado por falta de DAD03B_PACKAGE_DIR.
As verificações de interface visual são externas ao escopo.

### Estado final desta retomada

Consulte [DAD17_BE25_GASTOS_POR_HABITANTE.md](DAD17_BE25_GASTOS_POR_HABITANTE.md)
e [homologacao_dad17.json](homologacao_dad17.json). Após incluir o teste SQL em
cópias temporárias, foram aprovados 36 testes específicos e 423 da suíte completa,
com 1 omissão da DAD04. Sem commit, push, PR ou atualização do Taiga.

Novos componentes em app/repositories, app/services, app/schemas e app/routes
para medidas_educacao, registrados em app/core/dependencies.py e main.py.
Dados em carga_populacao.py, gastos_por_habitante.py, ibge_populacao e três SQLs
DAD17. Testes adicionais em test_dad17_be25.py e test_dad17_postgres.py.

Próximos passos para a equipe

A revisão final confirmou os nove hashes de fontes_2023.json e a equivalência dos
22 municípios com o recorte do TSE. O registro de homologação contém ambas as
origens. Os dados externos de simulação ficaram fora do banco e da API.

1. Deliberar sobre a exceção PR-870. Até lá, manter o padrão anual.
2. Integrar a BE22 quando o contrato regional estiver disponível. Conferir a
   coexistência das rotas com a main da equipe na revisão do PR.
3. Exercitar troca de medida e persistência dos filtros na interface FE25/FE26.
   A camada de dados e a API local estão prontas para teste com a regra padrão.
