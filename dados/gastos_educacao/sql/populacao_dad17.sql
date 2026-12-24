CREATE TABLE IF NOT EXISTS populacao_municipal_ibge (
    co_municipio integer NOT NULL REFERENCES gold.dim_municipio(co_municipio),
    exercicio integer NOT NULL,
    populacao integer,
    unidade text NOT NULL,
    tipo_referencia text NOT NULL CHECK (tipo_referencia IN ('censo','estimativa','ibge_tcu','sem_referencia')),
    ano_referencia integer,
    data_referencia date,
    data_malha date,
    fonte text NOT NULL,
    url text NOT NULL,
    sha256 text NOT NULL CHECK (length(sha256) = 64),
    estado text NOT NULL CHECK (estado IN ('disponivel','sem_referencia_anual_validada','populacao_invalida')),
    PRIMARY KEY (co_municipio, exercicio),
    CHECK (estado <> 'disponivel' OR
           (populacao IS NOT NULL AND populacao > 0 AND unidade = 'pessoas' AND ano_referencia IS NOT NULL)),
    CHECK (tipo_referencia <> 'ibge_tcu' OR
           (exercicio = 2023 AND ano_referencia IS NOT DISTINCT FROM 2022
            AND data_referencia IS NOT DISTINCT FROM DATE '2022-07-31'
            AND data_malha IS NOT DISTINCT FROM DATE '2023-04-30'))
)
