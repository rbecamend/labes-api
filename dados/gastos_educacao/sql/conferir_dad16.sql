-- PostgreSQL, somente leitura após a publicação. Esperado 21 grupos de 88.
SELECT estagio, conta, count(*) AS posicoes, count(valor_centavos) AS declarados,
       count(*) FILTER (WHERE valor_centavos = 0) AS zeros,
       count(*) FILTER (WHERE estado_fonte = 'estagio_indisponivel') AS sem_estagio,
       count(*) FILTER (WHERE estado_fonte = 'sem_linha') AS sem_linha,
       count(*) FILTER (WHERE estado_fonte = 'anexo_sem_linhas') AS anexo_vazio
FROM silver.v_gasto_educacao_estagios
GROUP BY estagio, conta ORDER BY estagio, conta;

-- Esperado vazio.
SELECT co_municipio, exercicio, conta, estagio, recorte_contabil, count(*)
FROM silver.v_gasto_educacao_estagios
GROUP BY 1,2,3,4,5 HAVING count(*) <> 1 OR bool_or(estado_fonte = 'lote_divergente');

-- Contraprova de valores e percentuais por estágio, sem agregar a execução.
SELECT co_municipio, conta, estagio, valor_centavos, estado_fonte, participacao_pct
FROM silver.v_gasto_educacao_estagios
WHERE exercicio = 2024 AND (co_municipio, conta) IN
    ((1501402,'12.365'), (1500107,'12.367'), (1504604,'12.365'),
     (1504604,'12.366'), (1504604,'12'), (1504604,'12.361'))
ORDER BY 1,2,3;

-- Contraprova por estágio, contando posições sem agregar valores monetários.
SELECT estagio, count(*) AS posicoes, count(valor_centavos) AS declarados,
       count(*) FILTER (WHERE valor_centavos = 0) AS zeros,
       count(*) FILTER (WHERE estado_fonte = 'sem_linha') AS sem_linha,
       count(*) FILTER (WHERE estado_fonte = 'estagio_indisponivel') AS sem_estagio,
       count(*) FILTER (WHERE estado_fonte = 'anexo_sem_linhas') AS anexo_vazio,
       count(*) FILTER (WHERE estado_fonte = 'sem_valor') AS sem_valor,
       count(*) FILTER (WHERE estado_fonte = 'lote_divergente') AS lote_divergente
FROM silver.v_gasto_educacao_estagios
GROUP BY estagio ORDER BY estagio;

SELECT co_municipio, exercicio, estado_fonte, count(*) AS posicoes,
       CASE WHEN count(*) = 1 THEN min(conta) END AS conta,
       CASE WHEN count(*) = 1 THEN min(estagio) END AS estagio
FROM silver.v_gasto_educacao_estagios
WHERE estado_fonte IN ('estagio_indisponivel', 'anexo_sem_linhas')
GROUP BY co_municipio, exercicio, estado_fonte ORDER BY co_municipio, exercicio;

-- Projeção antiga, interseção das tabelas e consistência do denominador.
WITH original AS (
    SELECT * FROM silver.gasto_educacao_dca
), legado AS (
    SELECT co_municipio, exercicio, conta, estagio, recorte_contabil,
           valor_centavos, estado_fonte, url_dca, sha256, capturado_em, data_carga
    FROM silver.v_gasto_educacao_estagios
    WHERE estagio = 'liquidada' AND conta IN ('12','12.361','12.362','12.364')
), diferencas AS (
    (SELECT * FROM original EXCEPT ALL SELECT * FROM legado)
    UNION ALL
    (SELECT * FROM legado EXCEPT ALL SELECT * FROM original)
), sobreposicao AS (
    SELECT 1 FROM original JOIN silver.gasto_educacao_dca_complemento
    USING (co_municipio, exercicio, conta, estagio, recorte_contabil)
), totais AS (
    SELECT v.*, max(valor_centavos) FILTER (WHERE conta = '12')
           OVER (PARTITION BY co_municipio, exercicio, estagio, recorte_contabil) AS total
    FROM silver.v_gasto_educacao_estagios v
)
SELECT (SELECT count(*) FROM original) AS originais,
       (SELECT count(*) FROM diferencas) AS divergencias_legado,
       (SELECT count(*) FROM sobreposicao) AS sobreposicoes,
       count(*) FILTER (WHERE disponivel IS DISTINCT FROM (valor_centavos IS NOT NULL))
           AS divergencias_disponibilidade,
       count(*) FILTER (WHERE participacao_pct IS DISTINCT FROM
           CASE WHEN conta <> '12' AND total > 0 THEN valor_centavos * 100.0 / total END)
           AS divergencias_participacao
FROM totais;

-- Impressões digitais de todos os campos, inclusive timestamps, em UTC.
-- Executar em transação com SET LOCAL TIME ZONE 'UTC'.
WITH linhas AS (
    SELECT 'original' AS estrutura, to_jsonb(t) AS dados FROM silver.gasto_educacao_dca t
    UNION ALL
    SELECT 'complemento', to_jsonb(t) FROM silver.gasto_educacao_dca_complemento t
    UNION ALL
    SELECT 'visao', to_jsonb(t) FROM silver.v_gasto_educacao_estagios t
)
SELECT estrutura, count(*) AS registros,
       count(DISTINCT (dados->>'co_municipio', dados->>'exercicio', dados->>'conta',
                       dados->>'estagio', dados->>'recorte_contabil')) AS chaves,
       encode(sha256(convert_to(string_agg(dados::text, chr(10) ORDER BY
           dados->>'co_municipio' COLLATE "C", dados->>'exercicio' COLLATE "C",
           dados->>'conta' COLLATE "C", dados->>'estagio' COLLATE "C",
           dados->>'recorte_contabil' COLLATE "C"), 'UTF8')), 'hex') AS sha256
FROM linhas GROUP BY estrutura ORDER BY estrutura;
