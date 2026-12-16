import streamlit as st

from comum import CORES, carregar, grafico_linhas, modo, numero, pct, tabela

CATEGORIAS = ["Renda fixa", "Multimercado", "Ações"]

diario = carregar("fct_fundos_diario", "data")
resumo = carregar("fct_fundos_resumo", "fim")

acima = int((resumo["retorno_acumulado"] > resumo["cdi_acumulado"]).sum())

st.title("Bateu o CDI?")
st.markdown(
    f"**{acima} de {len(resumo)} fundos** renderam mais que o CDI desde {diario['data'].min():%m/%Y}."
)
st.caption(
    f"Dados de {diario['data'].min():%d/%m/%Y} a {diario['data'].max():%d/%m/%Y}. "
    "Fonte: informe diário da CVM. Não é recomendação de investimento."
)

categoria = (
    st.segmented_control("Categoria", CATEGORIAS, default="Multimercado") or "Multimercado"
)
nomes = sorted(resumo.loc[resumo["categoria"] == categoria, "nome_curto"])
cores = dict(zip(nomes, CORES[modo()]))
escolhidos = st.pills(
    "Fundos", nomes, default=nomes, selection_mode="multi", key=f"fundos_{categoria}"
)

if not escolhidos:
    st.info("Escolha pelo menos um fundo para ver os gráficos.")
    st.stop()

selecao = diario[diario["nome_curto"].isin(escolhidos)]
retornos = selecao.pivot(index="data", columns="nome_curto", values="ret_acum")
quedas = selecao.pivot(index="data", columns="nome_curto", values="drawdown")
cdi = selecao.groupby("data")["cdi_acum"].max()

st.subheader("Retorno acumulado")
grafico_linhas({nome: retornos[nome].dropna() for nome in escolhidos}, cores, ("CDI", cdi))

st.subheader("Queda em relação ao pico (drawdown)")
grafico_linhas({nome: quedas[nome].dropna() for nome in escolhidos}, cores)

st.subheader("Resumo do período")
tabela(
    resumo[resumo["nome_curto"].isin(escolhidos)]
    .sort_values("retorno_acumulado", ascending=False)
    .rename(
        columns={
            "nome_curto": "Fundo",
            "retorno_acumulado": "Retorno",
            "cdi_acumulado": "CDI",
            "pct_cdi": "% do CDI",
            "retorno_anual": "Retorno ao ano",
            "volatilidade_anual": "Volatilidade ao ano",
            "sharpe": "Sharpe",
            "max_drawdown": "Maior queda",
            "pl_atual": "Patrimônio (R$ milhões)",
        }
    )[
        [
            "Fundo",
            "Retorno",
            "CDI",
            "% do CDI",
            "Retorno ao ano",
            "Volatilidade ao ano",
            "Sharpe",
            "Maior queda",
            "Patrimônio (R$ milhões)",
        ]
    ],
    {
        "Retorno": pct,
        "CDI": pct,
        "% do CDI": lambda v: pct(v, 1),
        "Retorno ao ano": pct,
        "Volatilidade ao ano": pct,
        "Sharpe": numero,
        "Maior queda": pct,
        "Patrimônio (R$ milhões)": lambda v: numero(v / 1e6, 0),
    },
)

with st.expander("Como ler estes números"):
    st.markdown(
        """
- **% do CDI:** retorno do fundo dividido pelo CDI do mesmo período. É a convenção de mercado, mas
  perde o sentido quando o retorno é negativo.
- **Volatilidade:** desvio-padrão dos retornos diários, anualizado pela raiz de 252 dias úteis.
- **Sharpe:** retorno acima do CDI por unidade de risco. Em renda fixa, a volatilidade próxima de zero
  deixa o índice exagerado.
- **Viés de sobrevivência:** só entram fundos ativos hoje. Os que fecharam no caminho ficam de fora, o
  que favorece os resultados.
"""
    )
