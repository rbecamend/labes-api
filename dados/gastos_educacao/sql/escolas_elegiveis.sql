-- DAD14. Consultas independentes, executadas no mesmo snapshot READ ONLY.
-- Os marcadores @ separam as consultas usadas pelo script.
-- @catalogo
SELECT s.schema_name, c.table_name, c.column_name, c.data_type
FROM information_schema.schemata s
LEFT JOIN information_schema.columns c ON c.table_schema = s.schema_name
WHERE s.schema_name NOT IN ('pg_catalog', 'information_schema')
  AND s.schema_name NOT LIKE 'pg_%'
ORDER BY s.schema_name, c.table_name, c.ordinal_position;

-- @financeiro
SELECT co_municipio AS ibge, exercicio, conta, estado_fonte AS estado,
       valor_centavos
FROM silver.gasto_educacao_dca
WHERE exercicio BETWEEN 2022 AND 2025
  AND estagio = 'liquidada' AND recorte_contabil = 'exceto_intraorcamentarias'
ORDER BY exercicio, co_municipio, conta;

-- @escolas
-- O script acrescenta situação e matrículas se as colunas existirem.
-- Mantém órfãos e evita multiplicar escolas por inconsistências na dimensão.
WITH municipios AS (
    SELECT co_municipio, count(*) AS vinculos
    FROM gold.dim_municipio
    GROUP BY co_municipio
)
SELECT i."NU_ANO_CENSO", i."CO_ENTIDADE", i."NO_ENTIDADE",
       i."CO_MUNICIPIO", i."NO_MUNICIPIO", i."TP_DEPENDENCIA", i."TP_LOCALIZACAO",
       coalesce(m.vinculos, 0) AS vinculos,
       i."IN_AGUA_POTAVEL", i."IN_ENERGIA_REDE_PUBLICA", i."IN_ESGOTO_REDE_PUBLICA",
       i."IN_LIXO_SERVICO_COLETA", i."IN_BANHEIRO", i."IN_BANHEIRO_PNE",
       i."IN_BIBLIOTECA", i."IN_SALA_LEITURA", i."IN_LABORATORIO_CIENCIAS",
       i."IN_LABORATORIO_INFORMATICA", i."IN_SALA_MULTIUSO",
       i."IN_SALA_ATENDIMENTO_ESPECIAL", i."IN_COZINHA", i."IN_REFEITORIO",
       i."IN_QUADRA_ESPORTES", i."IN_PATIO_COBERTO", i."IN_AUDITORIO"
       /* opcionais */
FROM silver.infraestrutura_comum i
LEFT JOIN municipios m ON m.co_municipio = i."CO_MUNICIPIO"
WHERE i."NU_ANO_CENSO" BETWEEN 2022 AND 2025
ORDER BY i."NU_ANO_CENSO", i."CO_ENTIDADE", i."CO_MUNICIPIO";

-- @acessibilidade
SELECT nu_ano_censo, co_entidade, in_acessibilidade_rampas, in_acessibilidade_corrimao,
       in_acessibilidade_elevador, in_acessibilidade_pisos_tateis, in_acessibilidade_vao_livre,
       qt_salas_utilizadas_acessiveis, in_acessibilidade_inexistente,
       in_acessibilidade_sinal_tatil, in_acessibilidade_sinal_sonoro,
       in_acessibilidade_sinal_visual, tp_aee, in_sala_atendimento_especial,
       in_reserva_pcd, qt_prof_psicologo, qt_prof_assist_social
FROM gold.fato_acessibilidade
WHERE nu_ano_censo BETWEEN 2022 AND 2025;

-- @conectividade
SELECT nu_ano_censo, co_entidade, in_internet, in_internet_alunos,
       in_internet_administrativo, in_internet_aprendizagem, in_internet_comunidade,
       in_banda_larga, in_acesso_internet_computador, in_aces_internet_disp_pessoais,
       tp_rede_local, in_computador, in_desktop_aluno, qt_desktop_aluno,
       in_comp_portatil_aluno, qt_comp_portatil_aluno, in_tablet_aluno,
       qt_tablet_aluno, in_redes_sociais
FROM gold.fato_conectividade
WHERE nu_ano_censo BETWEEN 2022 AND 2025;

-- @perfis
-- Cadastro da edição anual, conferido com os microdados do INEP.
-- A consulta de infraestrutura conserva os atributos para conciliação.
SELECT "NU_ANO_CENSO", "CO_ENTIDADE", "CO_MUNICIPIO", "NO_ENTIDADE",
       "TP_DEPENDENCIA", "TP_LOCALIZACAO", "TP_SITUACAO_FUNCIONAMENTO"
FROM silver.perfil_escolar_2022
UNION ALL
SELECT "NU_ANO_CENSO", "CO_ENTIDADE", "CO_MUNICIPIO", "NO_ENTIDADE",
       "TP_DEPENDENCIA", "TP_LOCALIZACAO", "TP_SITUACAO_FUNCIONAMENTO"
FROM silver.perfil_escolar_2023
UNION ALL
SELECT "NU_ANO_CENSO", "CO_ENTIDADE", "CO_MUNICIPIO", "NO_ENTIDADE",
       "TP_DEPENDENCIA", "TP_LOCALIZACAO", "TP_SITUACAO_FUNCIONAMENTO"
FROM silver.perfil_escolar_2024
UNION ALL
SELECT "NU_ANO_CENSO", "CO_ENTIDADE", "CO_MUNICIPIO", "NO_ENTIDADE",
       "TP_DEPENDENCIA", "TP_LOCALIZACAO", "TP_SITUACAO_FUNCIONAMENTO"
FROM silver.perfil_escolar_2025;
