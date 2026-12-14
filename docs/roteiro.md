# Roteiro: Pipeline de Dados do Mercado Financeiro

Projeto de portfólio de engenharia de dados: Banco Central (SGS) + CVM (fundos de investimento).
Stack: Python · DuckDB · dbt · GitHub Actions · Streamlit.

Preparado para Nei · dezembro de 2026 · github.com/nei-jr

> **Como usar este arquivo no Claude Code**
>
> Deixe este arquivo em `docs/roteiro.md` no repositório e peça uma fase por vez, por exemplo:
> "Leia a seção 8 do docs/roteiro.md e crie o ingestao/bcb.py e os testes". Teste cada fase antes de passar
> para a próxima. Confira no dicionário de dados da CVM a lista de colunas e o formato de DT_COMPTC antes da fase 5.

## Sumário

1. Visão geral do projeto
2. Arquitetura
3. Stack e por que cada ferramenta
4. Fontes de dados
5. Estrutura do repositório
6. Cronograma
7. Fase 0: configuração do ambiente
8. Fase 1: ingestão do Banco Central
9. Fase 2: transformação com dbt
10. Fase 3: qualidade de dados
11. Fase 4: orquestração com GitHub Actions
12. Fase 5: fundos de investimento da CVM
13. Fase 6: dashboard em Streamlit
14. Fase 7: documentação, LinkedIn e currículo
15. Armadilhas comuns
16. Como apresentar o projeto em entrevista
17. Extensões para depois
18. Checklist final

## 1. Visão geral do projeto

Você vai construir um pipeline que, todo dia útil, coleta indicadores econômicos do Banco Central (Selic, CDI, IPCA e dólar) e dados diários de fundos de investimento da CVM. O pipeline guarda os dados brutos, limpa, modela em tabelas analíticas, testa a qualidade e publica tudo num dashboard. Tudo roda sozinho, de graça, sem servidor.

### O que o projeto demonstra para um recrutador

| Competência | Onde aparece no projeto |
|---|---|
| Ingestão de dados de APIs e arquivos | Coleta da API SGS (JSON) e dos arquivos ZIP/CSV da CVM |
| Carga incremental e idempotente | O script só busca dados novos e pode rodar várias vezes sem duplicar |
| Modelagem em camadas | Bronze, silver e gold (arquitetura medalhão) |
| SQL analítico | Funções de janela, retorno acumulado, inflação em 12 meses, drawdown |
| dbt | Modelos, fontes, testes, documentação e linhagem |
| Qualidade de dados | Testes de unicidade, nulos, faixas de valores e atualização |
| Orquestração e CI/CD | GitHub Actions rodando o pipeline em horário agendado |
| Lidar com mudança de schema | Colunas da CVM renomeadas em outubro de 2024 |
| Comunicação de resultados | Dashboard em Streamlit e README bem documentado |

### Resultado final

- Um repositório público no GitHub (sugestão de nome: **pipeline-mercado-financeiro**).
- Um pipeline que roda sozinho todo dia útil e faz commit dos dados atualizados.
- Um dashboard público no Streamlit Community Cloud com indicadores e comparação de fundos com o CDI.
- Uma documentação do dbt com a linhagem dos dados (de onde vem cada tabela).
- De 3 a 4 posts no LinkedIn e uma linha forte no currículo.

> **Tempo estimado**
>
> Cerca de 8 semanas com 5 a 7 horas por semana. Dá para entregar uma versão mínima (só Banco Central, sem CVM) em 4 semanas e publicar o primeiro post já nessa etapa.

## 2. Arquitetura

O fluxo dos dados segue a arquitetura medalhão, em que cada camada tem uma responsabilidade:

**Fluxo dos dados**

```text
  FONTES                 INGESTÃO (Python)          ARMAZENAMENTO E TRANSFORMAÇÃO (DuckDB + dbt)

  API SGS do BCB  ─┐                              ┌─────────┐    ┌─────────┐    ┌─────────┐
  (JSON)           ├──>  ingestao/bcb.py   ──────>│ BRONZE  │──> │ SILVER  │──> │  GOLD   │
                   │                              │ parquet │    │ staging │    │  marts  │
  CVM dados        │                              │  bruto  │    │  limpo  │    │analítico│
  abertos (ZIP) ───┴──>  ingestao/cvm.py   ──────>└─────────┘    └─────────┘    └────┬────┘
                                                                                     │
                          ORQUESTRAÇÃO: GitHub Actions (todo dia útil, 19h17)        │
                                                                                     v
                                                             exportar_gold.py -> data/gold/
                                                                                     │
                                                                                     v
                                                               Dashboard Streamlit (público)
```

| Camada | O que guarda | Regra |
|---|---|---|
| Bronze | Os dados exatamente como vieram da fonte, mais colunas de controle (série, data da extração) | Nunca alterar. Se algo der errado nas próximas camadas, dá para reconstruir tudo a partir daqui. |
| Silver (staging) | Dados limpos: tipos corretos, nomes padronizados, sem duplicatas | Uma tabela por fonte. Sem regra de negócio, só limpeza. |
| Gold (marts) | Tabelas prontas para análise: indicadores mensais, desempenho de fundos | Aqui entram os cálculos financeiros. É o que o dashboard lê. |

## 3. Stack e por que cada ferramenta

| Ferramenta | Papel | Por que essa e não outra |
|---|---|---|
| Python 3.12 + requests + pandas | Coleta e gravação da camada bronze | Você já domina. Em vaga de dados, Python é o padrão para ingestão. |
| Parquet | Formato dos arquivos bronze e gold | Colunar, comprimido e com tipos. Bem menor que CSV e lido direto pelo DuckDB e pelo pandas. |
| DuckDB | Banco analítico (data warehouse local) | Roda dentro do processo, sem servidor, leve até em notebook modesto. SQL moderno com funções de janela. |
| dbt-core + dbt-duckdb | Transformações SQL, testes e documentação | É a ferramenta de transformação mais pedida em vagas de engenharia de dados e analytics engineering. |
| GitHub Actions | Orquestração agendada | Gratuito para repositório público, sem servidor para manter. |
| Streamlit + Plotly | Dashboard | Você já usou no Kernel PCA. Deploy grátis no Streamlit Community Cloud. |

> **Por que não Airflow, Spark ou Kafka agora?**
>
> São ferramentas importantes, mas pesadas para um projeto pessoal e para o volume de dados aqui. Usar a ferramenta proporcional ao problema também conta ponto em entrevista. Na seção 17 há um caminho para adicionar Airflow ou Prefect depois, se você quiser mostrar essas ferramentas.

## 4. Fontes de dados

### 4.1 API SGS do Banco Central

O SGS (Sistema Gerenciador de Séries Temporais) do Banco Central tem uma API pública, sem cadastro. O endereço é:

```text
https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados
    ?formato=json&dataInicial=dd/MM/aaaa&dataFinal=dd/MM/aaaa
```

Séries sugeridas:

| Código | Série | Periodicidade | Unidade |
|---|---|---|---|
| 11 | Taxa Selic diária | Diária (dias úteis) | % ao dia |
| 12 | CDI diário | Diária (dias úteis) | % ao dia |
| 432 | Meta Selic definida pelo Copom | Diária | % ao ano |
| 433 | IPCA, variação mensal | Mensal | % no mês |
| 1 | Dólar comercial (venda) | Diária (dias úteis) | R$ por US$ |

> **Regras atuais da API (confira antes de começar)**
>
> Desde 26 de março de 2025 o Banco Central exige filtro de datas nas consultas de séries diárias. Cada consulta pode cobrir **no máximo 10 anos** entre dataInicial e dataFinal; acima disso a API retorna erro. As datas vão no formato **dd/MM/aaaa**. A rota de últimos valores (.../dados/ultimos/N) devolve no máximo 20 registros. O código da seção 8 já divide o período em janelas menores que 10 anos.

### 4.2 Informe diário de fundos (CVM)

O portal de dados abertos da CVM (dados.cvm.gov.br) publica um arquivo ZIP por mês com o informe diário de todos os fundos: valor da cota, patrimônio líquido, captação, resgate e número de cotistas.

```text
https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_AAAAMM.zip
```

| Coluna | Significado |
|---|---|
| TP_FUNDO_CLASSE | Tipo do fundo ou classe |
| CNPJ_FUNDO_CLASSE | CNPJ do fundo ou classe (chave principal) |
| ID_SUBCLASSE | Identificador da subclasse, quando existir |
| DT_COMPTC | Data de competência |
| VL_QUOTA | Valor da cota |
| VL_PATRIM_LIQ | Patrimônio líquido |
| CAPTC_DIA / RESG_DIA | Captação e resgate do dia |
| NR_COTST | Número de cotistas |

> **Mudança de schema (ótimo assunto para entrevista)**
>
> Com a Resolução CVM 175, a CVM renomeou colunas em 28/10/2024: **TP_FUNDO** virou **TP_FUNDO_CLASSE**, **CNPJ_FUNDO** virou **CNPJ_FUNDO_CLASSE**, e entrou a coluna nova **ID_SUBCLASSE**. Arquivos antigos e novos têm nomes diferentes, e seu pipeline precisa padronizar isso. Os arquivos usam separador **;** e codificação **latin-1**. Antes de codificar, abra o dicionário de dados no próprio portal para confirmar a lista de colunas.

Para escolher os fundos, use o cadastro em dados.cvm.gov.br/dados/FI/CAD/DADOS/registro_fundo_classe.zip, que traz fundos, classes e subclasses.

## 5. Estrutura do repositório

**Árvore de pastas**

```text
pipeline-mercado-financeiro/
├── .github/
│   └── workflows/
│       └── pipeline.yml
├── ingestao/
│   ├── __init__.py
│   ├── bcb.py
│   ├── cvm.py
│   └── exportar_gold.py
├── transform/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── packages.yml
│   ├── seeds/
│   │   └── fundos_selecionados.csv
│   ├── models/
│   │   ├── staging/
│   │   │   ├── _sources.yml
│   │   │   ├── _staging.yml
│   │   │   ├── stg_bcb__cdi.sql
│   │   │   ├── stg_bcb__selic.sql
│   │   │   ├── stg_bcb__selic_meta.sql
│   │   │   ├── stg_bcb__ipca.sql
│   │   │   ├── stg_bcb__dolar.sql
│   │   │   └── stg_cvm__inf_diario.sql
│   │   └── marts/
│   │       ├── _marts.yml
│   │       ├── fct_indicadores_diarios.sql
│   │       ├── fct_indicadores_mensais.sql
│   │       ├── fct_fundos_diario.sql
│   │       └── fct_fundos_resumo.sql
│   └── tests/
│       └── cdi_atualizado.sql
├── app/
│   └── streamlit_app.py
├── data/
│   ├── bronze/        (versionado)
│   └── gold/          (versionado, é o que o dashboard lê)
├── tests/
│   └── test_bcb.py
├── docs/
│   └── arquitetura.png
├── requirements.txt
├── .gitignore
└── README.md
```

**`.gitignore`**

```text
data/warehouse.duckdb
data/warehouse.duckdb.wal
transform/target/
transform/dbt_packages/
transform/logs/
.venv/
__pycache__/
```

O arquivo do DuckDB não vai para o repositório: ele é recriado a cada execução a partir da camada bronze. Só os parquets de bronze e gold são versionados, e ficam pequenos porque você vai filtrar os fundos.

## 6. Cronograma

| Semana | Fase | Entregável |
|---|---|---|
| 1 | 0 e 1: ambiente e ingestão BCB | Repositório criado, script que baixa as 5 séries para a bronze |
| 2 | 1: carga incremental e testes | Script incremental e idempotente, testes com pytest |
| 3 | 2: dbt (staging e marts) | Modelos silver e gold das séries do BCB |
| 4 | 3 e 4: qualidade e orquestração | Testes do dbt e GitHub Actions rodando todo dia. **Post 1** |
| 5 | 5: ingestão CVM | Download, padronização do schema e filtro dos fundos |
| 6 | 5: modelos de fundos | Retorno acumulado, % do CDI, volatilidade e drawdown |
| 7 | 6: dashboard | App no Streamlit Cloud. **Post 2** |
| 8 | 7: documentação | README, diagrama, docs do dbt. **Posts 3 e 4**, currículo atualizado |

> **Versão mínima**
>
> Se o tempo apertar, as semanas 1 a 4 já formam um projeto completo e apresentável. A CVM e o dashboard viram a versão 2, o que também rende um post de evolução.

## 7. Fase 0: configuração do ambiente

Os comandos desta seção são para o **Windows**, no PowerShell (também funciona no terminal do VS Code).

1. Instale o **Python 3.12** pelo python.org e marque a opção "Add python.exe to PATH" na instalação. Instale também o **Git for Windows** (git-scm.com).
2. Crie o repositório público **pipeline-mercado-financeiro** no GitHub com README e .gitignore de Python.
3. Clone no seu computador e crie o ambiente virtual.
4. Crie o requirements.txt e instale.
5. Crie as pastas da seção 5 e faça o primeiro commit.

**PowerShell (Windows)**

```powershell
git clone https://github.com/nei-jr/pipeline-mercado-financeiro.git
cd pipeline-mercado-financeiro
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> **Se o PowerShell bloquear a ativação do ambiente**
>
> Se aparecer um erro dizendo que a execução de scripts está desabilitada, rode uma vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, confirme e ative o ambiente de novo. Toda vez que abrir um terminal novo, ative o ambiente antes de rodar os comandos do projeto.

**`requirements.txt`**

```text
requests>=2.32
pandas>=2.2
pyarrow>=16
duckdb>=1.1
dbt-core>=1.8
dbt-duckdb>=1.8
streamlit>=1.40
plotly>=5.24
pytest>=8
```

> **Dica de commits**
>
> Faça commits pequenos e com mensagens claras ("feat: ingestão incremental do SGS", "test: testes do dbt para CDI"). Recrutador técnico olha o histórico de commits, e isso mostra organização.

## 8. Fase 1: ingestão do Banco Central

### 8.1 Objetivo

- Baixar as 5 séries desde 2015 respeitando o limite de 10 anos por consulta.
- Gravar na bronze em parquet, um arquivo por série, sem transformar os valores.
- Ser **incremental**: nas próximas execuções, buscar só o que é novo.
- Ser **idempotente**: rodar duas vezes seguidas não pode duplicar linhas.
- Tentar de novo em caso de falha de rede, esperando um pouco mais a cada tentativa.

**`ingestao/bcb.py`**

```python
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
SERIES = {
    "cdi": 12,
    "selic": 11,
    "selic_meta": 432,
    "ipca": 433,
    "dolar": 1,
}
INICIO_PADRAO = date(2015, 1, 1)
BRONZE = Path("data/bronze/bcb")

def janelas(inicio: date, fim: date, dias: int = 3285):
    atual = inicio
    while atual <= fim:
        limite = min(atual + timedelta(days=dias), fim)
        yield atual, limite
        atual = limite + timedelta(days=1)

def buscar(codigo: int, inicio: date, fim: date, tentativas: int = 4) -> pd.DataFrame:
    params = {
        "formato": "json",
        "dataInicial": inicio.strftime("%d/%m/%Y"),
        "dataFinal": fim.strftime("%d/%m/%Y"),
    }
    for tentativa in range(1, tentativas + 1):
        try:
            resp = requests.get(URL.format(codigo=codigo), params=params, timeout=30)
            if resp.status_code == 404:
                return pd.DataFrame(columns=["data", "valor"])
            resp.raise_for_status()
            return pd.DataFrame(resp.json(), columns=["data", "valor"])
        except requests.RequestException:
            if tentativa == tentativas:
                raise
            time.sleep(2 ** tentativa)

def ultima_data(df: pd.DataFrame):
    if df.empty:
        return None
    return pd.to_datetime(df["data"], format="%d/%m/%Y").max().date()

def atualizar(nome: str, codigo: int) -> int:
    arquivo = BRONZE / f"{nome}.parquet"
    antigo = pd.read_parquet(arquivo) if arquivo.exists() else pd.DataFrame()
    ultima = ultima_data(antigo)
    inicio = ultima + timedelta(days=1) if ultima else INICIO_PADRAO
    hoje = date.today()
    if inicio > hoje:
        return 0

    partes = [buscar(codigo, a, b) for a, b in janelas(inicio, hoje)]
    novo = pd.concat(partes, ignore_index=True)
    if novo.empty:
        return 0

    novo["codigo_serie"] = codigo
    novo["extraido_em"] = datetime.now().isoformat(timespec="seconds")
    final = (
        pd.concat([antigo, novo], ignore_index=True)
        .drop_duplicates(subset=["data"], keep="last")
    )
    BRONZE.mkdir(parents=True, exist_ok=True)
    final.to_parquet(arquivo, index=False)
    return len(novo)

def main():
    for nome, codigo in SERIES.items():
        linhas = atualizar(nome, codigo)
        print(f"{nome}: {linhas} linhas novas")

if __name__ == "__main__":
    main()
```

Rode com `python -m ingestao.bcb`. Na primeira vez ele baixa o histórico todo; rode de novo e confira que aparecem 0 linhas novas. Isso prova a idempotência.

### 8.2 Testes com pytest

Testes de unidade mostram maturidade. Teste as funções puras, que não dependem da internet:

**`tests/test_bcb.py`**

```python
from datetime import date

import pandas as pd

from ingestao.bcb import janelas, ultima_data

def test_janelas_cobrem_o_periodo_sem_buracos():
    partes = list(janelas(date(2010, 1, 1), date(2026, 12, 1)))
    assert partes[0][0] == date(2010, 1, 1)
    assert partes[-1][1] == date(2026, 12, 1)
    for (_, fim), (inicio, _) in zip(partes, partes[1:]):
        assert (inicio - fim).days == 1

def test_janelas_respeitam_limite_de_10_anos():
    for inicio, fim in janelas(date(2000, 1, 1), date(2026, 12, 1)):
        assert (fim - inicio).days < 3650

def test_ultima_data_le_formato_brasileiro():
    df = pd.DataFrame({"data": ["31/01/2026", "02/02/2026", "15/01/2026"]})
    assert ultima_data(df) == date(2026, 2, 2)
```

> **Por que o último teste importa**
>
> Se você calcular o máximo das datas como texto, "31/01/2026" fica maior que "02/02/2026" e a carga incremental quebra em silêncio. É um bug real e comum, e o teste o impede.

## 9. Fase 2: transformação com dbt

### 9.1 Configuração

**`transform/profiles.yml`**

```yaml
mercado:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: data/warehouse.duckdb
      threads: 2
```

**`transform/dbt_project.yml`**

```yaml
name: mercado
version: "1.0.0"
profile: mercado
model-paths: ["models"]
seed-paths: ["seeds"]
test-paths: ["tests"]

models:
  mercado:
    staging:
      +materialized: view
    marts:
      +materialized: table
```

**`transform/packages.yml`**

```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: [">=1.1.0", "<2.0.0"]
```

Rode sempre a partir da raiz do repositório, para que os caminhos de `data/` funcionem:

**PowerShell (Windows)**

```powershell
dbt deps  --project-dir transform --profiles-dir transform
dbt build --project-dir transform --profiles-dir transform
```

### 9.2 Fontes (lendo os parquets da bronze)

**`transform/models/staging/_sources.yml`**

```yaml
version: 2

sources:
  - name: bcb
    meta:
      external_location: "data/bronze/bcb/{name}.parquet"
    tables:
      - name: cdi
      - name: selic
      - name: selic_meta
      - name: ipca
      - name: dolar

  - name: cvm
    tables:
      - name: inf_diario
        meta:
          external_location: "data/bronze/cvm/inf_diario/*.parquet"
```

### 9.3 Camada silver (staging)

Um modelo por série. O padrão é sempre o mesmo: converter a data do formato brasileiro e o valor para número.

**`transform/models/staging/stg_bcb__cdi.sql`**

```sql
select
    strptime(data, '%d/%m/%Y')::date as data,
    cast(valor as double)              as cdi_pct_dia,
    extraido_em
from {{ source('bcb', 'cdi') }}
```

**`transform/models/staging/stg_bcb__ipca.sql`**

```sql
select
    strptime(data, '%d/%m/%Y')::date as mes,
    cast(valor as double) / 100        as ipca_mes
from {{ source('bcb', 'ipca') }}
```

Faça igual para selic (selic_pct_dia), selic_meta (selic_meta_aa) e dolar (dolar_venda).

### 9.4 Camada gold (marts)

#### Indicadores diários

O CDI só tem valor em dia útil, então as datas dele funcionam como calendário de dias úteis.

**`transform/models/marts/fct_indicadores_diarios.sql`**

```sql
select
    c.data,
    c.cdi_pct_dia / 100                       as cdi_dia,
    s.selic_pct_dia / 100                     as selic_dia,
    m.selic_meta_aa / 100                     as selic_meta_aa,
    d.dolar_venda,
    d.dolar_venda / lag(d.dolar_venda) over (order by c.data) - 1 as dolar_var_dia
from {{ ref('stg_bcb__cdi') }} c
left join {{ ref('stg_bcb__selic') }}      s using (data)
left join {{ ref('stg_bcb__selic_meta') }} m using (data)
left join {{ ref('stg_bcb__dolar') }}      d using (data)
```

#### Indicadores mensais: IPCA 12 meses, CDI 12 meses e juro real

Para acumular taxas, multiplique os fatores (1 + taxa). Em SQL, o produto vira soma de logaritmos: ∏(1 + r_i) = exp(Σ ln(1 + r_i)). Juro real: (1 + CDI_12m) / (1 + IPCA_12m) − 1.

**`transform/models/marts/fct_indicadores_mensais.sql`**

```sql
with cdi_mensal as (
    select
        date_trunc('month', data)::date          as mes,
        exp(sum(ln(1 + cdi_pct_dia / 100))) - 1   as cdi_mes,
        count(*)                                  as dias_uteis
    from {{ ref('stg_bcb__cdi') }}
    group by 1
),

acumulado as (
    select
        i.mes,
        i.ipca_mes,
        c.cdi_mes,
        exp(sum(ln(1 + i.ipca_mes)) over w) - 1   as ipca_12m,
        exp(sum(ln(1 + c.cdi_mes))  over w) - 1   as cdi_12m,
        count(*) over w                           as meses_na_janela
    from {{ ref('stg_bcb__ipca') }} i
    join cdi_mensal c using (mes)
    window w as (order by i.mes rows between 11 preceding and current row)
)

select
    mes,
    ipca_mes,
    cdi_mes,
    ipca_12m,
    cdi_12m,
    (1 + cdi_12m) / (1 + ipca_12m) - 1 as juro_real_12m
from acumulado
where meses_na_janela = 12
```

> **Valide os números**
>
> Compare o IPCA em 12 meses que você calculou com o valor oficial divulgado pelo IBGE para alguns meses. Se bater, escreva isso no README: mostra que você valida o resultado, não só roda o código.

## 10. Fase 3: qualidade de dados

### 10.1 Testes genéricos do dbt

**`transform/models/staging/_staging.yml`**

```yaml
version: 2

models:
  - name: stg_bcb__cdi
    description: "CDI diário (série SGS 12), um registro por dia útil."
    columns:
      - name: data
        data_tests: [unique, not_null]
      - name: cdi_pct_dia
        data_tests:
          - not_null
          - dbt_utils.accepted_range:
              min_value: 0
              max_value: 0.1

  - name: stg_bcb__ipca
    columns:
      - name: mes
        data_tests: [unique, not_null]
      - name: ipca_mes
        data_tests:
          - dbt_utils.accepted_range:
              min_value: -0.05
              max_value: 0.05

  - name: stg_bcb__dolar
    columns:
      - name: data
        data_tests: [unique, not_null]
      - name: dolar_venda
        data_tests:
          - dbt_utils.accepted_range:
              min_value: 1
              max_value: 20
```

### 10.2 Teste de atualização (freshness)

Um teste singular falha quando a consulta retorna alguma linha. Este acusa se o CDI parou de ser atualizado:

**`transform/tests/cdi_atualizado.sql`**

```sql
select max(data) as ultima_data
from {{ ref('stg_bcb__cdi') }}
having max(data) < current_date - interval 7 day
```

### 10.3 Testes nos marts

- **fct_fundos_diario**: combinação (cnpj, id_subclasse, data) única, com dbt_utils.unique_combination_of_columns.
- **vl_quota** maior que zero, com dbt_utils.accepted_range e min_value 0 exclusivo.
- **fct_indicadores_mensais**: juro_real_12m entre −20% e +30%, para pegar erro de unidade (% versus decimal).

> **O que dizer sobre isso em entrevista**
>
> "Os testes rodam a cada execução com dbt build. Se um teste falha, a execução fica vermelha no GitHub Actions, os dados não são publicados e eu recebo e-mail." Essa frase mostra que você pensa em confiabilidade, e é o que diferencia um pipeline de um script.

## 11. Fase 4: orquestração com GitHub Actions

O workflow roda de segunda a sexta. O cron do GitHub usa o horário UTC: 22h17 UTC equivale a 19h17 em Brasília, depois que o Banco Central publica os dados do dia. O minuto quebrado (17) evita a fila de execuções que se forma nas horas cheias.

**`.github/workflows/pipeline.yml`**

```yaml
name: pipeline-diario

on:
  schedule:
    - cron: "17 22 * * 1-5"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  pipeline:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip

      - name: Instalar dependências
        run: pip install -r requirements.txt

      - name: Testes unitários
        run: pytest -q

      - name: Ingestão
        run: |
          python -m ingestao.bcb
          python -m ingestao.cvm

      - name: Transformação e testes de dados
        run: |
          dbt deps  --project-dir transform --profiles-dir transform
          dbt build --project-dir transform --profiles-dir transform

      - name: Exportar camada gold
        run: python -m ingestao.exportar_gold

      - name: Commit dos dados
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add data/bronze data/gold
          git diff --staged --quiet || git commit -m "dados: atualização $(date +%F)"
          git push
```

**`ingestao/exportar_gold.py`**

```python
from pathlib import Path

import duckdb

BANCO = "data/warehouse.duckdb"
SAIDA = Path("data/gold")
TABELAS = [
    "fct_indicadores_diarios",
    "fct_indicadores_mensais",
    "fct_fundos_diario",
    "fct_fundos_resumo",
]

def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(BANCO, read_only=True) as con:
        for tabela in TABELAS:
            destino = SAIDA / f"{tabela}.parquet"
            con.execute(f"copy (select * from {tabela}) to '{destino.as_posix()}' (format parquet)")
            print(f"{tabela} -> {destino}")

if __name__ == "__main__":
    main()
```

> **Por que aqui aparece Linux (ubuntu-latest)?**
>
> Este arquivo não roda no seu computador: ele roda nos servidores do GitHub, que usam Linux. Por isso o `runs-on: ubuntu-latest` e o `$(date +%F)` continuam assim mesmo você usando Windows. Não troque para windows-latest: Linux é o padrão no GitHub Actions e é mais rápido.

- O **workflow_dispatch** cria um botão "Run workflow" na aba Actions para você rodar na hora, sem esperar o horário.
- Se um passo falha, os seguintes não rodam: dados com erro nunca chegam à gold.
- Coloque o selo (badge) de status do workflow no topo do README.
- O GitHub pode desativar agendamentos em repositórios públicos sem atividade por muito tempo. Confira de vez em quando na aba Actions se o agendamento continua ativo.

> **Antes de fazer a parte da CVM**
>
> Enquanto a CVM não estiver pronta, deixe só a linha do BCB no passo de ingestão e só as tabelas de indicadores em exportar_gold.py. Assim a versão mínima já roda inteira.

## 12. Fase 5: fundos de investimento da CVM

### 12.1 Escolha dos fundos

Os arquivos mensais trazem dezenas de milhares de fundos. Escolha de 10 a 20 para comparar, misturando categorias: renda fixa DI, multimercado e ações. Busque os CNPJs no cadastro da CVM (registro_fundo_classe.zip) e grave num seed do dbt:

**`transform/seeds/fundos_selecionados.csv`** (troque pelos CNPJs reais)

```csv
cnpj,nome_curto,categoria
00.000.000/0001-00,Fundo DI Exemplo,Renda fixa
11.111.111/0001-11,Multimercado Exemplo,Multimercado
22.222.222/0001-22,Ações Exemplo,Ações
```

### 12.2 Ingestão

A cada execução, baixe de novo o mês atual e o anterior, porque a CVM reenvia correções. Os meses anteriores ficam congelados na bronze.

**`ingestao/cvm.py`**

```python
import io
import zipfile
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import requests

URL = "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_{am}.zip"
SEED = Path("transform/seeds/fundos_selecionados.csv")
BRONZE = Path("data/bronze/cvm/inf_diario")
RENOMEAR = {"CNPJ_FUNDO": "CNPJ_FUNDO_CLASSE", "TP_FUNDO": "TP_FUNDO_CLASSE"}
COLUNAS = [
    "TP_FUNDO_CLASSE", "CNPJ_FUNDO_CLASSE", "ID_SUBCLASSE", "DT_COMPTC", "VL_TOTAL",
    "VL_QUOTA", "VL_PATRIM_LIQ", "CAPTC_DIA", "RESG_DIA", "NR_COTST",
]

def meses(inicio: date, fim: date):
    ano, mes = inicio.year, inicio.month
    while (ano, mes) <= (fim.year, fim.month):
        yield f"{ano}{mes:02d}"
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)

def baixar_mes(am: str, cnpjs: set) -> pd.DataFrame:
    resp = requests.get(URL.format(am=am), timeout=120)
    if resp.status_code == 404:
        return pd.DataFrame(columns=COLUNAS)
    resp.raise_for_status()
    partes = []
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        for nome in zf.namelist():
            with zf.open(nome) as f:
                df = pd.read_csv(f, sep=";", encoding="latin-1", dtype=str)
            df = df.rename(columns=RENOMEAR)
            if "ID_SUBCLASSE" not in df.columns:
                df["ID_SUBCLASSE"] = None
            partes.append(df[df["CNPJ_FUNDO_CLASSE"].isin(cnpjs)])
    return pd.concat(partes, ignore_index=True).reindex(columns=COLUNAS)

def main(inicio: date = date(2021, 1, 1)):
    cnpjs = set(pd.read_csv(SEED, dtype=str)["cnpj"])
    BRONZE.mkdir(parents=True, exist_ok=True)
    hoje = date.today()
    recentes = list(meses(hoje.replace(day=1) - pd.DateOffset(months=1), hoje))
    for am in meses(inicio, hoje):
        arquivo = BRONZE / f"inf_diario_{am}.parquet"
        if arquivo.exists() and am not in recentes:
            continue
        df = baixar_mes(am, cnpjs)
        df["extraido_em"] = datetime.now().isoformat(timespec="seconds")
        df.to_parquet(arquivo, index=False)
        print(f"{am}: {len(df)} linhas")

if __name__ == "__main__":
    main()
```

> **Atenção ao histórico**
>
> A CVM guarda os anos mais antigos compactados por ano numa pasta HIST, não em arquivos mensais. Começar em 2021 evita esse caso na primeira versão. Se quiser mais histórico, trate a pasta HIST depois, como melhoria. A primeira carga baixa vários arquivos grandes: rode-a no seu computador, faça commit dos parquets já filtrados, e deixe o GitHub Actions cuidar só dos meses recentes.

### 12.3 Staging

**`transform/models/staging/stg_cvm__inf_diario.sql`**

```sql
select
    cnpj_fundo_classe                                  as cnpj,
    coalesce(id_subclasse, '')                         as id_subclasse,
    tp_fundo_classe                                    as tipo,
    cast(dt_comptc as date)                            as data,
    cast(vl_quota as double)                           as vl_quota,
    cast(vl_patrim_liq as double)                      as patrimonio_liquido,
    cast(captc_dia as double)                          as captacao,
    cast(resg_dia as double)                           as resgate,
    cast(nr_cotst as integer)                          as cotistas
from {{ source('cvm', 'inf_diario') }}
qualify row_number() over (
    partition by cnpj_fundo_classe, coalesce(id_subclasse, ''), dt_comptc
    order by extraido_em desc
) = 1
```

O `qualify` elimina duplicatas e fica com a versão mais recente de cada registro. Confira no dicionário de dados se DT_COMPTC vem no formato aaaa-mm-dd; se vier em outro formato, use strptime.

### 12.4 Métricas dos fundos

| Métrica | Fórmula | O que mostra |
|---|---|---|
| Retorno diário | cota_t / cota_t−1 − 1 | Base para todas as outras |
| Retorno acumulado | exp(Σ ln(1 + r_t)) − 1 | Quanto o fundo rendeu no período |
| % do CDI | retorno acumulado do fundo / CDI acumulado | A métrica que o mercado usa para renda fixa |
| Volatilidade anual | desvio-padrão(r_t) × √252 | Risco do fundo |
| Drawdown | cota_t / max(cota até t) − 1 | Maior queda desde o pico |
| Sharpe (simplificado) | (retorno anual − CDI anual) / volatilidade anual | Retorno por unidade de risco |

**`transform/models/marts/fct_fundos_diario.sql`**

```sql
with cotas as (
    select
        f.cnpj,
        f.id_subclasse,
        f.data,
        f.vl_quota,
        f.patrimonio_liquido,
        f.vl_quota / lag(f.vl_quota) over p - 1 as ret_dia
    from {{ ref('stg_cvm__inf_diario') }} f
    window p as (partition by f.cnpj, f.id_subclasse order by f.data)
)

select
    c.cnpj,
    s.nome_curto,
    s.categoria,
    c.id_subclasse,
    c.data,
    c.vl_quota,
    c.patrimonio_liquido,
    c.ret_dia,
    i.cdi_dia,
    exp(sum(ln(1 + coalesce(c.ret_dia, 0))) over a) - 1  as ret_acum,
    exp(sum(ln(1 + coalesce(i.cdi_dia, 0))) over a) - 1  as cdi_acum,
    c.vl_quota / max(c.vl_quota) over a - 1              as drawdown
from cotas c
join {{ ref('fundos_selecionados') }} s on s.cnpj = c.cnpj
left join {{ ref('fct_indicadores_diarios') }} i using (data)
window a as (
    partition by c.cnpj, c.id_subclasse
    order by c.data
    rows between unbounded preceding and current row
)
```

**`transform/models/marts/fct_fundos_resumo.sql`**

```sql
select
    cnpj,
    nome_curto,
    categoria,
    id_subclasse,
    min(data)                                   as inicio,
    max(data)                                   as fim,
    arg_max(ret_acum, data)                     as retorno_acumulado,
    arg_max(cdi_acum, data)                     as cdi_acumulado,
    arg_max(ret_acum, data) / nullif(arg_max(cdi_acum, data), 0) as pct_cdi,
    stddev_samp(ret_dia) * sqrt(252)            as volatilidade_anual,
    min(drawdown)                               as max_drawdown,
    arg_max(patrimonio_liquido, data)           as pl_atual
from {{ ref('fct_fundos_diario') }}
group by all
```

> **Cuidado com a interpretação**
>
> O % do CDI calculado por divisão de retornos acumulados é a convenção de mercado, mas pode enganar quando o retorno é negativo. Comente isso no README e no dashboard: mostra que você entende a métrica, não só a calcula.

## 13. Fase 6: dashboard em Streamlit

### 13.1 Páginas sugeridas

| Página | Conteúdo |
|---|---|
| Indicadores | Cartões com Selic meta, IPCA 12m, CDI 12m, juro real e dólar. Gráfico de IPCA 12m versus CDI 12m. Gráfico da meta Selic ao longo do tempo. |
| Fundos | Seleção de fundos. Retorno acumulado versus CDI, drawdown e tabela-resumo com % do CDI, volatilidade e máximo drawdown. |
| Sobre o pipeline | Diagrama da arquitetura, data da última atualização, link para o repositório e para a documentação do dbt. |

**`app/streamlit_app.py`** (ponto de partida)

```python
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Mercado em dados", layout="wide")

@st.cache_data(ttl=3600)
def carregar(nome: str) -> pd.DataFrame:
    return pd.read_parquet(f"data/gold/{nome}.parquet")

mensal = carregar("fct_indicadores_mensais")
diario = carregar("fct_indicadores_diarios")
ultimo = mensal.sort_values("mes").iloc[-1]
hoje = diario.dropna(subset=["selic_meta_aa"]).sort_values("data").iloc[-1]

st.title("Mercado em dados")
st.caption(f"Atualizado automaticamente. Último dado: {diario['data'].max():%d/%m/%Y}")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Selic meta", f"{hoje['selic_meta_aa']:.2%}")
c2.metric("IPCA 12 meses", f"{ultimo['ipca_12m']:.2%}")
c3.metric("CDI 12 meses", f"{ultimo['cdi_12m']:.2%}")
c4.metric("Juro real 12 meses", f"{ultimo['juro_real_12m']:.2%}")

grafico = mensal.melt(id_vars="mes", value_vars=["ipca_12m", "cdi_12m"],
                      var_name="indicador", value_name="valor")
fig = px.line(grafico, x="mes", y="valor", color="indicador",
              labels={"mes": "", "valor": "Acumulado em 12 meses"})
fig.update_yaxes(tickformat=".0%")
st.plotly_chart(fig, use_container_width=True)

fundos = carregar("fct_fundos_diario")
escolhidos = st.multiselect("Fundos", sorted(fundos["nome_curto"].unique()))
if escolhidos:
    sel = fundos[fundos["nome_curto"].isin(escolhidos)]
    fig2 = px.line(sel, x="data", y="ret_acum", color="nome_curto",
                   labels={"data": "", "ret_acum": "Retorno acumulado"})
    fig2.update_yaxes(tickformat=".0%")
    st.plotly_chart(fig2, use_container_width=True)
    st.dataframe(carregar("fct_fundos_resumo").query("nome_curto in @escolhidos"))
```

### 13.2 Deploy

1. Entre em share.streamlit.io com a conta do GitHub.
2. Escolha o repositório, a branch main e o arquivo app/streamlit_app.py.
3. Como o app lê os parquets do próprio repositório, cada commit do GitHub Actions atualiza o dashboard.
4. Coloque o link do app no README, no LinkedIn (seção Projetos) e no currículo.

## 14. Fase 7: documentação, LinkedIn e currículo

### 14.1 README

O README é a primeira coisa que o recrutador vê. Estrutura sugerida:

1. **Título e selos**: status do workflow, Python, dbt, link do dashboard.
2. **Resumo em 2 linhas**: o que o pipeline faz e para quê.
3. **Diagrama da arquitetura** (imagem em docs/arquitetura.png; dá para fazer no Excalidraw).
4. **Fontes de dados** com links oficiais.
5. **Decisões técnicas**: por que DuckDB, por que parquet, por que GitHub Actions, como funciona a carga incremental.
6. **Qualidade de dados**: lista dos testes e o que cada um protege.
7. **Como rodar localmente**: comandos copiáveis.
8. **Resultados**: 2 ou 3 gráficos e o que eles mostram.
9. **Limitações e próximos passos**: ser honesto sobre limites conta ponto.

### 14.2 Documentação do dbt

**PowerShell (Windows)**

```powershell
dbt docs generate --project-dir transform --profiles-dir transform
dbt docs serve    --project-dir transform --profiles-dir transform
```

Tire um print do grafo de linhagem (lineage graph) e coloque no README. Ele mostra visualmente o caminho bronze, silver e gold.

### 14.3 Plano de posts no LinkedIn (1 por semana)

| Quando | Tema do post | Imagem |
|---|---|---|
| Semana 4 | Construí um pipeline que atualiza sozinho os dados da Selic, CDI e IPCA todo dia. Como funciona a carga incremental e o limite de 10 anos da API do BC. | Diagrama da arquitetura |
| Semana 7 | Dashboard: quanto rendeu o juro real nos últimos anos e quais fundos bateram o CDI. | Print do dashboard |
| Semana 8 | Testes de dados com dbt: o bug da data em texto que quase quebrou a carga incremental. | Grafo de linhagem do dbt |
| Semana 9 | Quando a fonte muda o schema: como tratei a renomeação de colunas da CVM. | Antes e depois das colunas |

Escreva os posts com as suas palavras e com o que deu errado no caminho. Post que conta um problema real e a solução tem cara de gente, não de IA.

### 14.4 Currículo

Exemplo de linha para a seção de projetos (adapte ao seu padrão de currículo):

> **Pipeline de Dados do Mercado Financeiro**
>
> Pipeline ELT diário com dados do Banco Central e da CVM: ingestão incremental em Python, arquitetura medalhão com DuckDB e dbt, testes automatizados de qualidade, orquestração com GitHub Actions e dashboard público em Streamlit com indicadores (IPCA, CDI, juro real) e métricas de fundos (% do CDI, volatilidade, drawdown).

## 15. Armadilhas comuns

| Problema | Sintoma | Solução |
|---|---|---|
| Data como texto | Máximo da data errado, carga incremental pula ou repete dias | Sempre converter dd/MM/aaaa para data antes de comparar |
| Limite de 10 anos da API | Erro ao pedir histórico longo | Dividir em janelas (função janelas) |
| Janela sem dados | Erro 404 em período sem registro (ex.: IPCA de poucos dias) | Tratar 404 como resultado vazio, como no código |
| Percentual versus decimal | Juro real de 1000% | Converter para decimal na staging e testar faixas |
| Feriados | Dias sem CDI quebram junções | Usar as datas do CDI como calendário de dias úteis |
| Encoding da CVM | Acentos estranhos ou erro de leitura | encoding="latin-1" e sep=";" |
| Mudança de colunas da CVM | KeyError em CNPJ_FUNDO | Dicionário RENOMEAR antes de filtrar |
| Subclasses de fundos | Cotas duplicadas na mesma data | Particionar por cnpj e id_subclasse |
| Cron em UTC | Pipeline rodando de madrugada | Somar 3 horas ao horário de Brasília no cron |
| Arquivo .duckdb no Git | Repositório pesado e conflitos | Colocar no .gitignore e recriar a cada execução |
| Excesso de requisições | Erro 429 ou 403 da fonte | Esperar entre tentativas e não rodar em loop |

## 16. Como apresentar o projeto em entrevista

Perguntas prováveis e o caminho da resposta:

| Pergunta | Como responder |
|---|---|
| Por que DuckDB e não PostgreSQL? | Carga analítica, volume pequeno e nenhum servidor para manter. O dbt deixa trocar de banco mudando só o profile. |
| Como você garante que não duplica dados? | Carga incremental a partir da última data, deduplicação pela chave na bronze e teste de unicidade no dbt. |
| O que acontece se a API cair? | Retentativas com espera crescente. Se falhar de vez, o workflow fica vermelho, nada é publicado e a próxima execução recupera o período perdido. |
| Como lidou com mudança de schema? | Mapeamento das colunas antigas para as novas na ingestão, antes de gravar a bronze. |
| Por que separar em camadas? | Rastreabilidade e reprocessamento: a bronze é imutável, então qualquer erro de lógica é corrigido rodando o dbt de novo. |
| O que você melhoraria? | Orquestrador com Airflow ou Prefect, banco em nuvem (MotherDuck ou BigQuery), alertas no Slack e contratos de dados. |

> **Seu diferencial**
>
> Você é de estatística. Fale das métricas: por que acumular com logaritmos, por que anualizar a volatilidade com √252, o cuidado com o % do CDI negativo. Engenheiro de dados que entende o que os números significam é raro.

## 17. Extensões para depois

| Extensão | O que mostra | Esforço |
|---|---|---|
| Prefect ou Airflow local | Orquestrador de mercado, com DAGs e retentativas | Médio |
| Docker e docker-compose | Ambiente reproduzível | Baixo a médio |
| MotherDuck ou BigQuery | Data warehouse em nuvem | Médio |
| CI com dbt em pull request | Testes rodando antes do merge | Baixo |
| Alertas no Telegram ou Slack | Monitoramento | Baixo |
| Previsão do IPCA (ARIMA ou Prophet) | Junta engenharia e estatística | Médio |
| Mais fontes: Tesouro Direto, B3 | Escalar o pipeline com novas fontes | Médio |

## 18. Checklist final

- [ ] Repositório público com histórico de commits organizado
- [ ] Ingestão do BCB incremental, idempotente e com retentativas
- [ ] Testes unitários com pytest passando
- [ ] Modelos staging e marts no dbt
- [ ] Testes do dbt (unicidade, nulos, faixas, atualização)
- [ ] GitHub Actions rodando todo dia útil, com selo no README
- [ ] Ingestão da CVM com tratamento da mudança de colunas
- [ ] Métricas de fundos validadas manualmente em pelo menos um fundo
- [ ] IPCA 12 meses conferido com o valor oficial
- [ ] Dashboard publicado no Streamlit Cloud
- [ ] README completo com diagrama, decisões e limitações
- [ ] Grafo de linhagem do dbt no README
- [ ] Projeto na seção Projetos do LinkedIn
- [ ] Posts publicados no ritmo de 1 por semana
- [ ] Linha do projeto no currículo

Bom projeto, Nei. Comece pela semana 1 e publique a versão mínima antes de buscar a perfeição.
