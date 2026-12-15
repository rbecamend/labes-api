CREATE TABLE IF NOT EXISTS gasto_educacao_dca (
    co_municipio INTEGER NOT NULL,
    exercicio INTEGER NOT NULL,
    conta TEXT NOT NULL CHECK (conta IN ('12', '12.361', '12.362', '12.364')),
    estagio TEXT NOT NULL DEFAULT 'liquidada' CHECK (estagio = 'liquidada'),
    recorte_contabil TEXT NOT NULL DEFAULT 'exceto_intraorcamentarias'
        CHECK (recorte_contabil = 'exceto_intraorcamentarias'),
    valor_centavos BIGINT,
    estado_fonte TEXT NOT NULL,
    url_dca TEXT NOT NULL,
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    capturado_em TIMESTAMP WITH TIME ZONE NOT NULL,
    data_carga TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (co_municipio, exercicio, conta),
    CHECK ((estado_fonte = 'declarado' AND valor_centavos IS NOT NULL)
        OR (estado_fonte IN ('sem_linha', 'sem_valor', 'anexo_sem_linhas')
            AND valor_centavos IS NULL))
)
