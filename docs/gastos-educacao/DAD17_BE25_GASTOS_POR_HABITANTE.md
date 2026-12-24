# DAD17/BE25 · #128 · Despesa municipal por habitante

História #110. O indicador expressa a despesa educacional municipal nominal por
residente. Não estima repasses às escolas nem gasto por aluno. A entrada é a
[grade DAD16](matriz_cobertura_dad16.csv) de despesas exceto intraorçamentárias,
preservando as sete contas e os três estágios de 2022 a 2025.

## Fontes e referência temporal

| Exercício | População em pessoas | Tratamento padrão |
|---|---|---|
| 2022 | [SIDRA 4714, variável 93](https://sidra.ibge.gov.br/tabela/4714) | População residente do Censo |
| 2023 | [Períodos da tabela 6579](https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos) | Sem referência anual validada |
| 2024 e 2025 | [SIDRA 6579, variável 9324](https://sidra.ibge.gov.br/tabela/6579) | Estimativa residente do próprio exercício |

O [manifesto SIDRA](../../dados/gastos_educacao/ibge_populacao/fontes.json) registra URL e
SHA-256 das três respostas. O leitor exige nível municipal N6 e unidade em pessoas,
rejeita chaves duplicadas e compara o CSV fornecido, campo a campo, com a origem e o
universo do SIE. O ano é o da série. Datas específicas ausentes nos JSONs ficam nulas.

### Alternativa em avaliação para 2023

A [Portaria IBGE PR-870 de 30/08/2023](https://sintse.tse.jus.br/documentos/2023/Ago/31/para-conhecimento-geral/ibge-portaria-no-870-de-30-de-agosto-de-2023-divulga-relacao-da-populacao-residente-com-data-de-refe) foi publicada no DOU de
31/08/2023, seção 1. O artigo 1º, página 61, estabelece a referência em 31/07/2022
e a malha em 30/04/2023. Os valores constam nas páginas 74 e 75.
O [recorte dos 22 municípios](../../dados/gastos_educacao/ibge_populacao/pr870_2023.csv)
foi extraído da publicação preservada pelo TSE. Como a tabela apresenta números de
ordem, a identificação inicial usou nome unívoco no Pará e conferência individual
com os códigos N6 do SIDRA e o universo SIE. O cruzamento financeiro usa código e ano.
O [manifesto do recorte](../../dados/gastos_educacao/ibge_populacao/pr870_2023.json)
contém o SHA-256 do CSV derivado.

Na revisão final, os nove hashes do pacote externo DAD17-IBGE-2023 conferiram com
fontes_2023.json. O CSV externo e o recorte do TSE têm estruturas e hashes distintos.
As 22 chaves IBGE, nomes, populações, páginas e ordens coincidiram, inclusive na
leitura direta das páginas 74 e 75 do DOU. As datas do CSV externo conferiram com o
manifesto do recorte e o artigo 1º da página 61. A consulta SIDRA 6579 de 2023
retornou uma lista vazia. A [planilha do PIB municipal](https://ftp.ibge.gov.br/Pib_Municipios/2022_2023/xlsx/tabelas_completas_2023.xlsx)
registra o precedente na tabela 4, nota 2, e na tabela 5, nota 3. A equipe ainda
precisa deliberar sobre seu uso no SIE. As duas origens e os hashes estão no campo
`conferencia_documental_2023` da [homologação](homologacao_dad17.json).
O CSV de simulação externo foi verificado por hash e não integra a carga.

A opção `--ibge-tcu-2023` atribui ao exercício financeiro 2023 somente a referência
documentada na portaria. Conserva `ano_referencia=2022`, `tipo_referencia=ibge_tcu`
e datas separadas. Não constitui estimativa anual de 2023. Não há interpolação.
A alternativa é restrita ao CSV separado e à simulação temporária no banco.
Não há parâmetro HTTP para ativá-la. Uma eventual mudança do padrão exige decisão
da equipe, remoção explícita do bloqueio de publicação e revalidação de comparabilidade.

## Cálculo e persistência

A população constitui o denominador único de todas as contas e estágios do mesmo
município e exercício. `gasto_brl_por_habitante = valor_centavos / (100 × populacao)`.
O cálculo offline parte de `valor_brl` com Decimal. O PostgreSQL usa NUMERIC e a API
apresenta duas casas com ROUND_HALF_UP. A função 12 é sempre a original.

- [Tabela](../../dados/gastos_educacao/sql/populacao_dad17.sql) `silver.populacao_municipal_ibge`.
  Chave primária municipal e anual, vínculo com `gold.dim_municipio`, estado,
  referência, URL e hash. UPSERT atualiza apenas registros divergentes.
- [Visão](../../dados/gastos_educacao/sql/visao_dad17.sql) `silver.v_gasto_educacao_por_habitante`.
  LEFT JOIN com `silver.v_gasto_educacao_estagios` por IBGE e exercício. A chave financeira
  mantém município, exercício, conta, estágio e recorte. `disponivel` é a presença
  financeira herdada. Para a nova medida usar `estado_calculo` e `gasto_brl_por_habitante`.
- População ausente, não positiva, unidade ou período incompatível impedem a divisão.
  Zero declarado e população positiva produzem 0,00. A visão conserva `estado_fonte`
  e `estado_populacao`, inclusive quando faltam ambos. O estado de cálculo prioriza a
  falha populacional. A API informa primeiro o motivo financeiro específico se a despesa
  estiver ausente e detalha o denominador em `populacao.estado`.
- [Carga local](../../dados/gastos_educacao/carga_populacao.py) confere banco, papel e grade,
  recusa host externo e compara as 1.848 linhas com a referência offline antes de confirmar
  cada transação. A simulação usa tabelas temporárias, sem FK externa, com rollback.
  A publicação local cria as estruturas DAD17 e mantém a DAD16 somente para leitura.

## Evidências de 23/12/2026

[Resultados e SHA-256 das duas cargas](homologacao_dad17.json) ·
[Matriz padrão](matriz_gastos_por_habitante_dad17.csv) ·
[SQL de conferência](../../dados/gastos_educacao/sql/conferir_dad17.sql)

| Exercício | Posições | Declaradas | Habitantes válidos, municípios (padrão) | Cálculos padrão | Simulação IBGE/TCU |
|---|---:|---:|---:|---:|---:|
| 2022 | 462 | 302 | 22 | 302 | 302 |
| 2023 | 462 | 303 | 0 | 0 | 303 |
| 2024 | 462 | 308 | 22 | 308 | 308 |
| 2025 | 462 | 276 | 22 | 276 | 276 |
| Total | 1.848 | 1.189 | 66 | 886 | 1.189 |

No PostgreSQL 18.6, duas publicações do padrão preservaram 88 chaves populacionais
e 1.848 chaves financeiras, sem duplicatas. Os hashes das linhas ordenadas da tabela
e da visão foram idênticos entre as publicações. Duas simulações da alternativa
também coincidiram. A contraprova dos hashes originais da DAD16 confirmou a
integridade da tabela, complemento e visão. Na alternativa há 88 referências
para consumo. As 659 lacunas financeiras permanecem nas duas metodologias.

### Contraprova manual da função 12 liquidada

| Município | Exercício | Despesa em R$ ÷ pessoas | R$/habitante |
|---|---|---|---:|
| Mocajuba | 2024 | 81.320.923,06 ÷ 28.821 | 2.821,59 |
| Belém | 2024 | 862.847.902,51 ÷ 1.398.531 | 616,97 |
| Mocajuba | 2023, simulação | 80.367.001,92 ÷ 27.198 | 2.954,89 |
| Belém | 2023, simulação | 748.602.740,26 ÷ 1.303.403 | 574,34 |

## Contrato BE25

`GET /gastos-educacao/municipios/{co_municipio}/medidas` aceita `ano` ou ambos
`ano_inicio` e `ano_fim` em ordem crescente. Os anos permitidos são 2022–2025.
`conta` é obrigatória e aceita 12, 12.361, 12.362, 12.364, 12.365, 12.366 e 12.367.
`estagio` aceita empenhada, liquidada (padrão) ou paga. `co_municipio_comparado`
é opcional. O município principal vem primeiro, seguido do comparado, com anos
crescentes e lacunas explícitas. Repetir o código principal não duplica a série.

| medida | unidade | valor JSON |
|---|---|---|
| por_habitante (padrão) | R$/habitante | string decimal ou null |
| valor | R$ | string decimal ou null |
| participacao_percentual | % | número ou null |

A participação usa o total positivo da função 12 no mesmo estágio. Para a própria
função, devolve `nao_aplicavel`. Valor nominal e percentual não exigem população.
Erros HTTP 404 indicam município fora do SIE, 422 indicam seleção inválida e 503
indicam fonte indisponível ou inconsistência da grade.

```http
GET /gastos-educacao/municipios/1504604/medidas?ano=2024&conta=12
GET /gastos-educacao/municipios/1504604/medidas?ano_inicio=2022&ano_fim=2025&conta=12.361&estagio=liquidada&medida=por_habitante&co_municipio_comparado=1501402
```

Trecho da primeira resposta. A resposta completa, inclusive URL e hash da população,
está no [registro de homologação](homologacao_dad17.json).

```json
{
  "co_municipio": 1504604,
  "dados": [{
    "ano": 2024, "valor": "2821.59", "unidade": "R$/habitante",
    "disponivel": true, "motivo_indisponibilidade": null,
    "populacao": {"habitantes": 28821, "ano_referencia": 2024, "tipo": "estimativa"}
  }]
}
```

### Integração com outras entregas

A branch de dados não inclui as rotas BE99, BE104 e BE21 observadas em `equipe/main`
(6406f63). A BE25 utiliza um sufixo próprio e não redefine os contratos anual, escolar
ou temporal dessas entregas. O repositório recebe a sessão e o semáforo do warehouse.
Não foi localizada uma implementação da BE22 nas referências consultadas.

Para BE22, reutilizar a consulta e a função `referencia_por_habitante` do serviço,
com mapa IBGE → Decimal sem arredondar, previamente restrito aos municípios do SIE
da mesma região imediata, conta, ano, estágio e recorte. Conforme DAD15, excluir o
principal, ignorar nulos, manter zeros e dar o mesmo peso a cada município válido.
O resultado inclui os IBGEs considerados. Com um par, indicar baixa cobertura.
Sem pares válidos, devolver null. A BE22 ainda deve distinguir falta de pares
territoriais de falta de valores válidos e definir o formato de cobertura.
A rota BE25 não fornece uma média regional nem divide somas agregadas.

FE25 e FE26 devem alterar apenas `medida` e manter a seleção restante. Ler `unidade`,
motivo e origem em cada ponto. Não preencher lacunas temporais. A manutenção dos
filtros foi exercitada no backend. Os testes visuais aguardam o frontend.

## Reprodução em PowerShell

Na raiz do worktree, com o ambiente Python do projeto e a DAD16 já publicada
no PostgreSQL local, executar os comandos de conferência. A configuração DB_*
deve identificar o banco local do SIE. A API deve receber as mesmas variáveis.

```powershell
$cfg = "../labes-api/.env"
python dados/gastos_educacao/gastos_por_habitante.py --saida "$env:TEMP/dad17.csv"
python dados/gastos_educacao/gastos_por_habitante.py --ibge-tcu-2023 --saida "$env:TEMP/dad17-tcu.csv"
python dados/gastos_educacao/carga_populacao.py --env-file $cfg
python dados/gastos_educacao/carga_populacao.py --env-file $cfg --ibge-tcu-2023
# Somente para publicação do padrão no banco local confirmado
python dados/gastos_educacao/carga_populacao.py --env-file $cfg --publicar-local
$env:DAD17_ENV_FILE = (Resolve-Path $cfg).Path
$env:DAD16_ENV_FILE = $env:DAD17_ENV_FILE
python -m pytest tests/test_dad17_gastos_por_habitante.py tests/test_dad17_be25.py tests/test_dad17_postgres.py -q -rs
python -m pytest -q -rs
```

Foram aprovados 36 testes específicos, incluindo os 14 anteriores. A suíte da branch
teve 423 aprovações, nenhuma falha e uma omissão da DAD04 por falta de DAD03B_PACKAGE_DIR.
Os testes PostgreSQL exigem as variáveis de integração acima. Os cenários de zero,
nulo e incompatibilidade controlados pelo teste SQL usam cópias temporárias.
