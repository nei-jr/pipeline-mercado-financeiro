from datetime import date

import pandas as pd
import pytest
import requests

from ingestao import bcb
from ingestao.bcb import janelas, ultima_data


def test_janelas_cobrem_o_periodo_sem_buracos():
    partes = list(janelas(date(2010, 1, 1), date(2026, 12, 1)))
    assert partes[0][0] == date(2010, 1, 1)
    assert partes[-1][1] == date(2026, 12, 1)
    for (_, fim), (inicio, _) in zip(partes, partes[1:]):
        assert (inicio - fim).days == 1


def test_janelas_respeitam_limite_de_10_anos():
    for inicio, fim in janelas(date(2000, 1, 1), date(2026, 12, 1)):
        assert (fim - inicio).days < 3650


def test_janela_de_um_dia():
    assert list(janelas(date(2026, 1, 5), date(2026, 1, 5))) == [
        (date(2026, 1, 5), date(2026, 1, 5))
    ]


def test_ultima_data_le_formato_brasileiro():
    df = pd.DataFrame({"data": ["31/01/2026", "02/02/2026", "15/01/2026"]})
    assert ultima_data(df) == date(2026, 2, 2)


def test_ultima_data_vazio():
    assert ultima_data(pd.DataFrame()) is None


@pytest.fixture
def api_falsa(tmp_path, monkeypatch):
    """Substitui a API por uma série diária fixa e grava a bronze numa pasta temporária."""
    serie = pd.DataFrame(
        {
            "data": [d.strftime("%d/%m/%Y") for d in pd.date_range("2025-01-01", "2025-01-10")],
            "valor": "0.05",
        }
    )
    chamadas = []

    def buscar_falso(codigo, inicio, fim, tentativas=4):
        chamadas.append((inicio, fim))
        datas = pd.to_datetime(serie["data"], format="%d/%m/%Y").dt.date
        return serie[(datas >= inicio) & (datas <= fim)].reset_index(drop=True)

    monkeypatch.setattr(bcb, "buscar", buscar_falso)
    monkeypatch.setattr(bcb, "BRONZE", tmp_path)
    monkeypatch.setattr(bcb, "INICIO_PADRAO", date(2025, 1, 1))
    return chamadas


def test_carga_incremental_e_idempotente(api_falsa, tmp_path):
    assert bcb.atualizar("cdi", 12, hoje=date(2025, 1, 5)) == 5
    # Segunda execução no mesmo dia: nada novo e nenhuma duplicata.
    assert bcb.atualizar("cdi", 12, hoje=date(2025, 1, 5)) == 0
    # Dias depois: busca só a partir do dia seguinte à última data gravada.
    assert bcb.atualizar("cdi", 12, hoje=date(2025, 1, 10)) == 5
    assert api_falsa[-1][0] == date(2025, 1, 6)

    df = pd.read_parquet(tmp_path / "cdi.parquet")
    assert len(df) == 10
    assert df["data"].is_unique
    assert set(df.columns) == {"data", "valor", "codigo_serie", "extraido_em"}


def test_serie_mensal_repetida_pela_api_nao_regrava_o_arquivo(tmp_path, monkeypatch):
    # A API devolve 01/11 mesmo quando a consulta começa em 02/11.
    novembro = pd.DataFrame({"data": ["01/11/2026"], "valor": ["0.36"]})
    monkeypatch.setattr(bcb, "buscar", lambda *args, **kwargs: novembro.copy())
    monkeypatch.setattr(bcb, "BRONZE", tmp_path)
    arquivo = tmp_path / "ipca.parquet"

    assert bcb.atualizar("ipca", 433, hoje=date(2026, 11, 20)) == 1
    df = pd.read_parquet(arquivo).assign(extraido_em="carga original")
    df.to_parquet(arquivo, index=False)

    assert bcb.atualizar("ipca", 433, hoje=date(2026, 11, 21)) == 0
    assert pd.read_parquet(arquivo)["extraido_em"].tolist() == ["carga original"]


class RespostaFalsa:
    def __init__(self, status, corpo=None):
        self.status_code = status
        self._corpo = corpo

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Server Error")

    def json(self):
        return self._corpo


@pytest.fixture
def rede_falsa(monkeypatch):
    """Faz requests.get devolver uma sequência de respostas e registra as esperas."""
    esperas = []
    monkeypatch.setattr(bcb.time, "sleep", esperas.append)

    def configurar(*respostas):
        fila = list(respostas)

        def get_falso(*args, **kwargs):
            resposta = fila.pop(0)
            if isinstance(resposta, Exception):
                raise resposta
            return resposta

        monkeypatch.setattr(bcb.requests, "get", get_falso)
        return esperas

    return configurar


def test_buscar_404_vira_resultado_vazio(rede_falsa):
    esperas = rede_falsa(RespostaFalsa(404))
    df = bcb.buscar(12, date(2025, 1, 1), date(2025, 1, 2))
    assert df.empty
    assert list(df.columns) == ["data", "valor"]
    assert esperas == []


def test_buscar_tenta_de_novo_com_espera_crescente(rede_falsa):
    esperas = rede_falsa(
        RespostaFalsa(503),
        requests.ConnectionError("sem rede"),
        RespostaFalsa(200, [{"data": "02/01/2025", "valor": "0.045513"}]),
    )
    df = bcb.buscar(12, date(2025, 1, 1), date(2025, 1, 2))
    assert df.to_dict("records") == [{"data": "02/01/2025", "valor": "0.045513"}]
    assert esperas == [2, 4]


def test_buscar_desiste_depois_da_ultima_tentativa(rede_falsa):
    esperas = rede_falsa(*[RespostaFalsa(502)] * 4)
    with pytest.raises(requests.HTTPError):
        bcb.buscar(12, date(2025, 1, 1), date(2025, 1, 2))
    assert esperas == [2, 4, 8]


def test_buscar_mantem_valores_como_texto(rede_falsa):
    rede_falsa(RespostaFalsa(200, [{"data": "02/01/2025", "valor": "6.1923"}]))
    df = bcb.buscar(1, date(2025, 1, 1), date(2025, 1, 2))
    assert df.loc[0, "valor"] == "6.1923"
