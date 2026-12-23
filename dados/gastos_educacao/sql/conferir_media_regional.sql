-- Validação independente. $1 é o array JSON de 22 vínculos validados em Python.
-- O produto cartesiano garante as chaves mesmo quando falta uma linha de origem.
WITH geo AS (
    SELECT * FROM jsonb_to_recordset($1::jsonb) AS g(co_municipio int, co_regiao_imediata int)
), grade AS (
    SELECT g.*, ano AS exercicio, conta
    FROM geo g CROSS JOIN generate_series(2022, 2025) AS ano
    CROSS JOIN (VALUES ('12'), ('12.361'), ('12.362'), ('12.364')) AS c(conta)
), declaracoes AS (
    SELECT co_municipio, exercicio, conta, valor_centavos
    FROM silver.gasto_educacao_dca
    WHERE estado_fonte = 'declarado' AND estagio = 'liquidada'
      AND recorte_contabil = 'exceto_intraorcamentarias'
), medidas AS (
    SELECT g.*, f.valor_centavos::numeric / 100 AS valor,
           CASE WHEN g.conta <> '12' AND t.valor_centavos > 0
                THEN 100 * f.valor_centavos::numeric(48,26) / t.valor_centavos END AS percentual
    FROM grade g
    LEFT JOIN declaracoes f USING (co_municipio, exercicio, conta)
    LEFT JOIN declaracoes t ON t.co_municipio = g.co_municipio
      AND t.exercicio = g.exercicio AND t.conta = '12'
)
SELECT a.co_municipio, a.exercicio, a.conta,
       round(a.valor, 2) AS valor_municipal,
       round(avg(b.valor), 2) AS media_regional_valor,
       round(a.valor - avg(b.valor), 2) AS diferenca_valor,
       round(a.percentual, 2) AS participacao_municipal,
       round(avg(b.percentual), 2) AS media_regional_percentual,
       round(a.percentual - avg(b.percentual), 2) AS diferenca_pontos_percentuais,
       count(b.valor) AS quantidade_pares_validos_valor,
       CASE WHEN a.conta <> '12' THEN count(b.percentual) END AS quantidade_pares_validos_percentual,
       string_agg(b.co_municipio::text, '|' ORDER BY b.co_municipio)
           FILTER (WHERE b.valor IS NOT NULL) AS municipios_considerados_valor,
       string_agg(b.co_municipio::text, '|' ORDER BY b.co_municipio)
           FILTER (WHERE b.percentual IS NOT NULL) AS municipios_considerados_percentual
FROM medidas a
LEFT JOIN medidas b ON b.co_regiao_imediata = a.co_regiao_imediata
  AND b.exercicio = a.exercicio AND b.conta = a.conta AND b.co_municipio <> a.co_municipio
GROUP BY a.co_municipio, a.exercicio, a.conta, a.valor, a.percentual;
