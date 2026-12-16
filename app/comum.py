"""Leitura da camada gold, formatação em português e gráficos usados pelas páginas."""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

GOLD = Path(__file__).resolve().parents[1] / "data" / "gold"
REPOSITORIO = "https://github.com/nei-jr/pipeline-mercado-financeiro"
CORES = {
    "light": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"],
    "dark": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"],
}
TINTAS = {
    "light": {"texto": "#666666", "grade": "#e7e7e7", "eixo": "#c2c2c2"},
    "dark": {"texto": "#9c9c9c", "grade": "#303030", "eixo": "#474747"},
}


@st.cache_data
def _ler(caminho: str, modificado_em: int) -> pd.DataFrame:
    return pd.read_parquet(caminho)


def carregar(tabela: str, coluna_data: str) -> pd.DataFrame:
    """Lê uma tabela da gold. O cache expira sozinho quando o arquivo muda."""
    arquivo = GOLD / f"{tabela}.parquet"
    df = _ler(str(arquivo), arquivo.stat().st_mtime_ns).copy()
    df[coluna_data] = pd.to_datetime(df[coluna_data])
    return df


def modo() -> str:
    return "dark" if st.context.theme.type == "dark" else "light"


def numero(valor: float, casas: int = 2) -> str:
    if pd.isna(valor):
        return "–"
    return f"{valor:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def pct(valor: float, casas: int = 2) -> str:
    return "–" if pd.isna(valor) else f"{numero(valor * 100, casas)}%"


def pontos(valor: float) -> str:
    """Diferença entre duas taxas, em pontos percentuais e com sinal."""
    sinal = "+" if valor >= 0 else "-"
    return f"{sinal}{numero(abs(valor) * 100)} p.p."


def grafico_linhas(
    series: dict[str, pd.Series],
    cores: dict[str, str] | None = None,
    referencia: tuple[str, pd.Series] | None = None,
    percentual: bool = True,
    degrau: bool = False,
) -> None:
    """Desenha uma linha por série, indexada por data, com um único eixo vertical.

    A referência é uma série de comparação, como o CDI, e aparece tracejada e neutra.
    """
    tinta = TINTAS[modo()]
    cores = cores or dict(zip(series, CORES[modo()]))
    valor = "%{y:.2%}" if percentual else "R$ %{y:.4f}"
    fig = go.Figure()
    if referencia:
        nome, serie = referencia
        fig.add_scatter(
            x=serie.index,
            y=serie,
            name=nome,
            mode="lines",
            line={"color": tinta["texto"], "width": 1.5, "dash": "6px,4px"},
            hovertemplate=valor,
        )
    for nome, serie in series.items():
        fig.add_scatter(
            x=serie.index,
            y=serie,
            name=nome,
            mode="lines",
            line={"color": cores[nome], "width": 2, "shape": "hv" if degrau else "linear"},
            hovertemplate=valor,
        )
    fig.update_layout(
        height=360,
        margin={"l": 0, "r": 8, "t": 8, "b": 0},
        separators=",.",
        hovermode="x unified",
        showlegend=len(fig.data) > 1,
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor=tinta["eixo"],
        tickfont_color=tinta["texto"],
        tickformat="%m/%Y",
        hoverformat="%d/%m/%Y",
    )
    fig.update_yaxes(
        gridcolor=tinta["grade"],
        zerolinecolor=tinta["eixo"],
        tickfont_color=tinta["texto"],
        tickformat=".2~%" if percentual else ".2f",
        tickprefix="" if percentual else "R$ ",
    )
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})


def tabela(df: pd.DataFrame, formatos: dict) -> None:
    st.dataframe(df.style.format(formatos), hide_index=True, width="stretch")
