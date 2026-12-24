-- As duas tabelas temporárias de conferência usam a mesma definição da visão.
WITH base AS (
    SELECT d.*, p.populacao, p.unidade AS unidade_populacao, p.tipo_referencia,
           p.ano_referencia, p.data_referencia, p.data_malha,
           p.fonte AS fonte_populacao, p.url AS url_populacao, p.sha256 AS sha256_populacao,
           CASE
             WHEN p.co_municipio IS NULL THEN 'populacao_ausente'
             WHEN p.estado <> 'disponivel' THEN p.estado
             WHEN p.populacao IS NULL OR p.populacao <= 0 THEN 'populacao_invalida'
             WHEN p.unidade <> 'pessoas' THEN 'unidade_incompativel'
             WHEN p.ano_referencia IS DISTINCT FROM d.exercicio AND NOT
                  (p.tipo_referencia = 'ibge_tcu' AND d.exercicio = 2023 AND p.ano_referencia = 2022
                   AND p.data_referencia = DATE '2022-07-31' AND p.data_malha = DATE '2023-04-30')
                  THEN 'referencia_incompativel'
             ELSE 'disponivel'
           END AS estado_populacao
    FROM silver.v_gasto_educacao_estagios d
    LEFT JOIN populacao_municipal_ibge p USING (co_municipio, exercicio)
)
SELECT base.*,
       CASE WHEN estado_populacao = 'disponivel' AND disponivel
            THEN valor_centavos::numeric(48,26) / (100::numeric * populacao)
       END AS gasto_brl_por_habitante,
       CASE WHEN estado_populacao <> 'disponivel' THEN estado_populacao
            WHEN NOT disponivel OR valor_centavos IS NULL THEN 'despesa_indisponivel'
            ELSE 'disponivel'
       END AS estado_calculo
FROM base
