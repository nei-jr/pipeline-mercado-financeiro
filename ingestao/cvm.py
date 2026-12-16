"""Ingestão do informe diário de fundos (CVM) para a camada bronze.

Cada mês vira um parquet em data/bronze/cvm/inf_diario/, só com os fundos listados em
transform/seeds/fundos_selecionados.csv e com os valores em texto, como vieram da fonte.

Os dois meses mais recentes são baixados de novo a cada execução, porque a CVM publica
correções; os anteriores ficam congelados. Ao incluir um fundo na lista, apague os
parquets e rode a carga completa para trazer o histórico dele.
"""

import io
import time
import zipfile
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import requests

URL = "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_{mes}.zip"
HEADERS = {"User-Agent": "pipeline-mercado-financeiro/1.0"}
INICIO_PADRAO = date(2021, 1, 1)
SEED = Path("transform/seeds/fundos_selecionados.csv")
BRONZE = Path("data/bronze/cvm/inf_diario")
MESES_REABERTOS = 2
RENOMEAR = {"CNPJ_FUNDO": "CNPJ_FUNDO_CLASSE", "TP_FUNDO": "TP_FUNDO_CLASSE"}
COLUNAS = [
    "TP_FUNDO_CLASSE",
    "CNPJ_FUNDO_CLASSE",
    "ID_SUBCLASSE",
    "DT_COMPTC",
    "VL_TOTAL",
    "VL_QUOTA",
    "VL_PATRIM_LIQ",
    "CAPTC_DIA",
    "RESG_DIA",
    "NR_COTST",
]


def meses(inicio: date, fim: date) -> list[str]:
    """Lista os meses de inicio a fim no formato aaaamm."""
    return [f"{p:%Y%m}" for p in pd.period_range(inicio, fim, freq="M")]


def baixar(mes: str, tentativas: int = 4) -> bytes | None:
    """Baixa o ZIP do mês. Devolve None quando o arquivo ainda não foi publicado (404)."""
    for tentativa in range(1, tentativas + 1):
        try:
            resp = requests.get(URL.format(mes=mes), headers=HEADERS, timeout=120)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.content
        except requests.RequestException:
            if tentativa == tentativas:
                raise
            time.sleep(2**tentativa)


def padronizar(df: pd.DataFrame) -> pd.DataFrame:
    """Leva os arquivos antigos e novos ao mesmo conjunto de colunas.

    Com a Resolução CVM 175, CNPJ_FUNDO e TP_FUNDO ganharam o sufixo _CLASSE e surgiu a
    coluna ID_SUBCLASSE, que fica vazia nos arquivos anteriores à mudança.
    """
    df = df.rename(columns=RENOMEAR)
    if "ID_SUBCLASSE" not in df.columns:
        df["ID_SUBCLASSE"] = None
    return df[COLUNAS].astype("str")


def extrair(conteudo: bytes, cnpjs: set[str]) -> pd.DataFrame:
    """Lê os CSVs do ZIP e fica só com os fundos selecionados."""
    partes = []
    with zipfile.ZipFile(io.BytesIO(conteudo)) as pacote:
        for nome in pacote.namelist():
            with pacote.open(nome) as arquivo:
                df = padronizar(pd.read_csv(arquivo, sep=";", encoding="latin-1", dtype=str))
            partes.append(df[df["CNPJ_FUNDO_CLASSE"].isin(cnpjs)])
    return (
        pd.concat(partes)
        .sort_values(["CNPJ_FUNDO_CLASSE", "ID_SUBCLASSE", "DT_COMPTC"])
        .reset_index(drop=True)
    )


def atualizar(mes: str, cnpjs: set[str], recente: bool) -> int:
    """Grava o parquet do mês se houver novidade e devolve quantas linhas foram gravadas."""
    destino = BRONZE / f"inf_diario_{mes}.parquet"
    if destino.exists() and not recente:
        return 0

    conteudo = baixar(mes)
    if conteudo is None:
        if recente:
            return 0
        raise FileNotFoundError(f"A CVM não tem o informe diário de {mes}")

    novo = extrair(conteudo, cnpjs)
    if novo.empty:
        return 0
    if destino.exists() and novo.equals(pd.read_parquet(destino)[COLUNAS]):
        return 0

    BRONZE.mkdir(parents=True, exist_ok=True)
    novo.assign(extraido_em=datetime.now().isoformat(timespec="seconds")).to_parquet(
        destino, index=False
    )
    return len(novo)


def main(inicio: date = INICIO_PADRAO, hoje: date | None = None) -> None:
    cnpjs = set(pd.read_csv(SEED, dtype=str)["cnpj"])
    lista = meses(inicio, hoje or date.today())
    recentes = lista[-MESES_REABERTOS:]
    for mes in lista:
        linhas = atualizar(mes, cnpjs, mes in recentes)
        if linhas or mes in recentes:
            print(f"{mes}: {linhas} linhas gravadas")


if __name__ == "__main__":
    main()
