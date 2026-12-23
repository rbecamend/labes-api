-- DAD15. Uma linha por município, exercício e conta antes de escolher os pares.
-- O parâmetro $1 contém os códigos IBGE do universo da DAD12.
SELECT co_municipio, exercicio, conta, estagio, recorte_contabil,
       estado_fonte, valor_centavos
FROM silver.gasto_educacao_dca
WHERE co_municipio = ANY($1::integer[])
  AND exercicio BETWEEN 2022 AND 2025
  AND conta IN ('12', '12.361', '12.362', '12.364')
  AND estagio = 'liquidada'
  AND recorte_contabil = 'exceto_intraorcamentarias'
ORDER BY co_municipio, exercicio, conta;
