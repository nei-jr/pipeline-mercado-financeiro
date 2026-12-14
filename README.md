# Pipeline de Dados do Mercado Financeiro

Pipeline ELT diário com dados do Banco Central (API SGS) e da CVM (informe diário de fundos):
ingestão incremental em Python, arquitetura medalhão com DuckDB e dbt, testes de qualidade de dados,
orquestração com GitHub Actions e dashboard em Streamlit.

> Em construção. O plano completo está em [docs/roteiro.md](docs/roteiro.md).

## Como rodar localmente (Windows / PowerShell)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
