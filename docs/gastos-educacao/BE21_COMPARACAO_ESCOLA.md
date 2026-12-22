# BE21 · Comparação dos gastos municipais com os indicadores da escola

[Taiga 115](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/115) · [História 109](https://tree.taiga.io/project/rebecamendonca-sie-v2/us/109) · [Frontend 116](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/116)

## Estado da implementação

O serviço `GastosEscolaService.consultar` compõe a resposta com a série municipal da BE20 e uma fonte de dados injetada. Os testes usam amostras sintéticas para a DCA e o Censo Escolar. A rota HTTP ainda não está registrada. O contrato a seguir é uma proposta para integração com a FE24.

## Consulta proposta

`GET /gastos-educacao/escolas/{co_entidade}/comparacao?ano_inicio=2023&ano_fim=2024&conta=12.361&indicador=infraestrutura`

| Campo | Regra |
| --- | --- |
| co_entidade | Código INEP de oito dígitos. O vínculo escolar determina o município. |
| ano_inicio e ano_fim | De 2022 a 2025, com pelo menos dois exercícios consecutivos no intervalo. |
| conta | `12` para Educação ou `12.361` para Ensino Fundamental. |
| indicador | `infraestrutura`, `acessibilidade` ou `conectividade`. A fonte entrega o índice em escala de 0 a 100. |

## Leitura da resposta

O modelo `GastosEscolaResponse` contém `descricao` e `data`. Em `data` ficam os filtros, o nome da escola, o município, a região imediata, as fontes e os pontos anuais. Cada ponto usa `gasto_municipal.ano` para sincronizar os dois gráficos.

| Campo do ponto | Interpretação |
| --- | --- |
| gasto_municipal | Ponto original da BE20 em reais nominais, incluindo disponibilidade e metadados da DCA. A despesa é municipal. |
| referencia_regional | Média simples em reais dos demais municípios da região com valor válido para a mesma conta e ano. |
| municipios_com_dados | Códigos IBGE incluídos na média regional. |
| indicador_escola_percentual | Índice da escola em percentual. A situação distingue dado disponível, ausência do índice e falta de vínculo. |
| referencia_escolas | Média percentual das demais escolas da rede no município. |

Os valores decimais de gasto, média e índice chegam como strings ou `null`. A participação percentual da BE20 mantém o formato numérico. As referências trazem unidade, quantidade de pares válidos e de elegíveis. Zero declarado entra no cálculo. A média só é arredondada ao final, com duas casas decimais.

Em uma amostra sintética, três municípios vizinhos têm R$ 100,01, R$ 0,00 e um valor ausente. A média é R$ 50,01, com dois pares válidos de três elegíveis. Um valor de R$ 400,00 no município selecionado permanece fora da média. A comparação é descritiva e não permite inferir causalidade ou atribuir despesas à escola.

## Dependências e próximos passos

1. [DAD14](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/113) fornece os vínculos anuais e a elegibilidade das escolas públicas municipais com Ensino Fundamental. Para cada exercício, a fonte deve incluir uma entrada por escola da rede, preservar índices ausentes como `None` e omitir a escola selecionada se o vínculo não for elegível. Mudanças de município exigem recortes separados.
2. [DAD15](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/114) fornece a Região Geográfica Imediata, a versão territorial e os municípios elegíveis por ano. Confirmar a disponibilidade dos valores individuais para o cálculo e a conciliação da média regional. A comparação financeira inicial usa BRL.
3. Implementar o adaptador `FonteComparacao`, registrar a rota com as dependências reais e validar a integração com a FE24. Reutilizar o tratamento de erros da consulta municipal. Uma falha de consulta precisa chegar como erro, inclusive quando a base financeira não reconhece um município da escola.
4. Homologar com a amostra auditada. Confirmar a distinção entre `sem_pares` (nenhum outro elegível), `sem_pares_validos` (todos sem valor) e `lacuna` (cobertura desconhecida). Nenhuma dessas situações produz média zero.

## Verificação local

`python -m pytest -q tests/services/test_be21_gastos_escola.py`
