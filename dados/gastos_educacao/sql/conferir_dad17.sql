-- Executar em leitura. A segunda consulta deve retornar zero linhas.
SELECT exercicio, count(*) AS posicoes, count(valor_centavos) AS declaradas,
       count(DISTINCT co_municipio) FILTER (WHERE estado_populacao='disponivel') AS referencias,
       count(gasto_brl_por_habitante) AS calculaveis
FROM silver.v_gasto_educacao_por_habitante GROUP BY exercicio ORDER BY exercicio;

SELECT co_municipio, exercicio, conta, estagio, recorte_contabil, count(*)
FROM silver.v_gasto_educacao_por_habitante
GROUP BY 1,2,3,4,5 HAVING count(*) <> 1;

SELECT co_municipio, exercicio, valor_centavos / 100.0 AS valor_brl, populacao,
       ano_referencia, data_malha, tipo_referencia, estado_calculo,
       round(gasto_brl_por_habitante, 2) AS apresentado
FROM silver.v_gasto_educacao_por_habitante
WHERE co_municipio IN (1504604,1501402) AND exercicio IN (2023,2024)
  AND conta='12' AND estagio='liquidada'
ORDER BY exercicio,co_municipio;
