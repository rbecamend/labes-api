# BE23 — Série de acessibilidade por escola e município

## Endpoint

`GET /acessibilidade/analise-temporal/escolas/{co_entidade}/comparacao-municipio`

## Parâmetros

- `rede_ensino`: opcional e repetível; aceita `Federal`, `Estadual`, `Municipal` e `Privada`. Restringe somente as escolas de referência; a escola consultada permanece como alvo.
- `ano_inicio`: início do intervalo (padrão 2022).
- `ano_fim`: fim do intervalo (padrão 2025). A diferença entre os extremos deve ser de pelo menos dois anos.

## Vínculo histórico escola × município

Os indicadores vêm de `gold.fato_acessibilidade`. Essa fato contém o código INEP e o ano do Censo, mas não contém o município. Para não atribuir retroativamente o município atual a todos os anos, o repositório associa cada observação à `silver.infraestrutura_comum` por `CO_ENTIDADE = co_entidade` e `NU_ANO_CENSO = nu_ano_censo`. O município de referência é o `CO_MUNICIPIO/NO_MUNICIPIO` do registro correspondente àquele ano.

A junção é externa para o histórico da escola selecionada. Se houver observação de acessibilidade, mas não houver vínculo escola/ano na fonte de Infraestrutura, o ponto é devolvido com `situacao = municipio_historico_indisponivel`, sem tentar usar o município atual de `gold.dim_entidade`. Escolas de referência sem vínculo histórico não entram na composição municipal.

## Cálculo

- São consideradas as 15 métricas de acessibilidade existentes em `gold.fato_acessibilidade`.
- Os indicadores de quantidade/tipo (`qt_*` e `tp_aee`) são convertidos em presença quando o valor é maior que zero.
- `NULL` é preservado como ausência de informação e não entra no denominador.
- O índice de cada escola é `100 × indicadores presentes / indicadores válidos`.
- A média municipal é a média aritmética simples dos índices válidos das escolas de referência, com peso igual por escola.
- A escola consultada é excluída do conjunto de referência.
- Os percentuais são arredondados apenas na apresentação.

## Estados e lacunas

A série contém os anos efetivamente encontrados em `gold.fato_acessibilidade` no intervalo. Quando há ano na fonte, mas não há observação da escola selecionada, o ponto é mantido como `escola_sem_dados`. Quando a observação existe sem vínculo histórico de município, o estado é `municipio_historico_indisponivel`.

## Validação pendente

Foram adicionados testes unitários de domínio/serviço e teste SQL de integração com SQLite para a junção histórica e filtro de rede. A validação no warehouse PostgreSQL real ainda é necessária para confirmar a cobertura do vínculo escola/ano entre as duas fontes e a ausência de duplicidades.
