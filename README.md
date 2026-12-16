# Pipeline de Dados do Mercado Financeiro

[![pipeline-diario](https://github.com/nei-jr/pipeline-mercado-financeiro/actions/workflows/pipeline.yml/badge.svg)](https://github.com/nei-jr/pipeline-mercado-financeiro/actions/workflows/pipeline.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![dbt](https://img.shields.io/badge/dbt-DuckDB-FF694B)
[![Dashboard](https://img.shields.io/badge/dashboard-Bateu_o_CDI%3F-257de0)](https://bateu-o-cdi.streamlit.app/)

Todo dia útil, este pipeline coleta juros, inflação e dólar do Banco Central e as cotas de 15 fundos de
investimento da CVM, testa os dados e atualiza um dashboard que responde: **[o fundo bateu o CDI?](https://bateu-o-cdi.streamlit.app/)**

[![Retorno acumulado dos fundos comparado ao CDI](docs/dashboard-fundos.png)](https://bateu-o-cdi.streamlit.app/)

## Arquitetura

![Dados do Banco Central e da CVM passam por bronze, silver e gold até o dashboard](docs/arquitetura.png)

| Camada | O que guarda | Onde |
|---|---|---|
| Bronze | Valores em texto, como vieram da fonte | `data/bronze` |
| Silver | Datas e números convertidos, sem registros repetidos | `transform/models/staging` |
| Gold | Indicadores acumulados e métricas dos fundos | `transform/models/marts` e `data/gold` |

O dbt registra de onde vem cada tabela. Em verde, as fontes; em azul, os modelos, a lista de fundos e os
testes escritos à mão:

![Grafo de linhagem do dbt](docs/linhagem.png)

## Fontes de dados

| Fonte | Conteúdo | Desde |
|---|---|---|
| [Banco Central, API SGS](https://dadosabertos.bcb.gov.br/) | CDI (série 12), Selic (11), meta Selic (432), IPCA (433) e dólar PTAX (1) | 2015 |
| [CVM, informe diário de fundos](https://dados.cvm.gov.br/dataset/fi-doc-inf_diario) | Cota, patrimônio, captação, resgate e cotistas | 2021 |

Os 15 fundos estão em [`fundos_selecionados.csv`](transform/seeds/fundos_selecionados.csv), divididos entre
renda fixa, multimercado e ações.

## Decisões técnicas

- **DuckDB em vez de um servidor de banco:** são cerca de 36 mil linhas de dados brutos. O banco é um
  arquivo recriado do zero a cada execução, a partir da bronze.
- **Parquet versionado no Git:** dispensa armazenamento externo, e o dashboard lê direto do repositório.
  O custo é um histórico que cresce a cada atualização.
- **GitHub Actions em vez de Airflow:** é um fluxo linear, uma vez por dia. Um orquestrador dedicado
  traria mais manutenção do que benefício.
- **Carga incremental do Banco Central:** cada execução pede só as datas depois da última gravada. Rodar
  duas vezes seguidas não altera nenhum arquivo.
- **Dois meses relidos da CVM:** ela corrige informes já publicados. Os meses anteriores ficam congelados.
- **Retorno por logaritmos:** as taxas se acumulam pelo produto dos fatores, calculado em SQL como
  `exp(sum(ln(1 + r)))`.

## Qualidade dos dados

São 67 testes de dados no dbt e 26 testes unitários no pytest. Se um deles falha, a execução para e nada é
publicado. Só dois casos geram apenas um aviso: um fundo isolado sem dados recentes e poucas cotas zeradas.

| Teste | Do que protege |
|---|---|
| Datas únicas e sem nulos | Carga duplicada ou incompleta |
| Faixas de valores | Percentual sem converter para decimal, cotação absurda |
| Dados recentes | Fonte que parou de atualizar sem avisar |
| Cotas zeradas | Registro inválido da CVM virar uma queda de 100% |
| Schemas antigo e novo da CVM | Colunas renomeadas pela Resolução CVM 175 |

**Conferência com os números oficiais:** foram comparados 132 meses com as séries que o próprio Banco
Central publica já acumuladas. O CDI mensal bateu em todos. O IPCA em 12 meses bateu em 129, e nos outros 3 a
diferença foi de 0,01 ponto percentual.

### O que os dados reais ensinaram

- **O IPCA que voltava repetido:** em séries mensais, a API do Banco Central ignora o dia do filtro. Pedir
  dados a partir de 02/11 devolvia 01/11 de novo, e o arquivo era regravado sem novidade.
- **O fundo que valeu zero por um dia:** a CVM publicou cota 0 para um fundo em 18/07/2024, entre dois dias
  a R$ 1,77. O teste de faixa parou a execução antes de o erro chegar às métricas.
- **O mesmo dia publicado duas vezes:** na migração para as regras novas, alguns fundos apareceram com o
  tipo antigo e o novo na mesma data. Fica só o registro novo.
- **O erro que não era erro:** em 26/10/2026, todos os fundos de ações da lista caíram mais de 13%. Parecia
  dado ruim, mas o Ibovespa tinha caído 13,88% naquele dia.

## Resultados

Números de 16/12/2026. O [dashboard](https://bateu-o-cdi.streamlit.app/) mostra os atuais.

- **6 dos 15 fundos** renderam mais que o CDI desde janeiro de 2021: 3 multimercados, 2 de renda fixa e 1 de
  ações.
- **O juro real em 12 meses** foi de −6,62% em outubro de 2021 a 10,30% em fevereiro de 2026. Em novembro
  de 2026, estava em 8,90%.
- **Entre os fundos de ações**, só um superou o CDI, por pouco (100,6% do CDI), e chegou a cair 24%
  desde o pico.

![Juros, inflação e dólar no dashboard](docs/dashboard-indicadores.png)

## Como rodar localmente

Comandos para Windows, no PowerShell. Os dados já vêm no repositório, então a ingestão busca só o que falta.

```powershell
git clone https://github.com/nei-jr/pipeline-mercado-financeiro.git
cd pipeline-mercado-financeiro
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

pytest -q
python -m ingestao.bcb
python -m ingestao.cvm
dbt deps --project-dir transform --profiles-dir transform
dbt build --project-dir transform --profiles-dir transform
python -m ingestao.exportar_gold
streamlit run app/streamlit_app.py
```

Para ver a documentação das tabelas e a linhagem:

```powershell
dbt docs generate --project-dir transform --profiles-dir transform
dbt docs serve --project-dir transform --profiles-dir transform
```

## Limitações

- **Viés de sobrevivência:** a lista tem só fundos ativos hoje e com histórico desde 2021. Os que fecharam
  no caminho ficam de fora, o que favorece os resultados.
- **% do CDI:** é a convenção de mercado, mas perde o sentido quando o retorno do fundo é negativo.
- **Sharpe em renda fixa:** com volatilidade próxima de zero, o índice fica exagerado.
- **Amostra pequena:** 15 fundos escolhidos à mão não representam o mercado.
- **Uso:** os dados servem para estudo e não são recomendação de investimento.

## Próximos passos

- Rodar os testes em cada pull request, e não só na execução diária.
- Tirar os parquets do Git e guardá-los em um armazenamento de objetos.
- Incluir fundos encerrados, para medir o viés de sobrevivência.

O plano original do projeto está em [docs/roteiro.md](docs/roteiro.md).
