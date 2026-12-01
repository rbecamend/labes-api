# BE18 — Diagnóstico do baseline da suíte geral do Backend

## Identificação da execução

- Projeto recebido: `labes-api-feature-sprint6-dados.zip`.
- Branch indicada pelo pacote: `feature/sprint6-dados`.
- Identificador/commit informado como comentário do ZIP: `433235df793895af940edc8decb63c8cd367562a`.
- Versão Python exigida pelo projeto: `3.12` (`.python-version`; `requires-python >=3.12`).
- Python do ambiente de análise: `3.13.5`.
- Runner: `pytest`, modo assíncrono automático (`asyncio_mode = "auto"`).
- Banco: os testes HTTP usam repositórios substitutos; não foi feita conexão com PostgreSQL de produção.

## Baseline reproduzido antes das correções

Primeira tentativa, sem variáveis do warehouse e sem `asyncpg`: a coleta foi interrompida em seis módulos. Causas do ambiente/configuração de teste:

- `DB_USER`, `DB_PASS`, `DB_HOST` e `DB_NAME` não estavam definidos no processo que importou módulos de `app.core.dependencies`; o `conftest.py` os definia somente em `tests/routes`, tarde demais para um teste de repositório que importa um módulo de rota;
- o pacote `asyncpg`, declarado no `pyproject.toml` e no `uv.lock`, não estava instalado no ambiente da análise.

Correção de configuração incluída: movidos os valores sintéticos para `tests/conftest.py` na raiz, para estarem definidos antes da coleta de qualquer pacote de testes. O `tests/routes/conftest.py` pode permanecer redundante, mas os valores são os mesmos.

Segunda tentativa, com as quatro variáveis preenchidas e módulo `asyncpg` simulado apenas para permitir a criação/importação do engine (sem abrir conexão):

```text
259 passed, 3 failed, 1 skipped
```

As três falhas foram reproduzidas:

1. `tests/routes/test_dad04_conciliacao_oficial.py::test_http_compara_serie_e_oraculo_sintetico_independente` — HTTP 500: `ControlledRepository` não implementava `find_anos_disponiveis` nem aceitava o argumento `rede_ensino` de `find_pares_municipais`, métodos/parâmetros exigidos pelo serviço após BE13. Depois de alinhar a interface, o oráculo independente também precisou passar a comparar os campos adicionais do contrato (município histórico, registro disponível, alerta de cobertura e composições escolar/municipal).
2. `tests/routes/test_dad04_conciliacao_oficial.py::test_http_preserva_ano_sem_observacao_e_sem_pares_validos` — mesma causa raiz do item 1. São dois cenários bloqueados por uma única lacuna de atualização do mock/oráculo DAD04, não dois defeitos distintos de produção.
3. `tests/services/test_conectividade_service.py::test_escolas_hover_traz_pibid_e_ideb` — expectativa do teste divergia da formatação atual: esperava inteiro `7`, mas o serviço formata `bolsistas` como string (`"7"`) para `customdata`/hover do Plotly. O método do repositório declara `int | None`; o serviço converte intencionalmente para texto de apresentação. O teste equivalente de Infraestrutura verifica a mesma convenção textual.

## Correções isoladas aplicadas

### DAD04 — fixture de teste desatualizada

Arquivo: `tests/routes/test_dad04_conciliacao_oficial.py`.

Foram atualizados o `ControlledRepository` e o oráculo independente DAD04 para o contrato atual da BE13: `find_anos_disponiveis(ano_inicio, ano_fim)`, argumento opcional `rede_ensino` em `find_pares_municipais` e os novos campos de resposta. O fake retorna os anos de teste que representam os anos disponíveis no banco, limitados ao intervalo solicitado. O oráculo calcula os campos adicionais diretamente dos registros sintéticos, sem chamar funções de produção.

Impacto: somente os testes sintéticos DAD04; nenhum método de produção, rota, schema ou regra de negócio foi alterado.

### Conectividade — asserção de apresentação incompatível

Arquivo: `tests/services/test_conectividade_service.py`.

A expectativa passou de `7` (inteiro) para `"7"` (string), pois o serviço converte deliberadamente a contagem em texto antes de incluí-la no hover do Plotly. A convenção já é usada no teste equivalente de Infraestrutura.

Impacto: corrige a asserção do teste para refletir o formato de apresentação existente; nenhuma lógica de produção ou contrato HTTP foi alterado.

## Resultado após as correções

Executar novamente a suíte com variáveis de ambiente de teste e dependências instaladas:

```bash
DB_USER=test DB_PASS=test DB_HOST=localhost DB_NAME=test pytest -q
```

No ambiente desta análise, `asyncpg` não pôde ser instalado por indisponibilidade de rede. Para executar a suíte completa, foi injetado um módulo `asyncpg` vazio somente para a fase de import/engine, já que os testes coletados usam dependências substituídas e não abrem conexão ao PostgreSQL. O ambiente também usa Python 3.13.5, enquanto o arquivo `.python-version` fixa Python 3.12. Esse expediente **não substitui** instalação real de dependências nem valida integração PostgreSQL; a execução oficial deve ser repetida com Python 3.12 e `uv sync`.

Resultado após correções, obtido com as mesmas condições de baseline:

```text
262 passed, 1 skipped
```

O único skip é intencional: `tests/routes/test_dad04_conciliacao_oficial.py:373` exige `DAD03B_PACKAGE_DIR` para acessar um pacote de dados restrito que não integra o Git. O skip não é uma falha da aplicação.

## Pendências e encaminhamento

- Reexecutar em ambiente suportado Python 3.12 e com `uv sync`/`asyncpg` instalado de verdade.
- Registrar branch, SHA real de `git rev-parse HEAD`, ambiente e saída do comando na execução oficial da equipe; o ZIP não contém `.git`, portanto o SHA acima é o identificador de origem informado no comentário do arquivo compactado.
- Executar QA12-BACK e confirmar a suíte integrada.
- Nenhuma divergência DAD08/BE13/BE15 ou metodologia foi alterada nesta correção; se QA identificar metadados divergentes, encaminhar à tarefa responsável sem presumir homologação.

## Revisão do diff

As mudanças estão limitadas a três arquivos de configuração/teste (`tests/conftest.py`, `tests/routes/test_dad04_conciliacao_oficial.py`, `tests/services/test_conectividade_service.py`) e este relatório. Não foram alterados `app/`, contratos Pydantic, OpenAPI, rotas, repositórios, serviços ou metodologia.
