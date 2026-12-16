# Pipeline de Dados do Mercado Financeiro

[![pipeline-diario](https://github.com/nei-jr/pipeline-mercado-financeiro/actions/workflows/pipeline.yml/badge.svg)](https://github.com/nei-jr/pipeline-mercado-financeiro/actions/workflows/pipeline.yml)

Pipeline ELT que coleta, todo dia útil, Selic, CDI, IPCA e dólar da API do Banco Central (SGS) e o
informe diário de 15 fundos de investimento da CVM.
A ingestão é incremental em Python, a arquitetura é medalhão com DuckDB e dbt, os dados passam por
testes de qualidade e a orquestração é feita com GitHub Actions. O resultado aparece no
**Bateu o CDI?**, um dashboard em Streamlit.

> Em construção. Próxima etapa: publicar o dashboard e completar a documentação.
> O plano completo está em [docs/roteiro.md](docs/roteiro.md).

## Como rodar localmente (Windows / PowerShell)

```powershell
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

## Limitações

- **Viés de sobrevivência:** a lista tem só fundos ativos hoje e com histórico desde 2021. Os que
  fecharam no caminho ficam de fora, o que favorece os resultados.
- **% do CDI:** é a convenção de mercado, mas perde o sentido quando o retorno do fundo é negativo.
- **Sharpe em renda fixa:** com volatilidade próxima de zero, o índice fica exagerado.
- **Uso:** os dados servem para estudo e não são recomendação de investimento.
