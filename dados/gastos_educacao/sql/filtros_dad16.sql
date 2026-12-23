-- Uma linha por opção. Manter inclusive opções sem valor.
SELECT conta, estagio, disponivel, estado_fonte
FROM silver.v_gasto_educacao_estagios
WHERE co_municipio = :ibge AND exercicio = :ano
  AND recorte_contabil = 'exceto_intraorcamentarias'
ORDER BY conta, estagio
