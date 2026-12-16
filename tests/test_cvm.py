import io
import zipfile
from datetime import date

import pandas as pd
import pytest
import requests

from ingestao import cvm

CNPJ = "00.000.000/0001-00"
ANTIGO = (
    "TP_FUNDO;CNPJ_FUNDO;DT_COMPTC;VL_TOTAL;VL_QUOTA;VL_PATRIM_LIQ;CAPTC_DIA;RESG_DIA;NR_COTST\n"
    f"FI;{CNPJ};2021-01-04;10.00;1.500000;10.00;0.00;0.00;7\n"
    "FI;99.999.999/0001-99;2021-01-04;10.00;2.000000;10.00;0.00;0.00;7\n"
)
NOVO = (
    "TP_FUNDO_CLASSE;CNPJ_FUNDO_CLASSE;ID_SUBCLASSE;DT_COMPTC;VL_TOTAL;VL_QUOTA;"
    "VL_PATRIM_LIQ;CAPTC_DIA;RESG_DIA;NR_COTST\n"
    f"CLASSES - FIF;{CNPJ};ABC123;2026-12-01;10.00;1.900000;10.00;0.00;0.00;7\n"
)


def compactar(csv: str) -> bytes:
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as pacote:
        pacote.writestr("informe.csv", csv.encode("latin-1"))
    return memoria.getvalue()


@pytest.fixture
def bronze(tmp_path, monkeypatch):
    monkeypatch.setattr(cvm, "BRONZE", tmp_path)
    return tmp_path


def test_meses_atravessam_a_virada_do_ano():
    assert cvm.meses(date(2025, 11, 20), date(2026, 2, 1)) == [
        "202511",
        "202512",
        "202601",
        "202602",
    ]


def test_schemas_antigo_e_novo_ficam_iguais():
    antigo = cvm.extrair(compactar(ANTIGO), {CNPJ})
    novo = cvm.extrair(compactar(NOVO), {CNPJ})
    assert list(antigo.columns) == list(novo.columns) == cvm.COLUNAS
    assert antigo.dtypes.equals(novo.dtypes)
    assert antigo["ID_SUBCLASSE"].isna().all()
    assert novo.loc[0, "ID_SUBCLASSE"] == "ABC123"


def test_extrair_filtra_fundos_e_mantem_texto():
    df = cvm.extrair(compactar(ANTIGO), {CNPJ})
    assert df["CNPJ_FUNDO_CLASSE"].tolist() == [CNPJ]
    assert df.loc[0, "VL_QUOTA"] == "1.500000"


def test_mes_recente_so_e_regravado_quando_muda(bronze, monkeypatch):
    monkeypatch.setattr(cvm, "baixar", lambda mes: compactar(NOVO))
    assert cvm.atualizar("202612", {CNPJ}, recente=True) == 1
    assert cvm.atualizar("202612", {CNPJ}, recente=True) == 0

    monkeypatch.setattr(cvm, "baixar", lambda mes: compactar(NOVO.replace("1.900000", "1.910000")))
    assert cvm.atualizar("202612", {CNPJ}, recente=True) == 1
    df = pd.read_parquet(bronze / "inf_diario_202612.parquet")
    assert df["VL_QUOTA"].tolist() == ["1.910000"]


def test_mes_antigo_gravado_nao_e_baixado_de_novo(bronze, monkeypatch):
    monkeypatch.setattr(cvm, "baixar", lambda mes: compactar(ANTIGO))
    assert cvm.atualizar("202101", {CNPJ}, recente=False) == 1
    monkeypatch.setattr(cvm, "baixar", lambda mes: pytest.fail("não deveria baixar"))
    assert cvm.atualizar("202101", {CNPJ}, recente=False) == 0


def test_arquivo_ausente_so_e_aceito_em_mes_recente(bronze, monkeypatch):
    monkeypatch.setattr(cvm, "baixar", lambda mes: None)
    assert cvm.atualizar("202612", {CNPJ}, recente=True) == 0
    assert list(bronze.iterdir()) == []
    with pytest.raises(FileNotFoundError):
        cvm.atualizar("202101", {CNPJ}, recente=False)


def test_baixar_tenta_de_novo_e_depois_desiste(monkeypatch):
    esperas = []
    monkeypatch.setattr(cvm.time, "sleep", esperas.append)

    def sem_rede(*args, **kwargs):
        raise requests.ConnectionError("sem rede")

    monkeypatch.setattr(cvm.requests, "get", sem_rede)
    with pytest.raises(requests.ConnectionError):
        cvm.baixar("202612")
    assert esperas == [2, 4, 8]
