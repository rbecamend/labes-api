# DAD08 — Homologação da análise temporal de infraestrutura

**Sprint 6 · revisão documental de 29/11/2026 · homologação pendente.** A visão Escola × Município compara a escola com as demais escolas elegíveis do município histórico. A linha única da visão Município já tem medida definida na entrega da REQ07: a média simples dos índices escolares calculáveis. As duas APIs publicam metodologia provisória.

A [PR #22](https://github.com/rbecamend/labes-api/pull/22), de Flipebgr, integrou a proposta de 14/11 pelo merge `d15090ecbaaea1ddfd6739f5b656c1b2359344a6` de 15/11. Esta revisão usa `feature/SIE-72-sprint5-temporal-infrastructure` em `f27e713c8ba131bbfe82948ef88a57e860edb51e`, com a correção municipal `bdbd14a` e a integração da BE13 pela PR #21. A PR #22 vincula o [card DAD08 #70](https://tree.taiga.io/project/rebecamendonca-sie-v2/t/70) e registra seis pendências. A discussão consultada da PR não contém parecer. O texto vigente e os anexos dos cards #69/#70 não puderam ser consultados diretamente. Os critérios do #70 abaixo provêm da proposta integrada, e a leitura funcional da REQ07 provém da entrega BE15 que cita o PDF.

## 1. Objetivo, perguntas e autoridade da decisão

O critério de aceite da tarefa exige: (a) validar fórmula municipal e efeito da dependência administrativa/rede; (b) definir `NULL`, denominadores zero e amostras `N=0` e `N=1`; (c) apresentar pelo menos três exemplos calculados manualmente; (d) confirmar que a exclusão da escola selecionada ocorre **somente** na visão de referência Escola × Município.

Este documento apresenta **cálculos tecnicamente verificáveis** e uma **proposta explícita de decisão**. As aprovações institucionais e decisões sobre integridade, semântica dos 17 indicadores, redes elegíveis e política de aviso/supressão devem ser registradas pelas equipes responsáveis. A homologação aqui solicitada **não** decorre automaticamente do merge das DADs anteriores ou da existência de implementação na BE13/BE15.

| Fonte | O que fundamenta | Limitação atual |
|---|---|---|
| [DAD01](https://github.com/rbecamend/labes-api/blob/feature/SIE-54-sprint4-infrastructure-composition/docs/analise-temporal-infraestrutura/DAD-01_AUDITORIA_E_HOMOLOGACAO.md) | 2022–2025; inventário e auditoria do recorte, integridade territorial | Parecer anterior **NÃO HOMOLOGADA**; ETL/snapshot sem linhagem integral |
| [DAD02](https://github.com/rbecamend/labes-api/blob/feature/SIE-54-sprint4-infrastructure-composition/docs/analise-temporal-infraestrutura/DAD-02_MATRIZ_COMPARABILIDADE_TEMPORAL.md) | 17 indicadores candidatos e comparabilidade documental anual | Semântica/aplicabilidade do conjunto ainda sujeita a aprovação |
| [DAD05](https://github.com/rbecamend/labes-api/blob/feature/SIE-72-sprint5-temporal-infrastructure/docs/analise-temporal-infraestrutura/DAD-05_CONTRATO_METODOLOGICO.md) | Índice escolar, média aritmética de escolas elegíveis, exclusão do alvo, `N=0/1` | Política de integridade e aviso para comparadora única pendentes |
| [DAD06 complementar — PR #16, mesclada na Sprint 4](https://github.com/rbecamend/labes-api/pull/16) | Recontagem Porto de Moz 2025, Q8B e casos sintéticos | Recontagem real limitada a um agregado, sem exclusão individual; snapshot histórico não identificado |
| [DAD07 — PR #17, mesclada na Sprint 4](https://github.com/rbecamend/labes-api/pull/17) | Histórico da REQ06 V2 e encaminhamento para REQ07 | Comparação múltipla diferida; não é contrato da Sprint 5 |
| [REQ07 #69](https://tree.taiga.io/project/rebecamendonca-sie-v2/us/69) | A seção de cálculo do PDF é identificada na [entrega BE15](BE15_ENTREGA_REQ07.md) de Rebeca Mendonça, 15/11 | Evidência indireta do requisito. Aceite do PO e validação visual ainda sem registro consultável |
| [BE13](BE13_ADAPTACAO_ESCOLA_MUNICIPIO.md) | Amanda Aviz, PR #21, head `0c2a80d` de 13/11, merge de 16/11 | Contrato e testes conferidos na integração |
| [BE15](BE15_ENTREGA_REQ07.md) | Rebeca Mendonça, `bdbd14a` de 15/11, substitui a leitura de `63ce24c` na proposta inicial | Contrato e testes conferidos na integração |

## 2. Unidade, população e domínio dos dados

**Unidade de observação pretendida:** par `(CO_ENTIDADE, NU_ANO_CENSO)` dentro do município histórico `(CO_MUNICIPIO, NU_ANO_CENSO)`. A interpretação pressupõe identificação escolar não nula, unicidade verificada e valores íntegros para cada indicador. Não aceitar duas linhas conflitantes do mesmo par como uma escola normalizada sem diagnóstico.

**Conjunto candidato:** os 17 indicadores especificados em DAD02 e no catálogo de infraestrutura da aplicação. A BE15 usa esse conjunto por padrão quando `indicadores` é omitido; se uma lista é informada, o subconjunto define tanto o índice escolar usado na média quanto o detalhamento por indicador. A seleção definitiva e a equivalência semântica nos quatro anos dependem de aprovação.

Para cada indicador binário: `1` = recurso presente; `0` = recurso ausente (resposta válida); `NULL` = informação ausente e **não** ausência do recurso; outros valores = **inválidos**, não automaticamente `NULL`. Falta de linha escola/ano é diferente de linha com os 17 indicadores `NULL`. Em todos os percentuais, manter contagens inteiras, calcular antes de arredondar e apresentar duas casas decimais na saída.

**Filtro `rede_ensino`:** valores admitidos nos endpoints: `Federal`, `Estadual`, `Municipal`, `Privada`, associados à dimensão `gold.dim_tp_dependencia` por `TP_DEPENDENCIA`; o filtro atua na população anual. Múltiplas redes significam união dos tipos selecionados, não cálculo de média entre redes. Ausência de filtro (incluindo `[]` no código consultado) seleciona todas as redes, sujeito à política de integridade cadastral.

## 3. Fórmulas e semânticas distintas

Seja `j` uma escola, `y` um ano e `i` um indicador. Seja `S` o conjunto de indicadores candidatos.

### 3.1 Índice da escola (BE13)

`n(j,y) = quantidade de indicadores de S com resposta 0 ou 1` e `p(j,y) = quantidade desses indicadores com resposta 1`.

**Índice escolar**: `I(j,y) = 100 × p(j,y) / n(j,y)`, se `n>0` e os controles de integridade permitirem; `I=NULL` se `n=0`. O denominador **não é necessariamente 17**, pois `NULL` não é convertido em zero. Cobertura dos indicadores escolares: `100 × n/17` no conjunto de 17. O alerta funcional de `<60%` é **informativo e restrito à escola**; não exclui índice calculável nem classifica uma cobertura municipal.

### 3.2 Referência municipal da escola selecionada (BE13)

Para escola selecionada `e`, município histórico `m(e,y)` e filtro de redes `r`, defina `P(e,y,r)` como **todas as outras escolas** no mesmo município e ano e nas redes incluídas, **antes de excluir escolas sem índice calculável**. O alvo é excluído explicitamente por `CO_ENTIDADE != e` mesmo quando sua rede seria permitida. `T_pares = |P|`; `P_val = {j em P: I(j,y) calculável}`; `N_pares = |P_val|`.

- **Média de referência**: `R(e,y,r) = soma(I(j,y) para j em P_val) / N_pares`, quando `N_pares>0`; senão `NULL`.
- **Cobertura dos pares**: `100 × N_pares / T_pares` quando `T_pares>0`; senão `NULL`.
- **Diferença**: `Delta(e,y,r) = I(e,y) - R(e,y,r)` em pontos percentuais, se ambos existirem; senão `NULL`.

Cada comparadora válida tem peso igual. **Não** é a proporção de todos os indicadores com `1` acumulados entre escolas. A escola selecionada permanece como **alvo** mesmo se sua rede for diferente da selecionada para as comparadoras. O município usado é o da linha histórica do **respectivo ano**, nunca o município mais recente retroativamente.

### 3.3 Visão territorial municipal (BE15)

Para município `m`, ano `y`, redes `r` e indicador `i`, seja `U(m,y,r)` o conjunto de escolas **distintas** e elegíveis do recorte, sem exclusão de escola-alvo: `T=|U|`. Conte `a1_i` escolas com resposta `1`, `a0_i` com resposta `0`, `V_i=a1_i+a0_i`, `aNULL_i` sem resposta. Em dados íntegros e únicos: `T=V_i+aNULL_i`.

- **Presença percentual do indicador**: `100 × a1_i / V_i` se `V_i>0`; senão `NULL`.
- **Cobertura percentual do indicador**: `100 × V_i / T` se `T>0`; senão `NULL`.
- **Quantidade de escolas do ano:** `T`. Quando `T=0`, devolver `T=0`, contagens zero e **ambos os percentuais `NULL`**.

A linha territorial usa `cobertura_media_percentual`. Para cada escola com ao menos uma resposta válida no subconjunto selecionado, calcula-se o índice da seção 3.1 nesse subconjunto. A média dá peso igual a cada escola calculável, preserva a precisão até a saída e inclui todas as redes solicitadas. Uma escola com todas as respostas nulas permanece em `quantidade_escolas` e `quantidade_escolas_sem_dados`. O denominador da média é `quantidade_escolas_com_informacao`.

Com A = (1, NULL), B = (0, 1) e C = (NULL, NULL), há três elegíveis e duas escolas calculáveis. A linha vale (100 + 50)/2 = **75%**. A presença do primeiro indicador é 1/2 = **50%** e sua cobertura é 2/3 = **66,67%**. Se só houver respostas válidas iguais a zero, a média será 0% (`com_dados`). Se nenhuma escola tiver resposta válida, a média será nula, com `sem_dados` quando houver elegíveis ou `denominador_zero` quando o recorte estiver vazio.

### 3.4 Precisão e estados

Usar frações exatas nos exemplos e arredondar resultados públicos somente ao final, a duas casas. Na BE15, o serviço usa arredondamento a duas casas; o schema valida os percentuais contra as contagens. Diferença escola-referência deve ser calculada **sem arredondar índices intermediários**, para evitar discrepâncias de centésimos.

## 4. Estados de ausência, N=0, N=1 e integridade

| Condição | Resultado matemático | Situação de decisão |
|---|---|---|
| Escola com `n=0` (17 `NULL`) | Índice escolar `NULL`; cobertura escolar 0% | Preservar como sem informação, não como recurso ausente |
| BE13 `T_pares=0` | Cobertura dos pares `NULL`; `N_pares=0`; referência e diferença `NULL` | Exibir motivo “sem comparadoras”, sem inventar 0% |
| BE13 `T_pares>0`, `N_pares=0` | Cobertura dos pares 0%; referência e diferença `NULL` | Diferenciar “nenhuma comparadora” de “comparadoras sem índice” |
| BE13 `N_pares=1` | Média igual ao índice da única comparadora; diferença pode ser calculada | **Aviso/supressão pública pendentes**: DAD05 propõe aviso, ainda sem homologação |
| BE15 `T=0` | Presença `NULL`, cobertura `NULL` por indicador | Retornar ano e `quantidade_escolas=0` conforme implementação consultada |
| BE15 `T>0`, `V_i=0` | Presença `NULL`, cobertura 0% | Não converter “ninguém respondeu” em “ninguém tem o recurso” |
| Valores fora de `0/1/NULL` | **Inválido**, distinto de `NULL` | Necessária regra formal de bloqueio/sinalização |
| Duplicidade contraditória escola/ano | Não há índice/agregado confiável sem resolução | Necessária política de unicidade, conciliação e diagnóstico |
| Código de rede não mapeado | População indeterminada para filtro de rede | Registrar perdas por junção e definir política com Dados/Backend |

**Nota sobre 60%:** com 17 indicadores escolares fixos, cobertura igual a 60% exatamente exigiria 10,2 indicadores válidos, impossível. O teste genérico com 3 de 5 valida a fronteira matemática, mas não é dado real da escola. O limite não deve migrar automaticamente para BE15.

## 5. Exemplos manuais — evidência anexa

Os três exemplos foram construídos e recalculados independentemente, com frações exatas, no documento [EVIDENCIAS_DAD08_EXEMPLOS_MANUAIS.md](evidencias/dad08/EVIDENCIAS_DAD08_EXEMPLOS_MANUAIS.md). Os dados são **fictícios** e **não** resultam de consultas PostgreSQL, testes de API ou carga oficial. O [script de verificação](evidencias/dad08/verificar_exemplos_dad08.py) foi reexecutado com Python 3.12.10 fora da `.venv`, em pasta temporária: **35/35 verificações aritméticas aprovadas**. O JSON gerado reproduziu [o resultado registrado](evidencias/dad08/RESULTADOS_VERIFICACAO_SINTETICA_DAD08.json) após normalizar CRLF para LF no checkout Windows (`SHA-256: 4d4f4668e148701af94280128e6a2761f4c11be4f7049c6b20637ebc53613499`). **Dezessete frações/resultados centrais** e a fronteira de 60% também foram recalculados independentemente nesta revisão.

- **E1 — BE15:** cinco escolas (redes Municipal/Estadual), um indicador com `1/0/NULL`. Todas as redes: presença **66,67%**, cobertura **60,00%**; só Municipal: **50,00%** e **66,67%**; só Estadual: **100,00%** e **50,00%**.
- **E2 — BE13:** alvo Estadual com `12/17=70,59%`, comparadoras Municipal/Estadual, incluindo uma totalmente `NULL`. Sem filtro: referência **66,67%**, diferença **+3,92 pp**, cobertura de pares **75,00%**. Com filtro Municipal: referência **80,00%**, diferença **−9,41 pp**, cobertura de pares **66,67%**; alvo Estadual permanece exibível.
- **E3 — casos-limite:** `T=0,N=0`, `T>0,N=0`, `N=1`, indicador `V=0,T>0` e escola com 17 `NULL`; preservar a diferença entre `NULL` e 0%.

## 6. Registro de decisões e encaminhamentos

Todos os estados abaixo correspondem à conferência de **29/11/2026**. Os nomes identificam autores das fontes. O aceite formal da equipe continua pendente, salvo o princípio da média aritmética para Escola × Município, aprovado pelo professor orientador em 13/10/2026 conforme DAD05 §10.1.

| Decisão e estado | Regra observada, fonte e data | Impacto e decisão exata da equipe | Ajuste de metadados a encaminhar |
|---|---|---|---|
| **D1 · Integridade. Proteções parciais implementadas** | BE13 (Amanda, 13/11) rejeita duplicata do alvo ou do par, mesmo idêntica, e valor inválido. O erro de domínio chega como 500 `internal_error` na rota. BE15 (Rebeca, 15/11) conta uma vez registros idênticos nos indicadores selecionados. Conflito, inclusive NULL × valor, ou valor fora do domínio bloqueia a série com 503 `source_data_inconsistent`. | O mesmo problema pode interromper a consulta com diagnósticos diferentes. Dados e Backend devem decidir deduplicação, unidade de bloqueio (escola, ano, indicador ou série) e tratamento de chaves ausentes ou conflitantes de escola, município e rede. | BE13: distinguir inconsistência da fonte de falha interna. BE15: documentar alcance da verificação por seleção e distinguir o 503 de `warehouse_unavailable`. Ambas: explicitar exclusões e contagens diagnósticas de chaves perdidas. |
| **D2 · População e rede. Filtro verificado, universo pendente** | BE13 e BE15, versões acima. A fixture BE13 associa 1 Federal, 2 Estadual, 3 Municipal e 4 Privada. A consulta resolve o nome pela dimensão de dependência ligada ao registro escolar do ano. Sem filtro entram as redes do recorte. Com filtro entra a união das redes escolhidas. BE13 mantém o alvo e filtra só as outras escolas. BE15 filtra toda a população anual. | Linhas sem código escolar e redes sem correspondência sob filtro podem reduzir o denominador. A fixture não certifica o cadastro histórico. Dados/REQ07 devem confirmar as quatro dependências elegíveis, incluindo Privada, as exclusões por chave e o tratamento de redes desconhecidas por ano. | Ambas: declarar universo, códigos e nomes aceitos, abrangência do filtro e perdas de mapeamento. BE13: identificar a referência pelo município do ano. BE15: distinguir elegíveis, com informação e sem dados. |
| **D3 · Uma comparadora. Cálculo definido, publicação pendente** | DAD05 §10, proposta DAD08 de Flipebgr (14/11), domínio BE13 integrado (16/11) e exemplo E3. Com N=1 a referência é o índice da única comparadora. Com N=0 a referência e a diferença são nulas. | O usuário pode interpretar uma escola como tendência municipal. Dados/PO e UX devem decidir entre exibir com aviso, exibir sem aviso ou suprimir referência e diferença quando N=1. | BE13: manter N e T visíveis e indicar a política de comparadora única. O aviso abaixo de 60% refere-se à cobertura do alvo e não resolve D3. |
| **D4 · Intervalo. Divergência de contrato** | BE13 (Amanda, 13/11) exige fim − início ≥ 2 e lista anos observados na Silver. BE15 (Rebeca, 15/11) exige ao menos dois anos inclusivos e devolve todos os anos do intervalo. Ambas rejeitam 2024–2024. | 2023–2024 recebe 422 na BE13 e é válido na BE15. Um ano sem observações globais desaparece na BE13. REQ07/PO deve confirmar se o mínimo inclusivo também vale na BE13 e se anos totalmente ausentes devem constar nessa série. | BE13: alinhar filtros, OpenAPI e descrição de anos disponíveis à decisão. BE15: manter explícitos extremos inclusivos e preenchimento das lacunas. Uma mudança de validação exigirá implementação própria. |
| **D5 · Linha municipal. Definição funcional identificada e implementada** | Entrega BE15/REQ07 (Rebeca, 15/11) e teste SQL de média simples. A linha é a média anual dos índices escolares calculáveis, sem exclusão de alvo. A dúvida registrada na PR #22 referia-se à versão anterior. | O nome do campo pode levar o consumidor a exibir completude de respostas como infraestrutura. A fórmula da linha está resolvida no contrato. Falta à equipe REQ07/UX e QA registrar o aceite de sua apresentação, inclusive das lacunas. | BE15: identificar a unidade e o denominador da média na descrição de `cobertura_media_percentual`. Reservar `percentual_presentes` e `cobertura_percentual` para o detalhamento de cada indicador. Preservar `formula=media_simples_indices_escolares`. |
| **D6 · 17 candidatos. Catálogo conferido, homologação semântica pendente** | DAD02 §3.1 (dicionários de 2022–2025), DAD06 complementar (Flipebgr, 13/11), catálogo comum na integração de 16/11. BE13 usa os 17. BE15 usa os 17 por padrão ou o subconjunto informado, com pelo menos uma chave. | Alterações de aplicabilidade, preenchimento ou seleção mudam a comparabilidade e o denominador escolar. Dados e responsáveis pela homologação devem decidir, para cada chave e ano, inclusão, restrição ou harmonização, e identificar a versão e a linhagem aceitas. | Ambas: versionar catálogo e anos aplicáveis, descrever pesos iguais e ausência de limiar mínimo para cálculo. BE15: preservar o subconjunto em `filtros.indicadores`. Manter `homologada=false` até parecer datado para a versão. |

## 7. Matriz de aceite da DAD08

| Critério do #70 ou controle de homologação | Evidência conferida na integração | Resultado e limite |
|---|---|---|
| Fórmula municipal e filtro por dependência | BE13 calcula a referência com N índices de pares válidos e cobertura N/T. BE15 calcula a média escolar após filtrar a população. E1, E2 e teste de média 75% (§3.3). | Atendido no contrato e nos cenários controlados. Elegibilidade definitiva em D2. |
| Ausências, denominadores zero, N=0 e N=1 | §4 e E3. BE13 preserva a lacuna do alvo quando o ano existe na Silver (`registro_historico_disponivel=false`). BE15 distingue 0%, ausência de respostas e ausência de escolas. | Regras aritméticas verificadas. Tratamento público de inconsistências e de comparadora única em D1/D3. |
| Pelo menos três exemplos manuais | E1–E3, entradas e frações no anexo da §5, com 35/35 verificações reproduzidas. | Atendido com dados sintéticos. A amostra real DAD06 cobre apenas um estrato. |
| Exclusão da escola apenas da referência Escola × Município | Testes SQL BE13 com e sem rede confirmam `CO_ENTIDADE != alvo`. Na BE15 o teste de união das redes conserva todas as escolas. | Atendido nos cenários controlados, sem conciliação adicional na base real. |
| Intervalo, medida da linha e catálogo | D4–D6, contratos, testes e DAD02. | Intervalo a decidir, linha territorial implementada, catálogo provisório. |
| Homologação formal | BE13 `infraestrutura-v3-provisoria` e BE15 `infraestrutura-municipio-v1-req07-provisoria` declaram `homologada=false`. | Pendente. Registrar decisão, responsável, data, versão e ressalvas no aceite de cada item. |

## 8. Evidências e limites da revisão

- **DAD06** · Na recontagem de Porto de Moz (1505908), água potável, 2025, houve 105 escolas distintas, 53 respostas 1, 49 respostas 0 e 3 nulas. A presença foi 53/102 = 51,96% e a cobertura 102/105 = 97,14%. O agregado sustenta esses denominadores apenas nesse estrato. [Amostra da revisão 2949cb6](https://github.com/rbecamend/labes-api/blob/2949cb6/docs/analise-temporal-infraestrutura/evidencias/dad06/06_amostra_manual_porto_de_moz_2025.md).
- **DAD07** · O registro de Riccardo Cattelan de 11/11/2026 diferiu a comparação múltipla da REQ06. A revisão documental de Filipe Braga de Menezes serve como histórico de escopo. [DAD07 na revisão 25a8aee](https://github.com/rbecamend/labes-api/blob/25a8aee/docs/analise-temporal-infraestrutura/DAD-07_PROPOSTA_METODOLOGICA_PRELIMINAR.md).
- **Implementação** · A comparação usou o [domínio](../../app/domain/infraestrutura.py), o [repositório SQL](../../app/repositories/infraestrutura_repository.py), o [serviço](../../app/services/infraestrutura_service.py), as [rotas](../../app/routes/infraestrutura.py) e os [schemas](../../app/schemas/infraestrutura.py) em `f27e713`. O catálogo do serviço corresponde às 17 chaves da [matriz anual DAD02](DAD-02_MATRIZ_COMPARABILIDADE_TEMPORAL.md).
- **Reexecução em 29/11/2026** · Python 3.12.14 com dependências locais. Passaram 102 testes nos módulos de repositório `test_be13_comparacao_rede_periodo` e `test_be15_visao_temporal_municipio_sql`, de serviço e rota BE07/BE15 e de schema `test_be07_comparacao_infraestrutura`. O script dos exemplos reproduziu 35/35 verificações em pasta temporária, com o SHA-256 registrado na §5. Esta revisão cobre testes isolados e SQLite em memória. Suíte geral, PostgreSQL, conferência visual e aceite formal ficam fora desse resultado.
