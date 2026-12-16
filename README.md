# Pipeline de Dados do Mercado Financeiro

[![pipeline-diario](https://github.com/nei-jr/pipeline-mercado-financeiro/actions/workflows/pipeline.yml/badge.svg)](https://github.com/nei-jr/pipeline-mercado-financeiro/actions/workflows/pipeline.yml)

Pipeline ELT que coleta, todo dia útil, Selic, CDI, IPCA e dólar da API do Banco Central (SGS).
A ingestão é incremental em Python, a arquitetura é medalhão com DuckDB e dbt, os dados passam por
testes de qualidade e a orquestração é feita com GitHub Actions.

> Em construção. Próximas etapas: fundos de investimento da CVM e dashboard em Streamlit.
> O plano completo está em [docs/roteiro.md](docs/roteiro.md).

## Como rodar localmente (Windows / PowerShell)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

pytest -q
python -m ingestao.bcb
dbt deps --project-dir transform --profiles-dir transform
dbt build --project-dir transform --profiles-dir transform
python -m ingestao.exportar_gold
```
