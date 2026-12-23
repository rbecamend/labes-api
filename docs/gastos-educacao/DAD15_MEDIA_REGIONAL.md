# DAD15 · Referência regional das despesas com Educação

Sprint 7 · Taiga #114 · História #109 · Insumo para BE21 e BE22 · Homologação técnica de 22/12/2026

**Mocajuba em 2024, conta 12.361.** A participação municipal foi 84,60%. Os três outros municípios do SIE na região imediata de Cametá tiveram média de 75,99%. A diferença foi +8,61 pontos percentuais.

Os 22 municípios representam 11 regiões imediatas. Dezessete têm pelo menos um par territorial no SIE. Há 189 médias monetárias e 156 comparações monetárias possíveis entre as 352 chaves. Entre as 264 chaves de subfunções há 121 médias percentuais e 90 comparações em pontos percentuais.

[Municípios e regiões](municipios_regioes_ibge.csv) · [Médias e pares](medias_regionais.csv) · [Cobertura dos grupos](cobertura_regional.csv) · [Auditoria](auditoria_dad15.json)

## Referência territorial

Usamos a [Divisão Regional do Brasil de 2017 do IBGE](https://www.ibge.gov.br/apps/regioes_geograficas/pdfs-extra/O%20recorte%20das%20Regi%C3%B5es%20Geogr%C3%A1ficas%20Imediatas%20e%20Intermedi%C3%A1rias%20de%202017.pdf) como classificação única para os quatro exercícios. O quadro sistemático do Pará confere com as quantidades das 21 regiões imediatas da referência. Os campos de região intermediária e UF são metadados. Microrregião, mesorregião e região de integração não participam do agrupamento.

A referência vigente é a resposta oficial da [API de Localidades do IBGE para o Pará](https://servicodados.ibge.gov.br/api/v1/localidades/estados/15/municipios), recebida em 22/12/2026 como `municipios_pa_ibge.json`. O [arquivo local](../../dados/gastos_educacao/ibge/municipios_pa.json) preserva os 59.973 bytes originais. Seu SHA-256 é `734d69f1c4e123d6fa37df6074c361cc5379c57e6f570627b0804ecf63314b9d`. O [manifesto](../../dados/gastos_educacao/ibge/manifesto.json) registra o recebimento em `obtido_em`. O instante da requisição externa não foi informado e `extraido_api_em` permanece nulo.

**Resultado da revisão final.** Os dois JSONs são iguais após a leitura, inclusive na ordem dos 144 municípios e em todos os campos. Os 22 códigos IBGE do SIE, as 11 regiões imediatas representadas e os pares de cada município coincidem com o mapa anterior. A diferença de hash decorre apenas da formatação. A resposta oficial usa UTF-8 compacto, enquanto a cópia inicial continha espaços e escapes Unicode. Não houve mudança nas regras financeiras ou territoriais.

### Histórico da validação territorial

Na primeira homologação, a rede impediu a consulta direta à API. Em 22/12/2026 obtivemos a [cópia da resposta mantida pelo projeto CoviDATA da SecexSaudeTCU](https://github.com/SecexSaudeTCU/CoviDATA/blob/3229dbf536505d3549048bc921777a0c6ed859d9/covidata/municipios/15.json). O [coletor](https://github.com/SecexSaudeTCU/CoviDATA/blob/3229dbf536505d3549048bc921777a0c6ed859d9/covidata/municipios/ibge.py) grava o JSON retornado por estado. A data da chamada original não é conhecida. O identificador Git do conteúdo foi conferido (`9b0ecdc665167d0b5079cbbea7f564714f0476a1`). Os 144 vínculos de código, nome, região imediata e hierarquia coincidiram com [ibge-localidades-js](https://github.com/eduhds/ibge-localidades-js/blob/bd9646a83001b2814b0944bffd5235a0d6d9fdff/src/data/15.json), [projeto integrador UNIFAP](https://github.com/samirbatista/projeto-integrador-bd-ia-unifap/blob/08d50faaa6d1a34083c7ffe011fa0ca1189b6a0d/data/raw/ibge/municipios_PA.json) e [anuariogsi](https://github.com/jorgyvanlima/anuariogsi/blob/9ab097fdd3ecff12072a1c163871361ca3a80532/data/geo/pa_municipios_ibge.json). São reproduções da mesma fonte.

O campo `validacao_anterior` do manifesto preserva a origem e o SHA-256 da cópia inicial de 70.200 bytes (`419bd57ff49a440d4ff32015114818f00b93a8c8d153ece416b0fe75c309b331`). A serialização do JSON oficial com `json.dumps(dados, ensure_ascii=True).encode("utf-8")` reproduziu exatamente esse hash. A auditoria registra a comparação em `territorial.comparacao_com_referencia_anterior`.

### Controles de integridade

A rotina valida o hash, a UF, a estrutura aninhada `regiao-imediata → regiao-intermediaria → UF`, a unicidade dos códigos e os totais municipais e regionais. Mudanças na divisão exigem revisão da versão e dos controles antes de substituir a referência. O serviço não fornece na resposta uma edição histórica para cada exercício.

O universo vem de [universo.csv](../../dados/gastos_educacao/universo.csv), conferido com `gold.dim_municipio` na leitura PostgreSQL. O identificador é sempre o código IBGE. Todos os 22 códigos foram encontrados, sem duplicidades. O SIE cobre 22 de 144 municípios do Pará (15,28%). O denominador territorial por região inclui os municípios externos ao projeto.

| Código IBGE | Município | Região imediata | SIE/IBGE | Cobertura territorial | Pares possíveis |
|---|---|---|---:|---:|---:|
| 1500206 | Acará | 150001 · Belém | 5/15 | 33,33% | 4 |
| 1500800 | Ananindeua | 150001 · Belém | 5/15 | 33,33% | 4 |
| 1501402 | Belém | 150001 · Belém | 5/15 | 33,33% | 4 |
| 1507102 | São Caetano de Odivelas | 150001 · Belém | 5/15 | 33,33% | 4 |
| 1508001 | Tomé-Açu | 150001 · Belém | 5/15 | 33,33% | 4 |
| 1502103 | Cametá | 150002 · Cametá | 4/4 | 100,00% | 3 |
| 1504000 | Limoeiro do Ajuru | 150002 · Cametá | 4/4 | 100,00% | 3 |
| 1504604 | Mocajuba | 150002 · Cametá | 4/4 | 100,00% | 3 |
| 1505205 | Oeiras do Pará | 150002 · Cametá | 4/4 | 100,00% | 3 |
| 1500107 | Abaetetuba | 150003 · Abaetetuba | 2/4 | 50,00% | 1 |
| 1503309 | Igarapé-Miri | 150003 · Abaetetuba | 2/4 | 50,00% | 1 |
| 1502400 | Castanhal | 150004 · Castanhal | 2/14 | 14,29% | 1 |
| 1502905 | Curuçá | 150004 · Castanhal | 2/14 | 14,29% | 1 |
| 1501709 | Bragança | 150005 · Bragança | 1/6 | 16,67% | 0 |
| 1506203 | Salinópolis | 150006 · Capanema | 1/9 | 11,11% | 0 |
| 1503804 | Jacundá | 150009 · Marabá | 1/13 | 7,69% | 0 |
| 1501204 | Baião | 150011 · Tucuruí | 2/6 | 33,33% | 1 |
| 1508100 | Tucuruí | 150011 · Tucuruí | 2/6 | 33,33% | 1 |
| 1500602 | Altamira | 150018 · Altamira | 1/7 | 14,29% | 0 |
| 1505908 | Porto de Moz | 150019 · Almeirim - Porto de Moz | 1/2 | 50,00% | 0 |
| 1501808 | Breves | 150020 · Breves | 2/10 | 20,00% | 1 |
| 1503101 | Gurupá | 150020 · Breves | 2/10 | 20,00% | 1 |

## Regra financeira e disponibilidade

Os dois modos de leitura utilizam [DAD12 e DAD13](AUDITORIA.md), FINBRA/DCA/Siconfi, Anexo I-E, despesas liquidadas em reais nominais, exceto intraorçamentárias. A [consulta](../../dados/gastos_educacao/sql/media_regional.sql) seleciona apenas 2022–2025, códigos do universo e contas 12 (Educação), 12.361 (Ensino Fundamental), 12.362 (Ensino Médio) e 12.364 (Ensino Superior). O CSV da DAD13 contém somente o recorte auditado. O programa utiliza `valor_brl` e ignora os percentuais publicados, já arredondados.

Para o município A, a referência é formada pelos demais municípios do SIE com o mesmo código de região imediata. O cálculo não utiliza a quantidade de escolas. Cada município contribui uma vez por ano, conta, estágio e recorte. O programa rejeita duplicidades, estados incompatíveis com o valor e códigos sem vínculo. Uma chave financeira ausente continua na grade com `sem_registro`.

- Média monetária em R$ = soma dos valores declarados dos pares / número de pares com valor declarado.
- Participação de cada município em % = 100 × despesa declarada da subfunção / total oficial declarado da função 12, desde que esse total seja positivo.
- Média percentual = soma das participações individuais válidas dos pares / número de pares com participação válida. A razão entre somatórios atribuiria mais peso aos municípios com maior orçamento.
- Diferenças = município menos referência, em reais e em pontos percentuais. O sinal é preservado. Só há diferença quando ambos os termos existem.
- Zero declarado participa da média de valores. Uma subfunção zerada com total positivo participa também da média percentual. Total nulo, zero ou negativo impede o percentual. Para a conta 12, a medida percentual é inaplicável.
- A ausência municipal não suprime a referência regional. Sem pares válidos a média permanece nula. Com um único par o próprio valor desse par é a referência e há aviso de baixa cobertura, mesmo quando ele representa 100% dos pares possíveis.

A implementação usa centavos inteiros, `Decimal` na entrada e `Fraction` nas operações, com arredondamento na apresentação a duas casas e empates afastados de zero. O relatório pode mostrar uma diferença de um centavo ou 0,01 ponto em relação à subtração dos valores já exibidos. Para cálculos adicionais usar os resultados exatos de `calcular`.

## Conferência por exercício e conta

Cada linha corresponde a 22 municípios de referência. Os totais contam referências calculáveis, inclusive quando o alvo não declarou a conta. A comparação exige também o dado municipal. A coluna de declarações refere-se ao valor municipal. O traço indica medida inaplicável.

| Ano | Conta | Declarações | Médias R$ | Sem média R$ | Comparações R$ | Médias % | Sem média % | Comparações em p.p. |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2022 | 12 | 22 | 17 | 5 | 17 | — | — | — |
| 2022 | 12.361 | 22 | 17 | 5 | 17 | 17 | 5 | 17 |
| 2022 | 12.362 | 10 | 11 | 11 | 7 | 11 | 11 | 7 |
| 2022 | 12.364 | 2 | 0 | 22 | 0 | 0 | 22 | 0 |
| 2023 | 12 | 22 | 17 | 5 | 17 | — | — | — |
| 2023 | 12.361 | 22 | 17 | 5 | 17 | 17 | 5 | 17 |
| 2023 | 12.362 | 10 | 12 | 10 | 6 | 12 | 10 | 6 |
| 2023 | 12.364 | 3 | 3 | 19 | 0 | 3 | 19 | 0 |
| 2024 | 12 | 22 | 17 | 5 | 17 | — | — | — |
| 2024 | 12.361 | 22 | 17 | 5 | 17 | 17 | 5 | 17 |
| 2024 | 12.362 | 10 | 12 | 10 | 6 | 12 | 10 | 6 |
| 2024 | 12.364 | 3 | 3 | 19 | 0 | 3 | 19 | 0 |
| 2025 | 12 | 20 | 17 | 5 | 15 | — | — | — |
| 2025 | 12.361 | 20 | 17 | 5 | 15 | 17 | 5 | 15 |
| 2025 | 12.362 | 9 | 12 | 10 | 5 | 12 | 10 | 5 |
| 2025 | 12.364 | 2 | 0 | 22 | 0 | 0 | 22 | 0 |
| Total | Todas | 221 | 189 | 163 | 156 | 121 | 143 | 90 |

Das 163 ausências monetárias, 80 decorrem de região sem outros municípios do SIE e 83 de pares sem valor válido. Para as subfunções são 60 e 83, respectivamente. Há 87 médias em reais e 55 percentuais com par único. As 88 linhas da função 12 ficam fora do denominador de participações.

### Memória de cálculo de Mocajuba · 2024

Região imediata 150002, Cametá. A cobertura territorial é 4/4. Com a retirada de Mocajuba, restam três pares e os três têm ambas as medidas. Os percentuais abaixo têm casas adicionais apenas para conferência.

| Município | IBGE | Função 12 em R$ | 12.361 em R$ | 100 × 12.361 / 12 |
|---|---|---:|---:|---:|
| Cametá | 1502103 | 348.759.179,37 | 304.792.294,84 | 87,3933398371% |
| Limoeiro do Ajuru | 1504000 | 71.187.122,58 | 42.972.377,61 | 60,3653807776% |
| Oeiras do Pará | 1505205 | 112.316.403,59 | 90.090.223,51 | 80,2111006322% |
| Mocajuba (alvo) | 1504604 | 81.320.923,06 | 68.799.916,83 | 84,6029708483% |

1. A soma das despesas dos pares é R$ 437.854.895,96. Dividida por três, resulta em R$ 145.951.631,986666… e exibe **R$ 145.951.631,99**.
2. A média percentual exata parte dos centavos, com `100 × (30479229484/34875917937 + 4297237761/7118712258 + 9009022351/11231640359) / 3`. O resultado 75,9899404156…% exibe **75,99%**.
3. A participação municipal é `100 × 6879991683/8132092306`, exibida como **84,60%**. A diferença de 8,6130304327… pontos é **+8,61 p.p.** A diferença monetária é **−R$ 77.151.715,16**.

### Demais cenários

Em 2025, Acará e Mocajuba têm `anexo_sem_linhas`. Os valores e participações municipais e as diferenças ficam nulos, com as seguintes referências.

| Alvo | Conta 12 · média R$ | 12.361 · média R$ | 12.361 · média % | Pares válidos em 12.361 | 12.362 · média R$ e % | 12.364 |
|---|---:|---:|---:|---|---|---|
| Acará | 442.110.931,70 | 245.803.836,19 | 61,58% | Ananindeua, Belém, São Caetano de Odivelas e Tomé-Açu (4/4) | 14.095.656,64 e 5,13% | Sem pares válidos |
| Mocajuba | 189.891.749,99 | 111.995.761,10 | 61,16% | Cametá, Limoeiro do Ajuru e Oeiras do Pará (3/3) | 2.164.551,62 e 0,67% | Sem pares válidos |

- Cametá em 2025, 12.361, tem dois pares válidos em três (66,67%), com média de 63,83%. A região tem três declarações em quatro municípios do SIE (75%).
- Belém em 2024, 12.362, usa só Tomé-Açu entre os quatro pares, com referência de 8,26%. Castanhal no mesmo ano e conta tem par territorial, mas não há informação válida do par.
- Mocajuba declarou 12.364 em 2024 e nenhum de seus pares declarou a subfunção. Altamira não tem par territorial no SIE em nenhuma conta.
- Não há zeros declarados na carga real. Os casos de zero, total ausente ou negativo, falha HTTP, vínculo ausente e duplicidade foram verificados com dados sintéticos.

## Contrato de leitura para BE21 e BE22

Uma chave financeira é `(co_municipio, ano, conta, estagio, recorte_contabil)`. Em uma consulta anual, filtrar o município e a medida desejada sem remover linhas indisponíveis. Para uma série temporal, ordenar por ano e preservar as lacunas e a lista de pares de cada ano. Os pares válidos podem mudar entre exercícios. A referência representa o recorte do SIE e não necessariamente todos os municípios da região oficial.

O [script de cálculo](../../dados/gastos_educacao/media_regional.py) gera CSVs UTF-8 com BOM, vírgula como delimitador, ponto decimal, campos nulos em branco, booleanos `True` e `False` e listas de códigos IBGE separadas por `|`. Preservar códigos e contas como texto. Ler booleanos de forma explícita. No JSON sugerido, usar listas para códigos, `null` para indisponibilidade e decimais como strings para preservar as casas. A interpretação de lista vazia depende da aplicabilidade da medida.

| Campos de municípios e médias | Conteúdo e denominador |
|---|---|
| `co_municipio`, `no_municipio` | Código IBGE de sete dígitos e nome oficial. |
| `co_regiao_imediata`, `no_regiao_imediata` | Código de agrupamento e nome da região de referência. |
| `co_regiao_intermediaria`, `no_regiao_intermediaria`, `co_uf`, `sg_uf` | Dados descritivos da hierarquia territorial. |
| `quantidade_municipios_regiao_ibge`, `quantidade_municipios_regiao_sie`, `cobertura_territorial` | População municipal oficial, população municipal do SIE e 100 × SIE / IBGE, incluindo o alvo. |
| `pares_possiveis`, `quantidade_pares_possiveis` | Outros códigos da região no SIE e quantidade, sempre excluindo o alvo. |
| `ano`, `conta`, `classificacao`, `estagio`, `recorte_contabil` | Exercício, conta funcional e rótulo da DAD12, estágio e perímetro contábil. |
| `estado_fonte` | declarado, sem_linha, sem_valor, anexo_sem_linhas ou sem_registro. |
| `valor_municipal`, `media_regional_valor`, `diferenca_valor` | Despesa municipal, média dos pares e diferença assinada em reais nominais. |
| `participacao_municipal`, `media_regional_percentual`, `diferenca_pontos_percentuais` | Duas participações em escala 0–100 e diferença em pontos percentuais. |
| `quantidade_pares_validos_*`, `municipios_considerados_*` | Contagem e lista efetivamente usadas para cada medida, sufixos `valor` e `percentual`. |
| `cobertura_financeira_*` | 100 × pares válidos / pares possíveis. Sem par territorial, nula. Com pares mas sem dados, 0%. |
| `disponibilidade_municipal`, `disponibilidade_regional` | Presença de valor monetário do alvo e da média, respectivamente. |
| `estado_percentual_municipal` | disponivel, nao_aplicavel, total_ausente, total_nao_positivo ou o estado de ausência da conta. |
| `estado_regional_*` | completa, parcial, par_unico_baixa_cobertura, sem_pares_territoriais, sem_pares_com_dados_validos ou nao_aplicavel. |
| `comparavel_valor`, `comparavel_percentual` | Existência de ambos os termos de cada diferença. Para a conta 12, a segunda flag é nula. |
| `motivo_indisponibilidade` | Motivos separados por `|`. Os prefixos municipal, valor ou percentual distinguem a origem. A inaplicabilidade da função 12 é informada nos campos de estado. |

O mapa tem 22 linhas. A relação principal contém 352. O resumo regional contém 176 linhas de região × exercício × conta. Em `cobertura_regional.csv`, `municipios` é o tamanho do grupo no SIE. As listas `municipios_com_valor` e `municipios_com_participacao` incluem todos os informantes do grupo, antes de selecionar um alvo. `municipios_validos_*` são os respectivos tamanhos. `cobertura_grupo_*` divide esses tamanhos pelo grupo e multiplica por 100. `medias_*`, `sem_media_*`, `comparacoes_*` e `par_unico_*` contam alvos com média, sem média, comparáveis e com par único. Na auditoria JSON os mesmos contadores são consolidados por exercício e conta. As listas de informantes do grupo não devem substituir a lista de pares do alvo.

### Exemplo de projeção JSON

```json
{
  "co_municipio": "1504604",
  "no_municipio": "Mocajuba",
  "co_regiao_imediata": "150002",
  "no_regiao_imediata": "Cametá",
  "ano": 2024,
  "conta": "12.361",
  "estagio": "liquidada",
  "recorte_contabil": "exceto_intraorcamentarias",
  "valor_municipal": "68799916.83",
  "media_regional_valor": "145951631.99",
  "participacao_municipal": "84.60",
  "media_regional_percentual": "75.99",
  "diferenca_valor": "-77151715.16",
  "diferenca_pontos_percentuais": "8.61",
  "quantidade_pares_possiveis": 3,
  "municipios_considerados_valor": ["1502103", "1504000", "1505205"],
  "municipios_considerados_percentual": ["1502103", "1504000", "1505205"],
  "cobertura_financeira_percentual": "100.00",
  "comparavel_valor": true,
  "comparavel_percentual": true,
  "motivo_indisponibilidade": null
}
```

### Integração com a DAD14

Selecionar a escola pelo INEP e ano na relação da DAD14. Usar o IBGE daquele exercício, a conta 12.361 e o mesmo estágio e recorte para consultar a chave da DAD15. Conferir a flag escolar da dimensão escolhida e a flag financeira da medida. Preservar uma referência regional válida mesmo sem valor do alvo. Calcular a média antes de relacionar as escolas. Não somar valores repetidos por escola, inferir repasses ou estabelecer causalidade.

Uma leitura de conferência da relação local DAD14 preservou as 13.764 observações, 7.587 elegíveis e 7.405 com dado municipal. Dessas, 5.805 têm simultaneamente valor municipal e referência regional de Ensino Fundamental. As outras 1.600 têm valor municipal e não têm par no SIE. As 182 de Acará e Mocajuba em 2025 preservam a referência regional. A DAD15 funciona integralmente sem os arquivos escolares.

## Execução reproduzível

Na raiz do repositório com Python 3.12 ou superior. O cálculo por arquivo usa apenas a biblioteca padrão. A consulta ao banco utiliza as dependências do projeto e o arquivo de ambiente local. Ajustar o caminho do arquivo de ambiente em outros clones.

```powershell
$script = 'dados/gastos_educacao/media_regional.py'
$ref = 'dados/gastos_educacao/ibge'
$matriz = 'docs/gastos-educacao/matriz_finbra_postgresql.csv'
python $script --matriz $matriz --referencia $ref --saida .local/offline
python $script --env-file ../labes-api/.env --conferir-sql --saida .local/pg
python -m pytest -q tests/test_dad15_media_regional.py
python -m pytest -q -rs
```

Para reproduzir os quatro relatórios versionados, executar `python dados/gastos_educacao/media_regional.py --saida docs/gastos-educacao`. Os padrões são a matriz DAD13 e a referência territorial distribuída. Para atualizar apenas em ambiente com rede, gerar uma pasta separada e conferir as alterações de códigos antes de adotar a nova versão.

```powershell
python dados/gastos_educacao/regioes_ibge.py --saida .local/ibge-novo --timeout 30
python $script --referencia .local/ibge-novo --saida .local/revisao
```

O [coletor](../../dados/gastos_educacao/regioes_ibge.py) valida o conteúdo antes da gravação. Em falhas HTTP, timeout ou resposta incompatível, interrompe a atualização. O cálculo não acessa a internet. Usar a referência local validada enquanto a API estiver indisponível.

A leitura PostgreSQL ocorre em transação `REPEATABLE READ READ ONLY`. A [contraprova SQL](../../dados/gastos_educacao/sql/conferir_media_regional.sql) recebe os 22 vínculos em um parâmetro JSON, monta as 352 chaves, calcula a participação de cada município e faz uma junção com os pares excluindo o alvo. A opção `--conferir-sql` verifica dez campos por chave nesse mesmo snapshot. Não é necessária uma view permanente para essa entrega.

## Evidências da execução

- PostgreSQL 18.6 em modo somente leitura. As 352 chaves são únicas. Foram encontradas 221 declarações, 123 contas sem linha e oito contas em anexos vazios. Os 88 pares município/ano de Ensino Fundamental incluem 86 declarações. Os controles de vínculo, duplicidade e consistência da fonte são bloqueantes.
- A [matriz anterior](matriz_finbra_postgresql.csv) foi reproduzida com os quatro ZIPs FINBRA e `conferir_finbra.py`. A amostra DAD12 conferiu as 16 referências e as regras de retificação em SQLite descartável.
- A revisão final reproduziu os três CSVs com a fonte oficial, tanto pela matriz quanto pelo PostgreSQL. Todos permaneceram idênticos byte a byte aos anteriores. A contraprova SQL passou nas 352 chaves. Apenas o bloco territorial mudou na auditoria publicada. O SHA-256 de `medias_regionais.csv` permaneceu `a59c49821ea63e5f1a1a1b8761f06a14b287c2647a61c2ee8ec3ac9b15250c37`.
- [27 testes da DAD15](../../tests/test_dad15_media_regional.py) aprovados. Na suíte desta branch, 308 testes passaram e um teste DAD04 foi pulado por falta do pacote restrito `DAD03B_PACKAGE_DIR`. A DAD14 está em worktree separado e não integra a suíte desta branch.
