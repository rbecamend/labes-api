-- SQLAlchemy text(). Parâmetro estagio nulo seleciona as liquidadas.
SELECT co_municipio, exercicio, conta, estagio, recorte_contabil, valor_centavos,
       participacao_pct, estado_fonte, disponivel, sha256, url_dca, data_carga
FROM silver.v_gasto_educacao_estagios
WHERE co_municipio = :ibge AND exercicio = :ano
  AND estagio = COALESCE(:estagio, 'liquidada')
  AND recorte_contabil = 'exceto_intraorcamentarias'
ORDER BY conta
