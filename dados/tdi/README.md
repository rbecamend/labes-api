# DAD10 · TDI municipal do INEP

## Contrato para o Backend

Consultar `gold.fato_tdi_municipal`. Cada linha corresponde a uma medida publicada, identificada por **co_municipio, ano, localizacao, dependencia e indicador**. O nome exibido vem de `gold.dim_municipio`. O vínculo territorial usa o código IBGE inteiro. Os campos de proveniência permitem voltar ao ZIP, ao XLSX e à linha da aba MUNICIPIO.

~~~sql
SELECT ano, taxa, disponibilidade
FROM gold.fato_tdi_municipal
WHERE co_municipio = 1500107 AND localizacao = 'Total'
  AND dependencia = 'Total' AND indicador = 'FUN_CAT_0'
ORDER BY ano;
~~~

| Ano | Taxa de Abaetetuba (%) | Disponibilidade |
|---|---:|---|
| 2022 | 19,5 | disponivel |
| 2023 | 19,5 | disponivel |
| 2024 | 18,9 | disponivel |
| 2025 | 17,0 | disponivel |

A taxa já vem em percentual (0 a 100). Zero é numérico e tem estado `disponivel`. Uma célula publicada com `--` produz `taxa IS NULL`, estado `sem_taxa_publicada` e `valor_original = '--'`. Um filtro cuja combinação inexiste na planilha retorna zero linhas. A consulta preserva os agregados oficiais Total e Pública. Para variação temporal, fixar os filtros e subtrair os percentuais em pontos percentuais. Os arquivos não contêm denominadores para ponderação.

## Origem e arquitetura

O card DAD10 (Sprint 6, H1, página 5 do backlog de 28/11/2026) estabelece a carga automatizada. A REQ08 (página 3) define o recorte inicial e os filtros. O dicionário, os ZIPs identificados, o recorte conciliado e as amostras da DAD09 servem como referência independente. O catálogo preserva a identificação da edição pela soma SHA-256 dos bytes do ZIP. Os ZIPs permanecem no diretório de entrada, abertos somente para leitura. Conservar essas cópias para reproduzir uma edição. [Publicação do INEP](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-distorcao-idade-serie)

A documentação de arquitetura de labes-api atribui ao squad de Dados a transformação via dbt e ao Backend o consumo Gold. O workspace continha API, UI e testes. A busca local por dbt_project.yml, migrações de dados e branches DAD10 não identificou o checkout do warehouse. A busca de PRs por DAD10 nos remotos da API também retornou vazia. A referência de integração disponível para a API foi equipe/develop, commit ec4e691, do remoto rbecamend/labes-api. O conector confirmou a branch develop. A consulta Git direta ao remoto falhou na conexão HTTPS.

O destino provisório desta revisão é labes-api. A implementação está isolada em dados/tdi, fora do processo FastAPI. A localização do repositório dbt, sua branch de integração e a incorporação pela equipe de Dados permanecem pendentes. O DDL transacional está em modelo.sql. No banco de teste, Silver e Gold reproduzem a separação do SIE.

| Objeto | Granularidade e uso |
|---|---|
| silver.tdi_fonte | Uma linha por ano e SHA-256. Registra origem oficial, nome do ZIP e caminho interno da planilha. |
| silver.tdi_municipal | Uma linha por chave municipal de cinco campos. Armazena taxa decimal sem arredondamento adicional, representação do valor lido, estado, referência à fonte e linha física. |
| silver.tdi_carga_municipal / gold.tdi_carga_municipal | Um instante UTC real por município e exercício, publicado na mesma transação das medidas. A view expõe apenas códigos da dimensão. |
| gold.fato_tdi_municipal | View de consulta sobre Silver, catálogo de proveniência e dimensão municipal. A chave primária Silver e as relações muitos-para-um preservam a unicidade na Gold. |

A lista de indicadores corresponde às 17 colunas da linha 9 do XLSX. Abrange fundamental total, anos iniciais, anos finais, 1º a 9º ano, médio total e 1ª a 4ª série. As localizações admitidas são Total, Urbana e Rural. As dependências são Total, Pública, Federal, Estadual, Municipal e Privada.

## Executar em PostgreSQL

Usar Python 3.12 e PostgreSQL com os esquemas silver e gold e a dimensão gold.dim_municipio (co_municipio com chave única, no_municipio). O papel da carga precisa ler a dimensão, referenciá-la por FK e criar/manter os objetos TDI. O Backend precisa de leitura nas views `gold.fato_tdi_municipal` e `gold.tdi_carga_municipal`, além da dimensão. No diretório desta documentação, em um ambiente virtual:

~~~powershell
python -m pip install -r requirements.txt
$zips = @(2022..2025 | ForEach-Object {
    (Resolve-Path (Join-Path $env:TDI_DIR "TDI_${_}_MUNICIPIOS.zip")).Path
})
python carregar.py @zips --catalogo referencia_dad09.json
~~~

Definir TDI_DIR como a pasta dos originais. Identificar explicitamente o destino com as variáveis PostgreSQL PGHOST, PGPORT, PGDATABASE, PGUSER e a autenticação local, com DATABASE_URL, ou acrescentar `--env-file ARQUIVO` com DB_HOST, DB_PORT, DB_NAME, DB_USER e DB_PASS. Guardar credenciais fora do Git. O pipeline não requer outro worktree.

O padrão seleciona os códigos da dimensão existente. Para recarregar apenas um subconjunto, acrescentar, por exemplo, `--municipios 1500107 1504000`. O pipeline rejeita códigos desconhecidos. Consome apenas as linhas publicadas. Ao repetir a carga, substitui o conjunto das medidas dos municípios **selecionados** e exercícios **informados**, incluindo a remoção de observações que deixaram de constar da edição. Os demais recortes permanecem disponíveis. O catálogo mantém as edições já utilizadas e cada medida aponta para a edição correspondente.

Para novos exercícios, fornecer os ZIPs pelo nome oficial. O catálogo opcional aceita um JSON indexado por exercício, com o atributo zip_sha256. Usando --catalogo, cada ZIP fornecido deve coincidir com o hash esperado. Em todas as execuções o leitor calcula o SHA-256, verifica o CRC e os dois MD5 internos, confere cabeçalho, exercício, código, categorias, duplicidade da chave e domínio das 17 células. Uma quebra de layout requer revisão do leitor. Os números fixos de 2022–2025 pertencem ao teste da DAD09.

A leitura e a validação de todos os insumos precedem a publicação. A criação dos objetos, o registro de proveniência, a substituição das medidas e o registro do instante de carga compartilham uma transação. Após cada COPY, `statement_timestamp()` registra o instante real do banco para os municípios/exercícios selecionados, inclusive combinações sem linhas publicadas. Uma recarga parcial preserva os metadados dos demais recortes. O metadado fica em tabela separada para preservar o conteúdo e os hashes das medidas oficiais. Aplicar apenas o DDL não inventa datas para cargas antigas: executar uma carga efetiva pelo pipeline atualizado antes de disponibilizar a BE16. A API apresenta a data UTC desse instante no formato `AAAA-MM-DD`. Um bloqueio transacional serializa cargas DAD10 concorrentes. O PostgreSQL reforça a unicidade, as chaves estrangeiras e a consistência de taxa, estado e valor original. Um erro aborta o comando e o diagnóstico segue para stderr.

## Carga inicial no Render

O build usa `carga-verificada.json.gz`, o recorte municipal publicado a partir dos quatro ZIPs auditados na DAD09. O pacote preserva os hashes e as linhas de origem dos dados. No primeiro início, o serviço aplica a carga DAD10 caso a TDI ainda esteja vazia. Atualizações em uma base já carregada são feitas pelo pipeline de Dados.

Para reproduzir o pacote com os ZIPs auditados, execute na raiz do repositório:

~~~sh
uv run --no-project --with-requirements dados/tdi/requirements.txt \
  python dados/tdi/carga_render.py preparar dados/tdi/carga-verificada.json.gz \
  --originais /caminho/para/os/zips
~~~

## Reproduzir a validação isolada

~~~powershell
python validar.py $env:TDI_DIR --env-file $env:SIE_ENV_FILE --evidencia validacao_reexecutada.json
~~~

SIE_ENV_FILE aponta para a configuração local do SIE. O validador também aceita DB_* no ambiente. Exige conexão loopback e permissão para criar um banco de teste. Lê os códigos e nomes da dimensão em transação somente leitura e cria um banco novo dad10_validacao_* com sua própria dimensão de teste. Preserva o banco para revisão. As cargas e os ensaios de falha ocorrem somente ali.

A referência referencia_dad09.json traz os quatro hashes dos ZIPs, os 22 códigos, as 12 amostras e um hash por ano derivado dos CSVs normalizados independentes da DAD09. Para confrontar cada medida, o validador ordena por chave os registros lidos da Gold e serializa em JSON UTF-8 compacto os cinco campos da chave, a taxa decimal canônica (ou null), o estado e o valor original canônico (ou --). Rejeita chaves repetidas, diferenças nos hashes, nas contagens ou nas amostras. As três impressões digitais integrais adicionais verificam igualdade de todas as colunas do catálogo, Silver e Gold entre cargas.

| Exercício | Linhas INEP do recorte | Medidas | Numéricas | Zeros incluídos | Marcadores |
|---|---:|---:|---:|---:|---:|
| 2022 | 305 | 5.185 | 3.799 | 88 | 1.386 |
| 2023 | 318 | 5.406 | 3.943 | 120 | 1.463 |
| 2024 | 317 | 5.389 | 3.894 | 121 | 1.495 |
| 2025 | 318 | 5.406 | 3.931 | 143 | 1.475 |
| Total | 1.258 | 21.386 | 15.567 | 472 | 5.819 |

O ensaio local usou o banco **dad10_validacao_da8ff08f377c**, acessado em 127.0.0.1:5432. A segunda carga preservou o conteúdo integral e as 12 amostras SQL. Uma planilha de teste com taxa 101 foi recusada na linha 10. Uma restrição temporária exclusiva do banco de teste provocou SQLSTATE 23514 durante o COPY, após a exclusão no escopo. As três impressões digitais permaneceram iguais após ambos os erros. O arquivo validacao_local.json reúne duas execuções. validar.py gera os totais anuais, as amostras, os hashes das duas cargas e os resultados dos ensaios de falha. Em seguida, no mesmo banco isolado, a revisão executou carregar.py pela CLI com os quatro ZIPs e --catalogo referencia_dad09.json, depois só o ZIP de 2022 com --municipios 1500107 e o mesmo catálogo (289 medidas). Conferiu novamente os três hashes e executou o SELECT de Abaetetuba acima. Os campos cli_com_catalogo, recarga_parcial_preservou_estado, consulta_backend e resultado_backend registram essa segunda etapa e não são produzidos por validar.py. [Resultados locais](validacao_local.json)

## Verificação dos metadados (BE16)

O validador atualizado também confere os 88 instantes das duas cargas integrais, a atualização isolada de Abaetetuba/2022 e a preservação de dados e metadados após falhas de leitura, COPY e escrita do metadado. Os hashes de idempotência das três relações originais continuam verificando somente o conteúdo oficial; os instantes operacionais são verificados separadamente. [Evidência PostgreSQL](../../docs/distorcao-idade-serie/evidencias/be16-carga-metadados.json).
