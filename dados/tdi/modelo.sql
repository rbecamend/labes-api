CREATE TABLE IF NOT EXISTS silver.tdi_fonte (
    ano integer NOT NULL,
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    origem text NOT NULL,
    arquivo text NOT NULL,
    planilha text NOT NULL,
    PRIMARY KEY (ano, sha256)
);

CREATE TABLE IF NOT EXISTS silver.tdi_municipal (
    co_municipio integer NOT NULL REFERENCES gold.dim_municipio(co_municipio),
    ano integer NOT NULL,
    localizacao text NOT NULL CHECK (localizacao IN ('Total', 'Urbana', 'Rural')),
    dependencia text NOT NULL CHECK (dependencia IN ('Total','Pública','Federal','Estadual','Municipal','Privada')),
    indicador text NOT NULL CHECK (indicador ~ '^(FUN(_AI|_AF|_0[1-9])?|MED(_0[1-4])?)_CAT_0$'),
    valor_original text NOT NULL,
    taxa numeric,
    disponibilidade text NOT NULL,
    sha256 text NOT NULL,
    linha integer NOT NULL CHECK (linha >= 10),
    PRIMARY KEY (co_municipio, ano, localizacao, dependencia, indicador),
    FOREIGN KEY (ano, sha256) REFERENCES silver.tdi_fonte(ano, sha256),
    CHECK (
        (disponibilidade = 'sem_taxa_publicada' AND valor_original = '--' AND taxa IS NULL)
        OR (disponibilidade = 'disponivel' AND taxa IS NOT NULL AND taxa BETWEEN 0 AND 100
            AND valor_original ~ '^[0-9]+([.][0-9]+)?$'
            AND taxa = CASE WHEN valor_original <> '--' THEN valor_original::numeric END)
    )
);

CREATE OR REPLACE VIEW gold.fato_tdi_municipal AS
SELECT m.co_municipio, d.no_municipio, m.ano, m.localizacao, m.dependencia,
       m.indicador, m.taxa, m.disponibilidade, m.valor_original, m.sha256,
       f.origem, f.arquivo, f.planilha, m.linha
FROM silver.tdi_municipal m
JOIN silver.tdi_fonte f USING (ano, sha256)
JOIN gold.dim_municipio d USING (co_municipio);

-- Sem backfill: uma carga antiga não recebe uma data inventada pela migração.
CREATE TABLE IF NOT EXISTS silver.tdi_carga_municipal (
    co_municipio integer NOT NULL REFERENCES gold.dim_municipio(co_municipio),
    ano integer NOT NULL,
    carregado_em timestamptz NOT NULL,
    PRIMARY KEY (co_municipio, ano)
);

CREATE OR REPLACE VIEW gold.tdi_carga_municipal AS
SELECT c.co_municipio, c.ano, c.carregado_em
FROM silver.tdi_carga_municipal c
JOIN gold.dim_municipio d USING (co_municipio);
