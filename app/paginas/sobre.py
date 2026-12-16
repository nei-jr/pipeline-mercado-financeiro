import streamlit as st

from comum import REPOSITORIO, TINTAS, carregar, modo

mensal = carregar("fct_indicadores_mensais", "mes")
diario = carregar("fct_indicadores_diarios", "data")
fundos = carregar("fct_fundos_diario", "data")

st.title("Sobre o pipeline")
st.write(
    "Todo dia útil, às 19h17, este pipeline coleta dados do Banco Central e da CVM, limpa, calcula os "
    "indicadores, testa a qualidade e publica o resultado aqui. Se um teste falha, nada é publicado."
)

st.subheader("Último dado disponível")
juros, inflacao, informe = st.columns(3)
juros.metric("Juros e câmbio", f"{diario['data'].max():%d/%m/%Y}")
inflacao.metric("IPCA", f"{mensal['mes'].max():%m/%Y}")
informe.metric("Fundos", f"{fundos['data'].max():%d/%m/%Y}")

st.subheader("Arquitetura")
tinta = TINTAS[modo()]
st.graphviz_chart(
    f"""
digraph {{
    rankdir=LR
    bgcolor="transparent"
    node [shape=box, style=rounded, color="{tinta['eixo']}", fontcolor="{tinta['texto']}",
          fontname="sans-serif", margin="0.2,0.12"]
    edge [color="{tinta['texto']}"]
    bcb [label="Banco Central\\nAPI SGS"]
    cvm [label="CVM\\nInforme diário"]
    bronze [label="Bronze\\nparquet bruto"]
    silver [label="Silver\\nstaging no dbt"]
    gold [label="Gold\\nmarts no dbt"]
    painel [label="Dashboard\\nStreamlit"]
    bcb -> bronze
    cvm -> bronze
    bronze -> silver -> gold -> painel
}}
""",
    width="stretch",
)
st.markdown(
    """
- **Ingestão:** Python, incremental e com novas tentativas em caso de falha.
- **Transformação e testes:** DuckDB e dbt.
- **Orquestração:** GitHub Actions, de segunda a sexta.
"""
)
st.link_button("Ver o código no GitHub", REPOSITORIO, icon=":material/code:")
