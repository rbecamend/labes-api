# DAD09 · Auditoria municipal de Distorção Idade-Série

**Sprint 6 · H1 · revisão local de Dados, 29/11/2026.** As três referências de volume do backlog foram reproduzidas a partir dos quatro XLSX. O recorte histórico coincide por código com a dimensão local consultada pelo usuário nos quatro exercícios. Os três CSVs preliminares coincidem com os resultados locais. Os hashes e totais do JSON coincidem, com quatro diferenças nas coordenadas de rodapé.

## Cobertura e reconciliação

| Exercício | Brasil, registros | Municípios históricos encontrados | Registros do recorte | Medidas | Positivas | Zero | Marcador |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2022 | 65.548 | 22/22 | 305 | 5.185 | 3.711 | 88 | 1.386 |
| 2023 | 65.572 | 22/22 | 318 | 5.406 | 3.823 | 120 | 1.463 |
| 2024 | 65.534 | 22/22 | 317 | 5.389 | 3.773 | 121 | 1.495 |
| 2025 | 65.608 | 22/22 | 318 | 5.406 | 3.788 | 143 | 1.475 |
| **Total** | **262.262** | **22 distintos** | **1.258** | **21.386** | **15.095** | **472** | **5.819** |

Cada registro contribui com 17 medidas inclusive quando contém marcadores. O script relê cada CSV normalizado produzido, recompõe as 17 colunas pela chave e confronta cada valor com a linha do XLSX. A diferença para cada um dos três totais do planejamento é zero. Com 22 municípios, três localizações e seis categorias de dependência, a grade teórica tem 396 chaves por ano. Respectivamente 91, 78, 79 e 78 combinações não têm linha. Os CSVs anuais identificam as chaves presentes.

O recorte usa exclusivamente a coluna municipio de DAD06_Q8B_2022_RESUMO_MUNICIPIOS.csv como lista histórica. O JSON guarda seu SHA-256, as contagens por código e os códigos ausentes em cada exercício.

## Fonte, estrutura e dicionário

O catálogo em evidencias/auditoria.json identifica exercício, ZIP, SHA-256, membro XLSX, aba e cabeçalho original. Cada pacote contém ODS, XLSX e manifesto MD5. O CRC dos membros e os dois MD5 do manifesto passaram nos quatro exercícios. A leitura integral usou XLSX. Os pacotes consultados identificam o exercício e não trazem número de versão identificado. O hash identifica a cópia auditada. [Publicações municipais do INEP](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-distorcao-idade-serie)

Os quatro XLSX têm uma aba MUNICIPIO. As linhas 1–5 identificam órgão e publicação, 6–7 rotulam os campos e etapas, 8 está vazia e 9 traz os nomes técnicos. Os dados começam na linha 10. O rodapé identifica o Censo da Educação Básica do exercício e o INEP. As posições e os nomes técnicos se mantêm. O volume e a disponibilidade das combinações mudam.

| Colunas | Campos na ordem da planilha | Conteúdo |
|---|---|---|
| A–C | NU_ANO_CENSO, NO_REGIAO, SG_UF | Exercício, região e sigla da unidade federativa |
| D–E | CO_MUNICIPIO, NO_MUNICIPIO | Código municipal de sete dígitos e nome publicado |
| F–G | NO_CATEGORIA, NO_DEPENDENCIA | Localização e dependência administrativa |
| H–J | FUN_CAT_0, FUN_AI_CAT_0, FUN_AF_CAT_0 | Fundamental total, anos iniciais e anos finais |
| K–O | FUN_01_CAT_0, FUN_02_CAT_0, FUN_03_CAT_0, FUN_04_CAT_0, FUN_05_CAT_0 | Fundamental do 1º ao 5º ano, respectivamente |
| P–S | FUN_06_CAT_0, FUN_07_CAT_0, FUN_08_CAT_0, FUN_09_CAT_0 | Fundamental do 6º ao 9º ano |
| T–X | MED_CAT_0, MED_01_CAT_0, MED_02_CAT_0, MED_03_CAT_0, MED_04_CAT_0 | Médio total e 1ª a 4ª séries |

Cada linha representa ano × código municipal × localização × dependência. Na tabela longa, o campo da medida completa a chave. A localização admite Total, Urbana e Rural. A dependência admite Total, Pública, Federal, Estadual, Municipal e Privada. O filtro Pública seleciona o agregado oficial das redes públicas, e Total em dependência seleciona o agregado de todas as redes. Total em localização seleciona o agregado geográfico. Somar essas linhas às suas componentes contaria matrículas mais de uma vez.

## Interpretação da taxa e comparação

O INEP expressa em percentual a razão entre as matrículas de estudantes com idade pelo menos dois anos superior à recomendada para a série e o total de matrículas do recorte. Considera-se a idade que o estudante completa no ano do censo. As 17 medidas são percentuais publicados. Os XLSX municipais não fornecem os numeradores e denominadores que permitiriam recompor com exatidão um agregado novo. Uma média simples entre escolas, redes, séries ou municípios atribuiria o mesmo peso a grupos de tamanhos diferentes. Para agregações disponíveis, usar a célula oficial. [INEP, Dicionário de Indicadores Educacionais e fórmulas de cálculo](https://download.inep.gov.br/publicacoes/institucionais/estatisticas_e_indicadores/dicionario_de_indicadores_educacionais_formulas_de_calculo.pdf)

Fixar código, dependência, localização e medida ao comparar anos. Subtrair a taxa inicial da final quando ambas forem numéricas. Em Abaetetuba (1500107), Fundamental total, localização Total e dependência Total, a taxa passou de 19,5% em 2022 a 17,0% em 2025, variação de −2,5 pontos percentuais. Zero é um resultado numérico válido. O texto literal -- indica uma célula publicada sem taxa numérica, sem causa especificada na planilha. A falta de linha indica que a combinação de filtros não consta da edição. Nos dois últimos casos a variação fica indisponível.

## Qualidade e amostras para Backend e QA

Nenhuma chave duplicada ou taxa numérica fora de 0–100 no universo nacional. O confronto de região, UF e nome para cada código encontrou três variações de grafia fora do recorte, nos códigos 2802601 (SE), 3105509 (MG) e 5107800 (MT). As grafias constam no JSON. As UFs e regiões permaneceram consistentes por código. Usar o código para junções temporais e preservar a grafia publicada para rastreabilidade.

Em TDI_2022_MUNICIPIOS.zip, membro TDI_MUNICIPIOS_2022.xlsx, aba MUNICIPIO, os seguintes casos exercitam os três tipos de célula. O JSON contém outras três amostras por exercício em 2023–2025, com filtros e coordenadas.

| Célula | Município | Localização | Dependência | Medida | Valor esperado |
|---|---|---|---|---|---|
| H1938 | 1500107 Abaetetuba | Total | Total | Fundamental total | 19,5% |
| V2030 | 1500602 Altamira | Rural | Total | Médio 2ª série | 0% |
| X1940 | 1500107 Abaetetuba | Rural | Total | Médio 4ª série | -- |

## Aceite e pendências

| Critério do card | Situação | Evidência ou dependência |
|---|---|---|
| Catálogo e edição dos originais | Atendido para as cópias auditadas | Origem, exercício, membro e SHA-256 no JSON |
| Integridade do ZIP e leitura das planilhas | Atendido | CRC, manifesto MD5 e leitura da aba integral no script |
| Dicionário dos 24 campos | Atendido | Tabela acima e cabeçalhos originais no JSON |
| Unidade, chave e metodologia | Atendido | Unicidade nacional e referência oficial acima |
| Cobertura territorial atual | Atendido no ambiente local | 22 códigos em comum por exercício e zero exclusivos em ambos os lados. Ver [evidência territorial](evidencias/conciliacao_territorial.json). |
| Disponibilidade por filtro e medida | Atendido | disponibilidade_ANO.csv contabiliza células por rede, localização, medida e estado. normalizado_ANO.csv permite filtrar também por município |
| Agregados oficiais | Atendido | Categorias preservadas nos CSVs e regra de seleção acima |
| Zero, marcador e ausência de linha | Atendido | Amostras, grade e contagens anuais acima |
| Duplicidades, território, estrutura e limites | Atendido | qualidade, variacoes_territoriais e cabecalho no JSON |
| Reconciliação | Atendido para chaves, medidas, cobertura, totais e hashes | evidencias/confronto_preliminares.json. Quatro diferenças de posição de rodapé descritas abaixo |
| Amostras independentes para a API | Atendido | 12 casos extraídos diretamente das células nos quatro anos |
| Limites de ponderação | Atendido | Denominadores ausentes e regra de uso dos agregados |
| Comparação temporal | Atendido | Filtros fixos, cálculo em p.p. e exemplo 2022–2025 |
| Versionamento e vínculo | Parcial | Publicação pendente. Diff local. H1 consta das páginas 3–4 do planejamento de 28/11. Cadastro e vínculo no Taiga sem confirmação |
| Limitações e homologação | Atendido para revisão local | Homologação pela equipe pendente |

## Confronto dos preliminares

O script scripts/confrontar.py indexa os dois lados, identifica duplicidades e diferenças de conjuntos e compara os valores apenas das chaves comuns e únicas. Os quatro arquivos externos permanecem em C:/Projetos/SIE/insumos/DAD09/preliminares. O SHA-256 de cada insumo e todos os resultados estão em evidencias/confronto_preliminares.json.

| Arquivo | Chaves comuns únicas | Campos comparados | Diferenças de valor |
|---|---:|---:|---:|
| SIE_TDI_2022_2025_recorte_preliminar.csv | 1.258 | 25.160 | 0 |
| SIE_TDI_2022_2025_normalizado.csv | 21.386 | 171.088 | 0 |
| SIE_TDI_2022_2025_cobertura.csv | 1.224 | 6.120 | 0 |
| SIE_TDI_auditoria_2022_2025.json | 6 | 76 | 4 |

Em todos os arquivos houve zero chaves duplicadas em cada lado, zero ausentes e zero extras. No recorte, a chave compreende NU_ANO_CENSO, CO_MUNICIPIO, NO_CATEGORIA (localização) e NO_DEPENDENCIA. Os 20 valores por chave são região, UF, nome e as 17 medidas. No normalizado, CO_INDICADOR_FONTE corresponde a campo e completa a chave. O ano vem do nome do CSV local. Os oito valores são região, UF, município, rótulo da medida, taxa, estado, valor original e nome do XLSX. A comparação decimal aceita diferenças de escala e separador. Zero produz taxa numérica e estado disponivel. O marcador -- produz TAXA_PERCENTUAL vazia, STATUS sem_taxa_publicada e VALOR_ORIGINAL literal --.

A cobertura agrupa municípios por ano, localização, dependência e indicador. A grade completa inclui combinações com contagem zero. Os cinco campos conferidos são municípios esperados, municípios com linha, taxas numéricas, marcadores e municípios sem linha. A ausência de linha é calculada pela diferença entre esperados e presentes após conferir a unicidade das chaves municipais.

No JSON, as seis chaves correspondem a quatro exercícios, resumo e lista de códigos. Um campo composto conta uma comparação de conteúdo integral. A lista de municípios é ordenada pelo código. A ordem das 24 colunas da planilha é significativa. O confronto inclui os SHA-256 dos quatro ZIPs, resultados de CRC e MD5 vinculados às cópias já auditadas, totais nacionais, do Pará e do recorte, estados das medidas e sete totais do resumo. O escopo narrativo e a lista de limitações ficam fora da contagem de campos. Os quatro textos de rodapé coincidem após retirar células vazias. Suas posições numéricas divergem conforme abaixo.

| Chave (exercício) | Posição preliminar | Linha física local no XLSX |
|---|---:|---:|
| 2022 | 65.558 | 65.559 |
| 2023 | 65.582 | 65.583 |
| 2024 | 65.544 | 65.545 |
| 2025 | 65.618 | 65.619 |

O deslocamento é compatível com um índice preliminar de base zero. O arquivo não declara essa convenção. Para localizar a nota na planilha, usar a linha física local. O deslocamento não afeta chaves, taxas ou cobertura.

## Conciliação territorial no ambiente local

O usuário consultou `gold.dim_municipio` no banco local `sie` pelo PowerShell, usando o psql do contêiner `sie-postgres`. A saída registra a consulta em **2026-11-29 02:35:15.264219+00**, com a transação em modo somente leitura e encerramento por `ROLLBACK`. Todas as 22 linhas exibem **2026-07-01 12:53:39.739748+00** em `dt_carga`, data da carga dessas linhas.

A dimensão contém as colunas `co_municipio` (chave primária inteira), `no_municipio` e `dt_carga`. A seleção incluiu a tabela inteira, que possui 22 códigos distintos e nenhuma coluna de atividade. A comparação usou a igualdade de códigos com o recorte municipal auditado em cada exercício.

| Exercício | Códigos do recorte INEP | Códigos da dimensão | Em comum | Exclusivos do INEP | Exclusivos da dimensão |
|---|---:|---:|---:|---:|---:|
| 2022 | 22 | 22 | 22 | 0 | 0 |
| 2023 | 22 | 22 | 22 | 0 | 0 |
| 2024 | 22 | 22 | 22 | 0 | 0 |
| 2025 | 22 | 22 | 22 | 0 | 0 |

O código **1504000** identifica **Limoeiro do Ajuru** nos quatro exercícios do INEP e **Limoeiro do Ajurú** na dimensão. Essa é a única diferença de nome no recorte e não altera a cobertura. A evidência preserva as grafias originais, os 22 códigos em comum e as duas listas de diferenças para cada ano. [Conciliação por exercício](evidencias/conciliacao_territorial.json)

## Reprodução

Na raiz do worktree, definir TDI_DIR (pasta dos quatro ZIPs), DAD06_CSV (caminho do CSV histórico) e DAD09_PRELIMINARES (pasta dos quatro preliminares). Usar o uv do projeto com openpyxl disponível para esta execução. As verificações exigem assertivas Python habilitadas.

~~~powershell
uv run --with openpyxl==3.1.5 python docs/distorcao-idade-serie/scripts/auditar.py "$env:TDI_DIR" "$env:DAD06_CSV"
uv run --with openpyxl==3.1.5 python docs/distorcao-idade-serie/scripts/confrontar.py "$env:DAD09_PRELIMINARES" "$env:TDI_DIR"
~~~

A referência de requisitos foi SIE_V2_Sprint_6_Backlog_Tarefas_e_Correcoes.pdf, páginas 3, 4 e 23. REQ08 prevê os filtros acima, distinção de ausência e zero e variação em p.p. A proposta preliminar anterior traz outra numeração. A consulta ao projeto Taiga ficou indisponível e o export local consultado não confirmou DAD09. A busca de PRs por DAD09 nos três remotos não retornou resultados. O fetch de equipe falhou na resolução de github.com. A base usada foi a referência local equipe/develop em ec4e691.
