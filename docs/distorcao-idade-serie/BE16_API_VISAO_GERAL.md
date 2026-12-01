# BE16 — API de visão geral da Distorção Idade-Série

Entrega da [BE16 #84](https://tree.taiga.io/project/rebecamendonca-sie-v2/t/84), Sprint 6/H1. Branch `feature/BE16-tdi-overview`, atualizada para `ac665104e4146ba6e148b99721aafa4f86b4895d` de `feature/sprint6-dados`, após os merges DAD09/DAD10 em 30/11/2026. Entrega técnica da visão geral e do catálogo, com contrato OpenAPI, data real de carga e validação no PostgreSQL local. A homologação metodológica continua explicitamente sinalizada na resposta; as atividades próprias de QA e publicação em outros ambientes mantêm seus respectivos escopos.

## Contrato e referências

A implementação aproveita a proposta v0 do frontend em `labes-ui`, referência local `origin/sprint-6`, arquivo `docs/contratos/distorcao-idade-serie.md`. A compatibilidade dos campos compartilhados foi conferida com os DTOs do frontend; isso não representa homologação metodológica por outras equipes. Os nomes públicos de indicadores e estados seguem o frontend; as colunas físicas seguem a DAD10 da [PR #27](https://github.com/rbecamend/labes-api/pull/27), commit `5ee039b1cf62aaaf9cafe3a3ac75024c5c8afd39`, integrada pelo merge `ac66510`. A auditoria DAD09 da [PR #26](https://github.com/rbecamend/labes-api/pull/26), commit `78b19253ccbb6041c11f48c1afe7fe3115c42306`, foi integrada pelo merge `686d2fe`.

A API consulta `gold.fato_tdi_municipal` e `gold.tdi_carga_municipal` e limita municípios pela dimensão `gold.dim_municipio`, usando o código IBGE. Não cria tabelas nem executa o pipeline de Dados. Reutiliza o pool e o semáforo existentes, com uma sessão por consulta.

## Rotas

| Rota | Comportamento |
|---|---|
| `GET /distorcao-idade-serie/filtros` | Retorna municípios, exercícios, dependências, localizações e indicadores presentes na Gold |
| `GET /distorcao-idade-serie/municipios/{co_municipio}` | Retorna a visão geral do município e a proveniência de cada célula publicada |

O catálogo pode ser restringido pelos parâmetros opcionais `co_municipio` e `ano`. Suas listas indicam valores existentes no recorte consultado; o produto cartesiano dessas listas não promete que toda combinação esteja publicada. Células com marcador `--` continuam fazendo parte da disponibilidade da fonte.

Na visão geral:

- `ano`: exercício 2022–2025. Quando omitido, usa o último exercício carregado no recorte global do SIE. Se o município não tiver registro nesse exercício, o resultado preserva `sem_registro`.
- `dependencia`: um valor entre `Total`, `Pública`, `Federal`, `Estadual`, `Municipal` e `Privada`; padrão `Total`.
- `localizacao`: `Total`, `Urbana` ou `Rural`; padrão `Total`.
- `indicadores`: parâmetro repetível, de 1 a 17 chaves distintas. Omitido, retorna os 17. A ordem da resposta segue o catálogo.

O filtro por etapa, subetapa ou série é realizado pela seleção de `indicadores`. Não há recomposição de etapas a partir das séries. A seleção adicional de indicadores na visão geral e os filtros opcionais do catálogo são extensões opcionais à proposta v0, documentadas no contrato v1 sem alterar os campos compartilhados.

Exemplo:

```text
GET /distorcao-idade-serie/municipios/1500107?ano=2022&dependencia=Total&localizacao=Total&indicadores=fundamental_total
```

O envelope é `{ "descricao": "visao_geral_distorcao_idade_serie_municipio", "data": { ... } }`. `data` informa município, filtros aplicados, taxas, fonte e metodologia. O OpenAPI descreve os parâmetros, schemas e erros.

O [recorte OpenAPI da BE16](openapi-be16.json), exportado da aplicação, contém as duas rotas e os 16 schemas referenciados para integração do Frontend e execução de QA. O contrato técnico v1 preserva os nomes e estados da proposta v0.

## Indicadores

| Chave pública | Campo INEP |
|---|---|
| `fundamental_total` | `FUN_CAT_0` |
| `fundamental_anos_iniciais` | `FUN_AI_CAT_0` |
| `fundamental_anos_finais` | `FUN_AF_CAT_0` |
| `fundamental_1_ano` … `fundamental_9_ano` | `FUN_01_CAT_0` … `FUN_09_CAT_0` |
| `medio_total` | `MED_CAT_0` |
| `medio_1_serie` … `medio_4_serie` | `MED_01_CAT_0` … `MED_04_CAT_0` |

O catálogo também expõe rótulo, etapa, nível (`etapa`, `subetapa` ou `serie`), ordem e campo INEP. As 17 correspondências são unívocas.

## Taxas, disponibilidade e proveniência

| Estado público | Taxa | Origem |
|---|---|---|
| `disponivel` | Número entre 0 e 100, inclusive zero | `disponibilidade=disponivel` na DAD10 |
| `nao_informado` | `null` | Célula publicada com `--`, estado físico `sem_taxa_publicada` |
| `sem_registro` | `null` | Nenhuma linha da Gold para o indicador e recorte solicitados |

Não há média entre redes, séries, escolas ou municípios. Total e Pública são selecionados diretamente na Gold. O backend mantém Decimal internamente e serializa a taxa como número JSON, sem arredondamento adicional; o frontend recebe a precisão de apresentação inferida dos valores, com mínimo de uma casa. A precisão numérica efetivamente publicada pelo INEP é preservada nos cenários conciliados.

`valor_original` e `proveniencia` preservam SHA-256 do ZIP, origem, arquivo, planilha e linha. Uma combinação sem registro não recebe proveniência inventada.

`fonte.data_carga` informa a última data UTC de carga do município/ano consultado, no formato `AAAA-MM-DD`; no catálogo considera os filtros opcionais e, sem filtros, a última carga global. A DAD10 registra o instante real do banco em `silver.tdi_carga_municipal`, exposto pela view Gold, na mesma transação das medidas. A recarga parcial atualiza somente os municípios e exercícios selecionados. Não se usa horário de requisição, commit ou arquivo. Para dados antigos sem instrumentação, o campo permanece `null` e a visão geral informa essa condição; uma carga efetiva pelo pipeline atualizado preenche o metadado.

Duplicidades, taxas fora de 0–100, não finitas, estado desconhecido, divergência entre taxa e valor original e proveniência inválida não produzem um resultado aparentemente normal: retornam 503, `source_data_inconsistent`.

## Erros

| HTTP | Resposta |
|---|---|
| 404 | `code=not_found`: município ausente da dimensão/fora do recorte |
| 422 | `detail` para parâmetros rejeitados pelo FastAPI; ou `code=validation_error` para ano não carregado e indicadores repetidos |
| 503 | `code=warehouse_unavailable`: erro de banco/view ausente ou nenhum exercício carregado, inclusive na consulta de filtros |
| 503 | `code=source_data_inconsistent`: inconsistência da fonte |
| 500 | `code=internal_error`: falha inesperada, sem detalhes internos na resposta |

Município conhecido sem linha no recorte retorna 200 com `sem_registro`, e não 404. As duas formas de 422 estão documentadas no OpenAPI. Os handlers das rotas existentes permanecem inalterados.

## Verificação local — 30/11/2026

- **54 testes BE16 aprovados**, incluindo HTTP, SQL em SQLite, schemas, filtros, integração de rotas na aplicação e reconciliação das 12 amostras independentes DAD09. O catálogo sem exercícios carregados retorna 503 em vez de aparentar disponibilidade com listas vazias.
- **PostgreSQL 18.6 no Docker:** as mesmas 12 amostras foram carregadas em uma base temporária exclusiva `be16_validacao_<uuid>`, usando o DDL DAD10 exato. A API consultou a view com sessões `default_transaction_read_only=on`; valores, disponibilidade, proveniência e filtros coincidiram. A base temporária foi removida ao final. [Relatório PostgreSQL](evidencias/be16-postgresql.json).
- **Integração completa no PostgreSQL 18.6:** o pipeline DAD10 do commit `5ee039b` carregou os quatro ZIPs oficiais em outra base temporária exclusiva `be16_integracao_<uuid>`. Os SHA-256 coincidiram com a DAD09. Foram consultados pela aplicação real (`main.app`, com a dependência de repositório direcionada à base de teste) todos os **1.584 recortes** de 22 municípios × 4 anos × 6 dependências × 3 localizações. As **21.386 medidas publicadas**, incluindo **472 zeros** e **5.819 marcadores**, coincidiram com os CSVs independentes DAD09 do commit `78b1925`. Os quatro hashes anuais das respostas HTTP coincidiram com os hashes integrais auditados. As **5.542 células sem registro** preservaram taxa e proveniência nulas. Também passaram 88 catálogos filtrados, catálogo global, ano padrão e casos 404/422. As conexões da API eram somente leitura, o hash integral da Gold permaneceu idêntico e a base temporária foi removida. [Relatório da integração completa](evidencias/be16-integracao-completa.json).
- **Metadados no PostgreSQL:** duas cargas integrais preservaram as medidas e registraram os 88 recortes município/ano com instantes reais. A recarga de Abaetetuba/2022 atualizou somente esse metadado. Falhas de leitura, COPY e escrita do próprio metadado preservaram os dados e instantes anteriores. A base temporária exclusiva foi removida. [Validação transacional](evidencias/be16-carga-metadados.json).
- **Carga no SIE local do Docker:** o pipeline atualizado recarregou os quatro ZIPs oficiais e persistiu os 88 instantes, preservando os checksums das taxas e da infraestrutura existente. A aplicação real consultou novamente todos os **1.584 recortes e 88 catálogos filtrados**, incluindo a data persistida de cada município/ano. As 21.386 medidas, 472 zeros, 5.819 marcadores e 5.542 células sem registro coincidiram com a DAD09, assim como os quatro hashes anuais. As sessões da API eram somente leitura. [Carga local](evidencias/be16-carga-docker-local.json) e [conciliação no SIE local](evidencias/be16-sie-local.json).
- **Suíte completa:** 259 aprovados, 3 falhas preexistentes e 1 teste ignorado. As mesmas três falhas foram reproduzidas isoladamente na base `ac66510`, sem a BE16: duas fixtures DAD04 não implementam `find_anos_disponiveis`, e `test_escolas_hover_traz_pibid_e_ideb` espera `7` enquanto o serviço retorna `"7"`. Não houve nova falha. [Regressão](evidencias/be16-regressao.junit.xml) e [reprodução na base](evidencias/be16-base.junit.xml).
- Compilação Python e `git diff --check` aprovados.

Amostras e DDL de teste em `tests/tdi/` preservam a identificação das referências DAD09/DAD10; o DDL não é aplicado pela API. Os casos sintéticos adicionais dos testes não são apresentados como dados oficiais.

Para repetir os testes:

```bash
python -m pytest tests/tdi -q
```

Para repetir a conciliação PostgreSQL, com o Docker ativo e permissão para criar uma base de teste:

```bash
python tests/tdi/validar_postgresql.py \
  --env-file /caminho/local/para/.env \
  --output /tmp/be16-postgresql.json
```

O validador cria e remove exclusivamente uma base nova de nome aleatório; não carrega dados nem cria objetos no banco SIE existente.

### Repetir a integração completa

Usar a DAD10 em `dados/tdi` e os CSVs da DAD09 em `docs/distorcao-idade-serie/evidencias`, herdados da branch de integração acima, além dos quatro ZIPs do INEP. O ambiente de validação também precisa das dependências de `dados/tdi/requirements.txt` (incluindo `openpyxl`); a API em execução não depende desse leitor de planilhas.

```bash
python tests/tdi/validar_integracao.py \
  --env-file /caminho/local/para/.env \
  --dad10-dir dados/tdi \
  --dad09-dir docs/distorcao-idade-serie/evidencias \
  --zips-dir /caminho/para/zips-oficiais \
  --output /tmp/be16-integracao-completa.json
```

O script exige conexão local, confere os hashes antes da carga, lê a dimensão do SIE em transação somente leitura e cria/remove apenas uma base com nome aleatório. O arquivo de evidências só é escrito após sucesso e remoção dessa base. A validação HTTP mantém o serviço e a injeção de dependências reais; somente o repositório é direcionado ao banco temporário.

Para conferir uma carga já existente no PostgreSQL local, acrescentar `--usar-banco-local` e escolher outro arquivo de saída. Nesse modo o validador não cria bancos, não executa a carga e não altera objetos. A API consulta o banco configurado com sessões somente leitura e compara os mesmos 1.584 recortes e 88 catálogos filtrados com a referência DAD09.

Para iniciar a API local com o mesmo banco configurado, sem copiar credenciais para a branch:

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000 \
  --env-file /caminho/local/para/.env
```

## Integração e escopo concluído

A entrega técnica da BE16 cobre catálogo de disponibilidade, consulta municipal por IBGE, filtros, 17 indicadores oficiais, distinção entre zero/marcador/ausência, proveniência, data real de carga, erros e OpenAPI. A conciliação PostgreSQL verifica todos os recortes publicados; a suíte BE16 valida os casos inválidos e a indisponibilidade da fonte.

Antes de habilitar esta versão em outro ambiente, executar o pipeline DAD10 atualizado com os ZIPs auditados: ele cria a view de metadados e publica dados e instantes em uma transação. O papel da API precisa de leitura nas duas views Gold e na dimensão. A API não executa DDL nem a carga; view ausente produz 503. O merge não carrega automaticamente os outros bancos.

A resposta mantém `metodologia.homologada=false`, sem atribuir homologação ou execução de QA10-BACK a outras pessoas. As rotas temporais pertencem à BE17; a comparação municipal opcional continua condicionada à definição da REQ08. Esses itens não ampliam a entrega de visão geral da BE16.
