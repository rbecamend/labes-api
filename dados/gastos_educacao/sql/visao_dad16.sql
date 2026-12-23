-- Corpo de silver.v_gasto_educacao_estagios. Não misturar retificações de lotes.
WITH grade AS (
    SELECT co_municipio, exercicio, conta, estagio, recorte_contabil, valor_centavos,
           estado_fonte, sha256, url_dca, capturado_em, data_carga
    FROM gasto_educacao_dca
    UNION ALL
    SELECT c.co_municipio, c.exercicio, c.conta, c.estagio, c.recorte_contabil,
           CASE WHEN c.sha256 = b.sha256 THEN c.valor_centavos END,
           CASE WHEN c.sha256 = b.sha256 THEN c.estado_fonte ELSE 'lote_divergente' END,
           c.sha256, b.url_dca, CASE WHEN c.sha256 = b.sha256 THEN b.capturado_em END, c.data_carga
    FROM gasto_educacao_dca_complemento c
    LEFT JOIN gasto_educacao_dca b
      ON b.co_municipio = c.co_municipio AND b.exercicio = c.exercicio
     AND b.recorte_contabil = c.recorte_contabil AND b.conta = '12' AND b.estagio = 'liquidada'
)
SELECT g.*, g.estado_fonte = 'declarado' AS disponivel,
       CASE WHEN g.conta <> '12' AND t.valor_centavos > 0 AND g.sha256 = t.sha256
            THEN (100.0 * g.valor_centavos) / t.valor_centavos END AS participacao_pct
FROM grade g
LEFT JOIN grade t ON t.co_municipio = g.co_municipio AND t.exercicio = g.exercicio
                 AND t.estagio = g.estagio AND t.recorte_contabil = g.recorte_contabil
                 AND t.conta = '12'
