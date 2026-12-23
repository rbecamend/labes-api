# DAD16 · #127 · Estágios e subfunções da despesa educacional

A história #110 usa despesas municipais nominais por estágio de execução. A unidade é
município IBGE × exercício × conta × estágio × recorte contábil. Não há atribuição a escolas.
Esta entrega cobre 22 municípios de 2022 a 2025. A conferência dos ZIPs, a recarga em
memória e a [homologação no PostgreSQL 18.6 local](homologacao_postgresql_dad16.json)
foram executadas em 23/12/2026.

## Origem e controle da versão

Foram reutilizados os quatro ZIPs municipais de Despesas por Função do FINBRA/DCA,
Anexo I-E, já utilizados na [DAD13](AUDITORIA.md). O leitor da DAD12 confere o cabeçalho
de `finbra.csv`, extrai o exercício, exige escopo municipal e UF PA e seleciona o
[universo congelado](../../dados/gastos_educacao/universo.csv) pelo código IBGE.
Os nomes dos arquivos e a ordem dos argumentos não definem o ano.

A [matriz](matriz_cobertura_dad16.csv) contém o SHA-256 do ZIP anual e o endereço da
consulta DCA equivalente a cada linha. O [JSON](auditoria_dad16.json) reúne hashes, totais,
estados e cobertura por IBGE, exercício, estágio, conta e estágio × conta. A matriz usa
UTF-8 com BOM e LF. A regra local de Git preserva seu hash no Windows.
O hash identifica a exportação, não uma resposta HTTP. Os quatro hashes conferem com a
[matriz anterior](matriz_finbra_postgresql.csv). As 84 posições de Belém também conferem com
as [capturas Siconfi da DAD12](../../dados/gastos_educacao/amostra/manifesto.json).
O ambiente bloqueou a consulta ao vivo. A evidência vale para esses arquivos e não exclui
retificações posteriores. A carga não necessita de rede nem fabrica uma data de captura.

Para contraprova manual, consultar [Belém](https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2024&no_anexo=DCA-Anexo+I-E&id_ente=1501402),
[Abaetetuba](https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2024&no_anexo=DCA-Anexo+I-E&id_ente=1500107)
ou [Mocajuba](https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=2024&no_anexo=DCA-Anexo+I-E&id_ente=1504604).
Conferir a coluna, o identificador e a conta, prosseguindo até `hasMore=false` se houver paginação.

## Seleção e medidas

- `siconfi-cor_TotalDespesas` no ZIP corresponde a `TotalDespesas` no Siconfi.
  `rotulo` vem da normalização do leitor FINBRA da DAD12. Na API ele deve ser
  `Total Geral da Despesa por Função`. O código e o nome da conta vêm de `Conta`.
- As três colunas exatas são `Despesas Empenhadas`, `Despesas Liquidadas` e `Despesas Pagas`.
  Cada uma gera uma série independente. Inscrições de restos a pagar e a linha global de
  intraorçamentárias ficam fora da seleção. Como contraprova, a soma das funções de dois
  dígitos bateu com `Despesas Exceto Intraorçamentárias` nos 258 blocos com dados.
- A função 12 é obtida diretamente da fonte em cada estágio. Para as subfunções,
  `participacao_pct = 100 × valor_centavos / valor_centavos_da_funcao_12` com total positivo,
  mesma origem, município, exercício, estágio e recorte. Total nulo, zero ou negativo,
  subfunção ausente e a própria conta 12 produzem percentual nulo. Não somar estágios,
  nem supor que a seleção de subfunções esgota a função.
- Valores passam de Decimal para BIGINT em centavos, sem arredondar frações de centavo.
  PostgreSQL calcula a razão em NUMERIC. O CSV apresenta reais e percentual com duas casas,
  usando ROUND_HALF_UP apenas ao apresentar. Para novos cálculos, usar centavos da visão.
- Cobertura é a fração de células com valor declarado, inclusive zero, sobre todas as
  combinações do grupo. Não mede participação na despesa. Cada etapa abaixo tem 88
  pares potenciais por conta.

| Conta | Empenhada | Liquidada | Paga |
|---|---:|---:|---:|
| 12 Educação | 86 | 86 | 86 |
| 12.361 Fundamental | 86 | 86 | 86 |
| 12.362 Médio | 39 | 39 | 38 |
| 12.364 Superior | 10 | 10 | 9 |
| 12.365 Infantil | 86 | 86 | 86 |
| 12.366 Jovens e Adultos | 60 | 60 | 60 |
| 12.367 Especial | 30 | 30 | 30 |
| Declaradas / 616 | 397 | 397 | 395 |
| Cobertura | 64,45% | 64,45% | 64,12% |

| Exercício | Declaradas / 462 | Sem linha | Estágio ausente | Anexo vazio | Cobertura |
|---|---:|---:|---:|---:|---:|
| 2022 | 302 | 159 | 1 | 0 | 65,37% |
| 2023 | 303 | 159 | 0 | 0 | 65,58% |
| 2024 | 308 | 153 | 1 | 0 | 66,67% |
| 2025 | 276 | 144 | 0 | 42 | 59,74% |

### Disponibilidade e comparabilidade

Em 1.848 posições há 1.189 declarações (64,34%), nenhuma com zero explícito,
615 contas sem linha, duas lacunas de estágio e 42 posições com anexo vazio.
Nenhum valor nulo em linha presente, erro de extração ou chave duplicada no lote aceito.

| Estado | Interpretação para o consumidor |
|---|---|
| `declarado` | Valor disponível. Zero tem `disponivel=true` e aparece como `zero_declarado` no CSV. |
| `sem_linha` | Conta sem linha nos três estágios selecionados, em anexo com dados. |
| `estagio_indisponivel` | Coluna ausente no bloco ou conta presente em outro estágio, ausente neste. |
| `sem_valor` | Linha existente com valor em branco. |
| `anexo_sem_linhas` | ZIP válido sem linhas para o par. Acará e Mocajuba em 2025, 21 posições cada. |
| `lote_divergente` | A visão detectou ausência ou mudança do hash de referência. Reconciliar a carga antes de usar. |

Em Cametá/2022 (12.362) e Salinópolis/2024 (12.364) a fonte registra empenho e liquidação
sem linha de pagamento. Restos processados de R$ 327.361,99 e R$ 21.483,52 respectivamente
não são pagamentos. A cobertura de Médio e Superior varia conforme o estágio.
Falha técnica de leitura, consulta ou integridade rejeita o lote com código de saída
não zero. Não se grava uma ausência contábil para representar uma falha técnica.
Tratar erro do serviço separadamente de uma resposta válida sem dados.

## Contraprovas em reais de 2024

| Município | Conta | Empenhada | Liquidada | Paga |
|---|---|---:|---:|---:|
| Belém | 12.365 | 186.271.483,05 | 173.444.031,47 | 173.019.626,45 |
| Abaetetuba | 12.367 | 900.831,78 | 900.831,78 | 900.097,30 |
| Mocajuba | 12.365 | 5.088.757,69 | 5.088.757,69 | 5.088.757,69 |
| Mocajuba | 12.366 | 435.108,50 | 435.108,50 | 435.108,50 |
| Mocajuba | 12 | 81.320.923,06 | 81.320.923,06 | 81.288.311,72 |

As 15 cifras coincidiram com as referências fornecidas. A projeção das quatro contas
liquidadas reproduziu as 352 chaves da DAD13, 221 declarações, 123 sem linha e 8 em
anexos vazios, com zero divergências de valor, estado, percentual, contagem do anexo,
URL ou hash. A consulta da DAD14 continua lendo a mesma tabela.

O script da DAD15 no commit `b3bae15` foi executado separadamente, recebendo somente
essa projeção como `--matriz` e gravando em diretório temporário. Todas as 352 linhas
de `medias_regionais.csv` coincidiram campo a campo. Em Mocajuba/2024, 12.361,
R$ 68.799.916,83 divididos por R$ 81.320.923,06 produzem 84,60%. A média simples das
participações originais de Cametá, Limoeiro do Ajuru e Oeiras do Pará foi 75,99%.
A diferença foi +8,61 p.p. A branch não depende da integração da DAD14 ou DAD15.

## Modelo e publicação

`silver.gasto_educacao_dca` tem chave de três colunas e restrições de estágio e contas.
O repositório da BE104 consultado em `equipe/feature/BE104-serie-municipal-classificacao`
lê a tabela sem filtrar estágio. Ampliar essa tabela diretamente quebraria a unicidade
esperada pela API e pela conferência da DAD13. A solução reaproveita a extração, o
modelo de centavos e a tabela com as 352 linhas legadas.

1. [Complemento](../../dados/gastos_educacao/sql/complemento_dad16.sql) em
   `silver.gasto_educacao_dca_complemento` com 1.496 linhas, chave
   `(co_municipio, exercicio, conta, estagio, recorte_contabil)` e CHECK que impede
   sobreposição com as quatro liquidadas antigas.
2. [Visão](../../dados/gastos_educacao/sql/visao_dad16.sql) em
   `silver.v_gasto_educacao_estagios` com UNION ALL de conjuntos disjuntos. A linha
   12 liquidada fornece URL e instante da captura compartilhada se o hash confere.
   `data_carga` pertence à respectiva carga. A razão usa a função 12 do próprio estágio.
3. [Carga](../../dados/gastos_educacao/carga_estagios.py) em transação única.
   A publicação local bloqueia a tabela original contra escritas concorrentes durante a
   conferência. As linhas anteriores são apenas lidas. UPSERT altera o complemento somente
   para outro hash, depois de validar os ZIPs contra a DAD13 e o banco. Mudanças na
   fonte exigem nova conciliação do lote de referência antes da publicação.
   A segunda passagem deve preservar valores e metadados. Qualquer diferença aborta a transação.

## Reprodução em PowerShell

Executar na raiz do worktree, com Python 3.12+ e dependências da branch instaladas.
Ajustar a pasta dos quatro arquivos originais ou informar os caminhos individualmente.

```powershell
$zips = (Get-ChildItem "$HOME\Downloads\finbra_MUN_DespesasporFuncao*.zip").FullName
$script = "dados/gastos_educacao/estagios.py"
python $script --finbra $zips --saida "$env:TEMP\dad16"
python -m pytest tests/test_dad16_estagios.py -q -rs
python -m pytest -q -rs
```

Sem `--saida`, os relatórios vão para `docs/gastos-educacao`. O modo offline reconstrói
a tabela legada em SQLite em memória após a conferência da DAD13 e executa duas cargas.
Não envia dados ao PostgreSQL. A suíte usa fixtures e evidências versionadas sem os ZIPs.

Com o PostgreSQL local ativo e a carga DAD12 presente, conferir o destino do arquivo de
configuração. A opção `--env-file` aceita somente loopback e realiza a conferência em
tabela e visão temporárias, descartadas ao encerrar a conexão. A segunda chamada abaixo
é opcional e persiste as duas estruturas novas. Executá-la apenas em base local
confirmada depois de aprovar a primeira.

```powershell
$cfg = "../labes-api/.env"
python $script --finbra $zips --env-file $cfg --saida "$env:TEMP\dad16"
# Publicação local explícita, em outro passo
python $script --finbra $zips --env-file $cfg --publicar-local --saida "$env:TEMP\dad16"
```

Após publicar, executar as [consultas de conferência](../../dados/gastos_educacao/sql/conferir_dad16.sql).
Esperam-se 21 grupos de 88 posições e nenhuma chave duplicada ou divergente. Validar
o acesso SELECT do papel de leitura da API. A geração dos arquivos locais é anterior
à transação PostgreSQL. O JSON de auditoria sozinho não atesta publicação.

Para testar a publicação, informe apenas o caminho da configuração no ambiente.
A integração abre uma transação de leitura para cada conferência real. O cenário
controlado altera somente tabelas de `pg_temp` e reverte a transação ao terminar.
Sem `DAD16_ENV_FILE` os três testes de integração são pulados.

```powershell
$env:DAD16_ENV_FILE = (Resolve-Path $cfg).Path
python -m pytest tests/test_dad16_estagios.py tests/test_dad16_postgres.py -q -rs
python -m pytest -q -rs
```

## Contrato para BE22, FE25 e FE26

Usar `silver.v_gasto_educacao_estagios` e preservar as cinco dimensões da chave.
O exemplo abaixo retorna 21 linhas, inclusive contas sem declaração. Em uma série
temporal, trocar o filtro de exercício por um intervalo e manter o estágio fixo.
O campo `participacao_pct` já está em unidades percentuais. Dividir
`valor_centavos` por 100 em decimal para exibir reais.

```sql
SELECT co_municipio, exercicio, conta, estagio, valor_centavos, participacao_pct,
       disponivel, estado_fonte, url_dca, sha256
FROM silver.v_gasto_educacao_estagios
WHERE co_municipio = 1504604 AND exercicio = 2024
  AND recorte_contabil = 'exceto_intraorcamentarias'
  AND estagio IN ('empenhada', 'liquidada', 'paga')
  AND conta IN ('12','12.361','12.362','12.364','12.365','12.366','12.367')
ORDER BY conta, estagio;
```

Para comparar apenas Educação Infantil entre estágios em 2024, selecionar as três
linhas de `12.365`. Para consultar todas as sete contas pagas, usar `estagio = 'paga'`.
Nunca somar as três colunas.

A imagem da API passa a incluir somente o módulo de leitura e seus dois SQLs da DAD16.
O carregador roda fora da imagem. Não há nova rota, mudança de resposta HTTP ou tela.
A [consulta de valores](../../dados/gastos_educacao/sql/consulta_dad16.sql) devolve
sete linhas, com `liquidada` por padrão. Os [filtros](../../dados/gastos_educacao/sql/filtros_dad16.sql)
devolvem as 21 opções, incluindo indisponíveis. Exemplo com AsyncSession já configurada.

```python
from dados.gastos_educacao.consultas_estagios import consulta

chave = {"ibge": 1504604, "ano": 2024}
opcoes = (await session.execute(consulta(filtros=True), chave)).mappings().all()
liquidadas = (await session.execute(consulta(), chave)).mappings().all()
pagas = (await session.execute(consulta(), {**chave, "estagio": "paga"})).mappings().all()
```

Validar o estágio pelo domínio `empenhada`, `liquidada`, `paga`. Manter a conta como
texto e vincular o município por código. Exemplo parcial após apresentação a duas casas.

```json
[
  {"co_municipio":1504604,"exercicio":2024,"conta":"12.365","estagio":"liquidada","valor_centavos":508875769,"participacao_pct":6.26,"estado_fonte":"declarado","disponivel":true},
  {"co_municipio":1504604,"exercicio":2024,"conta":"12.367","estagio":"liquidada","valor_centavos":null,"participacao_pct":null,"estado_fonte":"sem_linha","disponivel":false}
]
```

Exibir a unidade, os motivos e as opções sem valor. Em séries anuais, manter o mesmo
estágio e recorte, sem interpolar lacunas. Não converter um resultado vazio fora do
universo em zero. Uma falha de consulta deve invalidar a seleção anterior.

## Evidências e pendências

Com Python 3.12.14, passaram os 35 testes offline e os três de integração PostgreSQL.
Na suíte completa, 319 passaram, nenhum falhou e um foi pulado. A DAD04 depende do
pacote restrito DAD03B_PACKAGE_DIR.
A segunda geração dos relatórios reproduziu o mesmo JSON e o mesmo SHA-256 do CSV.
Uma leitura independente de finbra.csv, sem importar o extrator, conferiu as 1.848
posições por valor, estado e participação. Uma simulação com somente os três arquivos
da DAD16 copiados pelo Containerfile compilou ambas as consultas com o dialeto asyncpg.
A CLI Docker não estava disponível para o build da imagem. A integração real usou
SQLAlchemy e asyncpg diretamente em `127.0.0.1:5432`. Banco e papel autenticado
conferiram com a configuração local, com permissão SELECT na visão.

### Publicação local e idempotência

A primeira conferência PostgreSQL usou objetos temporários. Depois foram feitas duas
publicações independentes em `silver`, cada uma com sua própria transação e verificação
interna de recarga. As consultas em modo somente leitura registraram o estado anterior
da tabela original e o estado das três estruturas após cada publicação.

| Estrutura | Antes | Primeira | Segunda | Chaves únicas na segunda |
|---|---:|---:|---:|---:|
| `gasto_educacao_dca` | 352 | 352 | 352 | 352 |
| `gasto_educacao_dca_complemento` | inexistente | 1.496 | 1.496 | 1.496 |
| `v_gasto_educacao_estagios` | inexistente | 1.848 | 1.848 | 1.848 |

O [registro da execução](homologacao_postgresql_dad16.json) guarda SHA-256 de todas as
colunas, inclusive datas. A última consulta do roteiro SQL serializa cada linha em
JSONB, ordena pela chave e concatena com LF. Executar em transação com fuso UTC.
Os hashes da primeira e da segunda carga foram idênticos. O da tabela original também
coincidiu com o anterior à criação do complemento. Uma publicação inicial em outra
base pode ter hash diferente devido ao instante de carga.

A consulta SQL independente confirmou 397 empenhadas, 397 liquidadas, 395 pagas,
615 contas sem linha, dois pagamentos indisponíveis e 42 posições de anexos vazios,
em acordo com a contraprova externa informada. Não houve chave duplicada, sobreposição,
divergência de percentual ou diferença de linha original. A integração comparou todas
as posições da visão com o CSV, incluindo centavos, estados, URL, hash e percentual
apresentado. Os 88 pares retornaram 21 filtros cada e sete contas por estágio.

### Compatibilidade

- A BE104 (`c22984b`) foi executada sem alteração em transação de leitura.
  A série e as consultas anuais retornaram 352 linhas cada, com valores iguais aos
  da DAD13. O filtro retornou 86 pares município/ano com dados.
- A DAD15 (`b3bae15`) foi repetida com `--env-file` e `--conferir-sql` contra o banco
  publicado. As 352 linhas coincidiram novamente com o relatório regional homologado.
- Uma cópia temporária recebeu o UPSERT da DAD12 com um novo hash de teste para as
  quatro contas de Mocajuba/2024. As 17 posições complementares ficaram indisponíveis
  por divergência de lote. Após sincronizar a origem do complemento, nenhuma permaneceu
  divergente. A simulação foi revertida. Uma retificação real exige revalidar a matriz
  DAD13 e os ZIPs antes de publicar a DAD16 de novo.

Os três critérios da #127 foram atendidos na camada de dados local. A construção
da imagem e a exposição de rotas ou telas não integram esta homologação.
