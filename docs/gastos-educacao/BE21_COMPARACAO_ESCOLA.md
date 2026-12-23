# BE21 · Comparação dos gastos municipais com os indicadores da escola

[Taiga 115](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/115) · [História 109](https://tree.taiga.io/project/rebecamendonca-sie-v2/us/109) · [Frontend 116](https://tree.taiga.io/project/rebecamendonca-sie-v2/task/116)

## Estado da implementação

O serviço usa os vínculos anuais da DAD14, o mapa regional da DAD15 e a série da BE20. A rota está registrada nesta branch. A validação local da base integral cobriu 13.764 registros em 88 grupos de município e ano. Faltam a verificação no serviço publicado e a homologação com a FE24.

## Consulta

`GET /gastos-educacao/escolas/{co_entidade}/comparacao?ano_inicio=2023&ano_fim=2024&conta=12.361&indicador=infraestrutura`

| Campo | Regra |
| --- | --- |
| co_entidade | Código INEP de oito dígitos. O vínculo escolar determina o município. |
| ano_inicio e ano_fim | De 2022 a 2025, com pelo menos dois exercícios consecutivos no intervalo. |
| conta | `12` para Educação ou `12.361` para Ensino Fundamental. |
| indicador | `infraestrutura`, `acessibilidade` ou `conectividade`. O índice usa a escala de 0 a 100. |

## Leitura da resposta

O modelo `GastosEscolaResponse` contém `descricao` e `data`. Em `data` ficam os filtros, o nome da escola, o município, a região imediata, as fontes e os pontos anuais. Cada ponto usa `gasto_municipal.ano` para sincronizar os dois gráficos.

| Campo do ponto | Interpretação |
| --- | --- |
| gasto_municipal | Ponto original da BE20 em reais nominais, incluindo disponibilidade e metadados da DCA. A despesa é municipal. |
| referencia_regional | Média simples em reais dos demais municípios da região com valor válido para a mesma conta e ano. |
| municipios_com_dados | Códigos IBGE incluídos na média regional. |
| indicador_escola_percentual | Índice da escola em percentual. A situação distingue dado disponível, ausência do índice e falta de vínculo. |
| referencia_escolas | Média percentual das demais escolas da rede no município. |

Os valores decimais de gasto, média e índice chegam como strings ou `null`. A participação percentual da BE20 mantém o formato numérico. As referências trazem unidade, quantidade de pares válidos e de elegíveis. Zero declarado entra no cálculo. A média só é arredondada ao final, com duas casas decimais.

Em uma amostra sintética, três municípios vizinhos têm R$ 100,01, R$ 0,00 e um valor ausente. A média é R$ 50,01, com dois pares válidos de três elegíveis. Um valor de R$ 400,00 no município selecionado permanece fora da média. A comparação é descritiva e não permite inferir causalidade ou atribuir despesas à escola.

## Configuração e fontes

1. Gerar a relação integral conforme a [DAD14](DAD14_ESCOLAS_ELEGIVEIS.md) com os perfis anuais e as matrículas do Censo. Manter a base nominal fora do Git e da imagem. Montar `escolas_elegiveis.csv` em modo de leitura e definir `DAD14_CSV` com o caminho no ambiente da API. O arquivo precisa incluir as linhas inelegíveis para conferir os totais por município e exercício. A amostra de 86 linhas não serve para calcular médias.
2. A API compara os totais e as quantidades elegíveis por grupo com `resumo_elegibilidade_municipal.csv`. Recarrega o catálogo quando muda a data de modificação do arquivo. Os dois CSVs públicos de referência ficam em `docs/gastos-educacao` na imagem. A [DAD15](DAD15_MEDIA_REGIONAL.md) define os pares da região. A média em BRL usa os valores liquidados da mesma conta e ano em `silver.gasto_educacao_dca`. Não misturar médias monetárias com participações percentuais.
3. O perfil anual define rede, oferta e município. Cada grupo de comparação escolar usa as demais escolas municipais elegíveis com Ensino Fundamental no ano. A consulta preserva o índice escolar quando falta a DCA e sinaliza `comparavel=false` quando o par escola e gasto não estiver completo. As referências podem estar ausentes mesmo se o par estiver completo.
4. Para esta versão, o índice escolar é a porcentagem de respostas positivas entre campos binários de presença válidos (0 ou 1) do painel selecionado. Contagens, categorias, valores ausentes e o campo de sentido inverso `in_acessibilidade_inexistente` ficam fora do denominador. As fontes são `silver.infraestrutura_comum`, `gold.fato_acessibilidade` e `gold.fato_conectividade`. Validar a metodologia com a equipe de indicadores antes de publicar.

### Base privada no Render

O serviço aceita o caminho de arquivo descrito acima ou uma carga XZ em variáveis de ambiente. O segundo modo preserva o CSV inteiro e evita gravar a base nominal no repositório, na imagem ou no disco do serviço. A compactação não protege o conteúdo. Mantenha os valores na configuração privada do serviço, fora do Blueprint, de logs e de exemplos públicos.

Para atualizar a carga, compacte os bytes originais com Python `lzma.compress` no formato XZ padrão. Converta o resultado para Base64 sem quebras de linha e divida a sequência em partes de até 60.000 caracteres. Salve todas as variáveis juntas antes do deploy.

- `DAD14_CSV` recebe `env:xz:<quantidade>:<sha256>`, com a quantidade decimal de partes e o SHA-256 hexadecimal minúsculo dos bytes originais do CSV.
- `DAD14_XZ_01`, `DAD14_XZ_02` e seguintes recebem as partes em ordem a partir de 01.

Na primeira consulta, a API recompõe a base em memória e verifica a integridade e os totais municipais antes de armazenar o catálogo em cache. O leitor aceita até 16 partes e 8 MiB descompactados. Uma carga incompleta ou divergente retorna HTTP 503 na comparação escolar. A mudança das variáveis requer um novo deploy com a versão que inclui a BE21.

## Estados e validação

- `sem_pares` indica ausência de outras unidades elegíveis. `sem_pares_validos` indica que nenhuma tem valor válido. `lacuna` indica cobertura desconhecida.
- HTTP 404 indica escola sem vínculo elegível em todo o intervalo. HTTP 422 indica filtros inválidos. HTTP 503 indica fonte indisponível ou inconsistente, inclusive mudança de município que requer consultas separadas.
- Em SQLite, os testes HTTP usam a matriz financeira auditada e dados escolares sintéticos. Para Mocajuba em 2024, a conta 12.361 registra R$ 68.799.916,83 e a referência regional é R$ 145.951.631,99. Em 2025, o anexo municipal está sem linhas.
- Para reproduzir, executar `python -m pytest -q tests/services/test_be21_gastos_escola.py tests/routes/test_be21_gastos_escola.py`. Para a homologação real, conferir a mesma chamada com o cadastro completo e o PostgreSQL do SIE.
