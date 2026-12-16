"""Ingestão das séries do SGS (Banco Central) para a camada bronze.

Carga incremental e idempotente: cada série vira um parquet em data/bronze/bcb/,
com os valores exatamente como vieram da API (texto), mais colunas de controle.
"""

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
COLUNAS = ["data", "valor"]
HEADERS = {"User-Agent": "pipeline-mercado-financeiro/1.0", "Accept": "application/json"}
DIAS_POR_JANELA = 3285


def janelas(inicio: date, fim: date, dias: int = DIAS_POR_JANELA):
    """Divide [inicio, fim] em janelas consecutivas, sem buracos nem sobreposição.

    A API aceita no máximo 10 anos por consulta; o padrão de cerca de 9 anos deixa folga.
    """
    atual = inicio
    while atual <= fim:
        limite = min(atual + timedelta(days=dias), fim)
        yield atual, limite
        atual = limite + timedelta(days=1)


def buscar(codigo: int, inicio: date, fim: date, tentativas: int = 4) -> pd.DataFrame:
    """Consulta uma janela da série. 404 significa período sem dados."""
    params = {
        "formato": "json",
        "dataInicial": inicio.strftime("%d/%m/%Y"),
        "dataFinal": fim.strftime("%d/%m/%Y"),
    }
    for tentativa in range(1, tentativas + 1):
        try:
            resp = requests.get(
                URL.format(codigo=codigo), params=params, headers=HEADERS, timeout=30
            )
            if resp.status_code == 404:
                return pd.DataFrame(columns=COLUNAS, dtype=str)
            resp.raise_for_status()
            return pd.DataFrame(resp.json(), columns=COLUNAS, dtype=str)
        except (requests.RequestException, ValueError):
            if tentativa == tentativas:
                raise
            time.sleep(2**tentativa)


def ultima_data(df: pd.DataFrame) -> date | None:
    """Maior data da coluna 'data' (dd/MM/aaaa), comparando como data e não como texto."""
    if df.empty:
        return None
    return pd.to_datetime(df["data"], format="%d/%m/%Y").max().date()


def atualizar(nome: str, codigo: int, hoje: date | None = None) -> int:
    """Acrescenta ao parquet da série só as datas ainda não gravadas.

    Em séries mensais a API filtra pelo mês e ignora o dia: uma consulta a partir de
    02/11 devolve 01/11 de novo. Por isso as datas já gravadas são descartadas, e o
    arquivo só é reescrito quando há novidade.
    """
    arquivo = BRONZE / f"{nome}.parquet"
    antigo = pd.read_parquet(arquivo) if arquivo.exists() else pd.DataFrame()
    ultima = ultima_data(antigo)
    inicio = ultima + timedelta(days=1) if ultima else INICIO_PADRAO
    hoje = hoje or date.today()
    if inicio > hoje:
        return 0

    partes = [buscar(codigo, a, b) for a, b in janelas(inicio, hoje)]
    novo = pd.concat(partes, ignore_index=True).drop_duplicates(subset=["data"])

    if not antigo.empty:
        novo = novo[~novo["data"].isin(antigo["data"])]
    if novo.empty:
        return 0

    novo = novo.assign(
        codigo_serie=codigo,
        extraido_em=datetime.now().isoformat(timespec="seconds"),
    )
    final = novo if antigo.empty else pd.concat([antigo, novo], ignore_index=True)

    BRONZE.mkdir(parents=True, exist_ok=True)
    final.to_parquet(arquivo, index=False)
    return len(novo)


def main():
    for nome, codigo in SERIES.items():
        linhas = atualizar(nome, codigo)
        print(f"{nome}: {linhas} linhas novas")


if __name__ == "__main__":
    main()
