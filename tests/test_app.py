from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from comum import numero, pct, pontos

APP = Path(__file__).resolve().parents[1] / "app"


@pytest.mark.parametrize("arquivo", ["streamlit_app.py", *(
    f"paginas/{nome}.py" for nome in ("indicadores", "fundos", "sobre")
)])
def test_pagina_abre_sem_erro(arquivo):
    tela = AppTest.from_file(str(APP / arquivo), default_timeout=30).run()
    assert not tela.exception
    assert tela.title


def test_sem_fundo_escolhido_mostra_aviso():
    tela = AppTest.from_file(str(APP / "paginas/fundos.py"), default_timeout=30).run()
    tela.button_group(key="fundos_Multimercado").set_value([]).run()
    assert not tela.exception
    assert "Escolha pelo menos um fundo" in tela.info[0].value


def test_formatos_em_portugues():
    assert numero(1234567.891) == "1.234.567,89"
    assert numero(float("nan")) == "–"
    assert pct(0.1415) == "14,15%"
    assert pontos(-0.0009) == "-0,09 p.p."
