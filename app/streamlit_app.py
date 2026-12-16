"""Ponto de entrada do dashboard: configura a página e o menu."""

import streamlit as st

st.set_page_config(page_title="Mercado em dados", page_icon=":material/monitoring:", layout="wide")

pagina = st.navigation(
    [
        st.Page("paginas/indicadores.py", title="Indicadores", icon=":material/monitoring:"),
        st.Page("paginas/fundos.py", title="Fundos", icon=":material/account_balance:"),
        st.Page("paginas/sobre.py", title="Sobre o pipeline", icon=":material/info:"),
    ],
    position="top",
)
pagina.run()
