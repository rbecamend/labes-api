-- Executar com search_path em silver (ou como TEMP na conferência).
CREATE TABLE IF NOT EXISTS gasto_educacao_dca_complemento (
    co_municipio INTEGER NOT NULL,
    exercicio INTEGER NOT NULL,
    conta TEXT NOT NULL CHECK (conta IN ('12','12.361','12.362','12.364','12.365','12.366','12.367')),
    estagio TEXT NOT NULL CHECK (estagio IN ('empenhada','liquidada','paga')),
    recorte_contabil TEXT NOT NULL CHECK (recorte_contabil = 'exceto_intraorcamentarias'),
    valor_centavos BIGINT,
    estado_fonte TEXT NOT NULL,
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    data_carga TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (co_municipio, exercicio, conta, estagio, recorte_contabil),
    CHECK (estagio <> 'liquidada' OR conta IN ('12.365','12.366','12.367')),
    CHECK ((estado_fonte = 'declarado' AND valor_centavos IS NOT NULL)
        OR (estado_fonte IN ('sem_linha','sem_valor','estagio_indisponivel','anexo_sem_linhas')
            AND valor_centavos IS NULL))
)
