"""Login de la web (AppTest, sin red): con clave, sin clave en simulado y sin clave con datos reales."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("LUKAS_DB", str(tmp_path / "t.db"))
    monkeypatch.delenv("WEB_CLAVE", raising=False)


def _at() -> AppTest:
    return AppTest.from_file(APP, default_timeout=60).run()


def test_con_clave_pide_login_y_acepta_la_correcta(monkeypatch):
    monkeypatch.setenv("WEB_CLAVE", "secreta")
    monkeypatch.setenv("BANCO_MODO", "simulado")
    at = _at()
    assert len(at.text_input) == 1
    at.text_input[0].input("mala")
    at.button[0].click().run()
    assert any("incorrecta" in e.value for e in at.error)
    at.text_input[0].input("secreta")
    at.button[0].click().run()
    assert at.session_state["web_autenticada"] is True
    assert not at.exception


def test_sin_clave_en_simulado_abre_como_siempre(monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "simulado")
    at = _at()
    assert not at.exception
    assert all(t.label != "Clave de acceso" for t in at.text_input)


def test_sin_clave_con_mcp_avisa_y_no_carga(monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "mcp")
    at = _at()
    assert any("WEB_CLAVE" in w.value for w in at.warning)
    assert "modo" not in at.session_state
