import pandas as pd
import streamlit as st

from comum import carregar, grafico_linhas, numero, pct, pontos, tabela

PERIODOS = {"1 ano": 1, "3 anos": 3, "5 anos": 5, "Tudo": None}

mensal = carregar("fct_indicadores_mensais", "mes")
diario = carregar("fct_indicadores_diarios", "data")
atual, anterior = mensal.iloc[-1], mensal.iloc[-2]
hoje = diario.iloc[-1]

st.title("Juros, inflação e dólar")
st.caption(
    f"Juros e câmbio até {hoje['data']:%d/%m/%Y}. "
    f"Acumulados em 12 meses até {atual['mes']:%m/%Y}, com variação em relação ao mês anterior. "
    "Fonte: Banco Central (SGS)."
)

cartoes = st.columns(5)
cartoes[0].metric("Meta Selic ao ano", pct(hoje["selic_meta_aa"]))
for cartao, rotulo, coluna in zip(
    cartoes[1:4],
    ["IPCA em 12 meses", "CDI em 12 meses", "Juro real em 12 meses"],
    ["ipca_12m", "cdi_12m", "juro_real_12m"],
):
    cartao.metric(
        rotulo,
        pct(atual[coluna]),
        pontos(atual[coluna] - anterior[coluna]),
        delta_color="off",
    )
cartoes[4].metric(
    "Dólar (PTAX venda)",
    f"R$ {numero(hoje['dolar_venda'], 4)}",
    f"{pct(hoje['dolar_var_dia'])} no dia",
    delta_color="off",
)

periodo = st.segmented_control("Período dos gráficos", PERIODOS, default="5 anos") or "5 anos"
if PERIODOS[periodo]:
    inicio = hoje["data"] - pd.DateOffset(years=PERIODOS[periodo])
    mensal = mensal[mensal["mes"] >= inicio]
    diario = diario[diario["data"] >= inicio]
por_mes = mensal.set_index("mes")
por_dia = diario.set_index("data")

esquerda, direita = st.columns(2, gap="large")
with esquerda:
    st.subheader("CDI e IPCA acumulados em 12 meses")
    grafico_linhas({"CDI": por_mes["cdi_12m"], "IPCA": por_mes["ipca_12m"]})
    st.subheader("Meta Selic ao ano")
    grafico_linhas({"Meta Selic": por_dia["selic_meta_aa"]}, degrau=True)
with direita:
    st.subheader("Juro real em 12 meses")
    grafico_linhas({"Juro real": por_mes["juro_real_12m"]})
    st.subheader("Dólar (PTAX venda)")
    grafico_linhas({"Dólar": por_dia["dolar_venda"]}, percentual=False)

st.caption("Juro real é o CDI descontado do IPCA: (1 + CDI) / (1 + IPCA) − 1.")

with st.expander("Ver os dados em tabela"):
    mensais, diarios = st.tabs(["Mensais", "Diários"])
    with mensais:
        tabela(
            mensal.sort_values("mes", ascending=False).rename(
                columns={
                    "mes": "Mês",
                    "ipca_mes": "IPCA no mês",
                    "cdi_mes": "CDI no mês",
                    "ipca_12m": "IPCA 12 meses",
                    "cdi_12m": "CDI 12 meses",
                    "juro_real_12m": "Juro real 12 meses",
                }
            ),
            {
                "Mês": "{:%m/%Y}",
                "IPCA no mês": pct,
                "CDI no mês": pct,
                "IPCA 12 meses": pct,
                "CDI 12 meses": pct,
                "Juro real 12 meses": pct,
            },
        )
    with diarios:
        tabela(
            diario[["data", "selic_meta_aa", "dolar_venda", "dolar_var_dia"]]
            .sort_values("data", ascending=False)
            .rename(
                columns={
                    "data": "Data",
                    "selic_meta_aa": "Meta Selic",
                    "dolar_venda": "Dólar (R$)",
                    "dolar_var_dia": "Variação do dólar",
                }
            ),
            {
                "Data": "{:%d/%m/%Y}",
                "Meta Selic": pct,
                "Dólar (R$)": lambda v: numero(v, 4),
                "Variação do dólar": pct,
            },
        )
