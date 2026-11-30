# DAD11 · Proveniência da infraestrutura e revisão documental

**Sprint 6 · H3 · 29/11/2026 · revisão local.** O planejamento técnico v1.0 de 28/11, página 7, identifica DAD11 como correção condicional P1. A DAD01 v1.1 conserva o parecer **NÃO HOMOLOGADA**. O professor ou a equipe decide a homologação após revisão do escopo e das limitações.

## Fontes e sincronização

A base de trabalho é a integração da equipe em rbecamend/labes-api, feature/SIE-72-sprint5-temporal-infrastructure, commit f27e713c8ba131bbfe82948ef88a57e860edb51e. O usuário confirmou essa revisão remota. A conexão HTTPS do fetch local falhou e a revisão estava disponível no Git local. O levantamento anterior forneceu o inventário, sem arquivo próprio.

| Revisão | Situação na base | Conteúdo incorporado e alcance |
|---|---|---|
| DAD06, docs/DAD06-denominadores-indicadores, 5af47d4, PR #14, merge e1f90df | A base já contém o manifesto, os cinco SQLs, os quatro CSVs Q8B e o ajuste 4e69258 sobre REQ05/BE09. | O manifesto identifica as exportações existentes. [Manifesto Q8B](evidencias/dad06/MANIFESTO_EVIDENCIAS_Q8B.md) |
| DAD06, docs/DAD06-complemento-amostra-manual, 93a8314 e 2949cb6, merge ce1f9b4 na Sprint 4 | Faltavam o complemento aos dois relatórios e os anexos 06/07. | Recuperados os dois relatórios e os dois anexos. A recontagem de Porto de Moz é empírica. A fronteira de 60% e os denominadores extremos usam exemplos sintéticos. [Denominadores](DAD-06_DENOMINADORES_E_AMOSTRA_VALIDACAO.md), [relatório técnico](DAD-06_RELATORIO_TECNICO_FINAL.md), [amostra](evidencias/dad06/06_amostra_manual_porto_de_moz_2025.md), [casos sintéticos](evidencias/dad06/07_casos_sinteticos_fronteira_60_denominadores.md), [PR #16](https://github.com/rbecamend/labes-api/pull/16) |
| DAD07, docs/DAD07-referencia-agregacao-municipios, 82299bd, 0423256 e 25a8aee, merge 6b56a8e na Sprint 4 | Faltava a proposta com o histórico de autoria, decisão funcional e diferimento na REQ06 v2. | Recuperada a versão documental final da PR. A comparação múltipla REQ06/DAD07 e o contrato BE11 permanecem no backlog futuro. As alternativas intermunicipais do apêndice são históricas. [Proposta DAD07](DAD-07_PROPOSTA_METODOLOGICA_PRELIMINAR.md), [PR #17](https://github.com/rbecamend/labes-api/pull/17) |

## Inventário de proveniência

A revisão usa a DAD01 incorporada em 46b774d, em especial suas seções 7, 11 e de encerramento, e a matriz documental anual. A indicação de um destinatário abaixo representa encaminhamento. A atribuição nominal de quem produziu a carga histórica continua em aberto. [DAD01](DAD-01_AUDITORIA_E_HOMOLOGACAO.md), [DAD02](DAD-02_MATRIZ_COMPARABILIDADE_TEMPORAL.md)

| Lacuna e origem da informação | Evidência recuperada | Impacto | Responsável ou encaminhamento e informação necessária |
|---|---|---|---|
| Extração e versões anuais | Em 13/10/2026 o orientador declarou a origem nos microdados do Censo Escolar/INEP e o processamento incremental até silver.infraestrutura_comum. A DAD02 registra referências e hashes de dicionários para 17 campos × 4 anos. | É possível rastrear atributos documentais. A edição concreta dos microdados usada em cada carga continua desconhecida. | Produtor original a identificar. Procurar lista de arquivos, hashes, datas de extração e versão da carga por ano. |
| Transformações e chaves | A DAD01 registra ausência do código original e da documentação de filtros, junções, conversões e regras de NULL. Q1–Q8 reportam unicidade escola/ano no recorte. | A população e os valores Silver não podem ser reproduzidos ponta a ponta. Unicidade observada não demonstra garantia no processo. | Dados deve localizar scripts, mapeamento e controles do produtor. Professor/equipe pode registrar aceite formal do risco residual. |
| Execução e snapshots | No pacote local de acesso controlado, LEIA-ME, relatório v0.9 e 02_EVIDENCIAS_Q5_Q8_SQL.txt preservam resultados e SQL reportado de Q5–Q8. SQL exato de Q1–Q4 ausente. O manifesto DAD06 identifica CSVs, sem log ou snapshot comum. Em 02/11/2026 a amostra 06 reproduziu 53 presentes, 49 ausentes e 3 NULL em 105 observações de água potável em Porto de Moz/2025. | Reproduz um agregado. Continuam sem vínculo demonstrado os snapshots da exportação, da recontagem e da carga inicial. | Solicitar ao executor, se disponíveis, logs, parâmetros, timestamps e identificadores das execuções originais. |
| Semântica e nulos | DAD01 registra 1.249 linhas integralmente nulas e associação com TP_LOCALIZACAO_DIFERENCIADA. DAD02 examinou 68 pares campo/ano. | A causa dos nulos e a comparabilidade operacional afetam denominadores e interpretação. | Dados e orientação devem avaliar regras de aplicabilidade, não resposta e questionários anuais, registrar decisão por indicador ou aceitar a limitação. |
| Seleção territorial | Orientador relacionou o recorte de 22 municípios às bolsas em 13/10. Evidência posterior DAD09, arquivo local evidencias/conciliacao_territorial.json, documenta consulta do usuário em 29/11/2026 às 02:35 UTC à dimensão local, com dt_carga de 01/07/2026. Os 22 códigos coincidiram com o recorte histórico TDI nos quatro anos. | A dimensão identifica o conjunto consultado em novembro. Falta demonstrar como bolsas e datas determinaram a população de infraestrutura em cada ano. | Equipe/produtor deve recuperar a regra de inclusão, vigência das bolsas e lista versionada por exercício. |
| Divergências de território | DAD01 e 03_INVESTIGACAO_DOCUMENTAL_TERRITORIAL.txt reportam quatro escolas com código municipal variável e quatro discordâncias entre código e nome. DAD09 registra separadamente Ajuru/Ajurú no código 1504000. | Mudanças de código podem alterar pares e médias municipais. Grafias afetam exibição. | Equipe precisa decidir fonte histórica prevalente e regra de associação por ano. Manter casos individuais no pacote controlado e nomes originais nas fontes. |

O pacote DAD01 está fora do Git em labes-api/docs/analise-temporal-infraestrutura/evidencias. As referências históricas a esse material requerem acesso ao checkout principal. A DAD02 registra ausência das quatro planilhas dos dicionários no checkout. A DAD07 registra como pendente o link direto do card REQ06. Para decisões históricas, usar a procedência documental indicada na própria DAD07.

## Confronto com DAD08 e contratos

A complementação de 29/11/2026, no worktree labes-api-dad08-s6 na branch docs/DAD08-s6-revisao-metodologica baseada em f27e713, é **proposta em revisão**. Arquivo DAD-08_PROPOSTA_HOMOLOGACAO_METODOLOGIA.md, SHA-256 8477F2096E92A6D99A7210300ADB852C6CD3FEC47A42410DE7E2B4E4FCC2DC6B. O princípio da média aritmética de índices escolares válidos na comparação Escola × Município tem aprovação registrada em DAD05 §10.1, de 13/10. Os estados D1–D6 abaixo usam a implementação de referência da Sprint 5 e a leitura documental dessa proposta. [DAD08 integrada](DAD-08_PROPOSTA_HOMOLOGACAO_METODOLOGIA.md), [BE13](BE13_ADAPTACAO_ESCOLA_MUNICIPIO.md), [BE15](BE15_ENTREGA_REQ07.md)

| Tema | Diferença e impacto | Decisão ou encaminhamento |
|---|---|---|
| Integridade (D1) | BE13 rejeita duplicatas e inválidos com erro de domínio exposto como 500. BE15 consolida duplicatas idênticas na seleção e bloqueia conflito ou inválido com 503 source_data_inconsistent. Diagnóstico e alcance variam. | Dados/Backend devem definir unidade de bloqueio, tratamento de chaves e contagens de perdas. QA deve distinguir inconsistência da indisponibilidade do warehouse. |
| Elegibilidade e rede (D2) | BE13 conserva o alvo e filtra outras escolas no município do ano. BE15 filtra a população inteira. Rede sem mapeamento pode diminuir o denominador. | Dados/REQ07 confirmam dependências elegíveis, inclusão de Privada e tratamento de redes desconhecidas. Backend descreve população, rede e perdas nos metadados. |
| Denominadores e ausências (D3) | Em BE13, com zero pares a cobertura é NULL. Com pares e nenhum índice válido, a cobertura é 0% e a referência é NULL. Um par válido determina a média sozinho. Em BE15, por indicador, presença usa válidos, cobertura usa elegíveis. Com elegíveis e zero válidos, presença é NULL e cobertura é 0%. | Dados/PO/UX decidem aviso ou supressão para um par. BE13 deve tornar visíveis pares totais e válidos. O aviso escolar abaixo de 60% não é corte de elegibilidade municipal. |
| Intervalo (D4) | Na base, 2023–2024 recebe 422 na BE13 e é válido na BE15. BE13 lista anos observados. BE15 representa o intervalo inclusivo. | REQ07/PO confirmam mínimo e anos sem observações. BE13/QA tratam a correção e seus testes em tarefa própria. |
| Linha municipal (D5) | BE15 calcula a média simples dos índices válidos sem excluir alvo. O campo cobertura_media_percentual pode ser confundido com completude das respostas. | BE15/REQ07/UX descrevem unidade, denominador e formula=media_simples_indices_escolares. QA confere lacunas e apresentação. |
| Indicadores (D6) | BE13 usa os 17 candidatos. BE15 admite subconjunto não vazio e usa os 17 por padrão. O subconjunto muda o denominador escolar. | Dados/orientação devem decidir elegibilidade semântica por campo/ano. Backend registra versão do catálogo, pesos iguais e filtros.indicadores. Homologação requer parecer datado. |

## Matriz de aceite da DAD11

| Critério do card H3 | Estado nesta revisão | Evidência ou pendência |
|---|---|---|
| Inventário com origem, impacto e responsabilidade | Atendido | Seis linhas do inventário, com responsáveis documentados ou destinatários propostos. |
| Extração, versões, recorte e snapshots | Parcial | Dicionários, CSVs, recontagem e consulta territorial datados. Produtor e snapshots anuais ainda pendentes. |
| Parecer histórico DAD01 | Atendido | NÃO HOMOLOGADA. Documento histórico em sua versão integrada. |
| Identificação de branches, commits e PRs | Atendido | Quadro de procedência das PRs #14, #16 e #17. |
| Sincronização e preservação histórica | Atendido localmente | Cinco documentos recuperados da árvore ce1f9b4. |
| Proposta, decisão, implementação e homologação | Atendido na documentação | Estados e responsáveis no confronto D1–D6. |
| Escopo da comparação múltipla | Atendido | Diferimento REQ06/DAD07 e BE11 documentado. |
| Divergências e responsáveis | Atendido para revisão local | Encaminhamentos D1–D6 disponíveis à equipe. Deliberações abertas. |
| Integridade de fórmulas, dados e contratos | Atendido | Alterações restritas a Markdown. |
| Relatório e vínculo com a história | Parcial | H3 identificada pelo backlog. Publicação e vínculo no Taiga pendentes. |
| Aceite pela equipe | Pendente | Revisão formal e decisão datada do professor ou equipe. |
