"""Humo de las pantallas nuevas (AppTest, sin red) y lógica de ui/datos.py."""
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

from almacen.repositorio import crear_repositorio
from ui import datos

PANTALLAS = [
    ("panorama", "render"), ("gestion", "render_cobros"), ("gestion", "render_compromisos"),
    ("gestion", "render_reglas"), ("redes_escenarios", "render_redes"),
    ("redes_escenarios", "render_escenarios"), ("gestion", "render_bitacora"), ("ajustes", "render"),
]


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 't.db'}")
    monkeypatch.setenv("BANCO_MODO", "simulado")
    monkeypatch.setenv("LLM_PROVEEDOR", "ninguno")


@pytest.mark.parametrize("modulo,fn", PANTALLAS)
def test_pantalla_abre_sin_errores(modulo, fn):
    def script(modulo, fn):
        import importlib

        from ui import estado
        estado.inicializar()
        getattr(importlib.import_module(f"ui.{modulo}"), fn)()

    at = AppTest.from_function(script, args=(modulo, fn), default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]


def test_app_importa_todas_las_pantallas():
    import app
    assert len(app.PANTALLAS) >= 15


def test_regla_invalida_muestra_error():
    def script():
        from ui import estado, gestion
        estado.inicializar()
        gestion.render_reglas()

    at = AppTest.from_function(script, default_timeout=30).run()
    at.text_input[0].set_value("abc")
    at.button[0].click().run()
    assert at.error and not at.exception


def test_regla_y_gasto_fijo_persisten_entre_sesiones():
    def script():
        from ui import estado, gestion
        estado.inicializar()
        gestion.render_reglas()

    at = AppTest.from_function(script, default_timeout=30).run()
    at.selectbox[0].set_value("colchon_usd")
    at.text_input[0].set_value("350")
    at.button[0].click().run()
    assert at.success and not at.exception

    at = AppTest.from_function(script, default_timeout=30).run()
    at.text_input[1].set_value("Arriendo")
    at.text_input[2].set_value("1200000")
    next(b for b in at.button if b.label == "Agregar gasto fijo").click().run()
    assert at.success and not at.exception

    def verificar():
        import streamlit as st
        from decimal import Decimal
        from ui import estado

        estado.inicializar()
        assert st.session_state["politica"].colchon_usd == Decimal("350")
        assert st.session_state["politica"].gastos_fijos[-1].nombre == "Arriendo"

    at = AppTest.from_function(verificar, default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]


def test_datos_agregar_y_leer(tmp_path):
    repo = crear_repositorio(f"sqlite:///{tmp_path / 'd.db'}")
    uid = datos.usuario_id(repo)
    datos.agregar_cobro(repo, uid, "Acme", "250,5", "USDC", date(2026, 12, 1))
    datos.agregar_compromiso(repo, uid, "Arriendo", "100", "USDC", date(2026, 12, 5))
    datos.agregar_meta(repo, uid, "Viaje", "500", "USDC")
    assert str(datos.cobros(repo, uid)[0].monto) == "250.5"
    assert datos.compromisos(repo, uid)[0].nombre == "Arriendo"
    assert datos.metas(repo, uid)[0].nombre == "Viaje"


def test_sesiones_web_usan_usuarios_aislados(tmp_path):
    repo = crear_repositorio(f"sqlite:///{tmp_path / 'aislamiento.db'}")
    uid_a = datos.usuario_id(repo, "web-sesion-a")
    uid_b = datos.usuario_id(repo, "web-sesion-b")
    datos.agregar_cobro(repo, uid_a, "Privado", "100", "USDC", date(2026, 12, 1))
    assert datos.cobros(repo, uid_a)
    assert datos.cobros(repo, uid_b) == []


@pytest.mark.parametrize("modo", ["mcp", "api"])
def test_ui_no_conecta_cuentas_reales_sin_identidad_web(monkeypatch, modo):
    monkeypatch.setenv("BANCO_MODO", modo)

    def script(modo):
        import streamlit as st
        from ui import estado

        estado.inicializar()
        assert st.session_state["modo"] == "fakes"
        mensaje = "OAuth por usuario" if modo == "mcp" else "MCP, no la API"
        assert mensaje in st.session_state["avisos"]["fabrica"]

    at = AppTest.from_function(script, args=(modo,), default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]


@pytest.mark.parametrize("malo", ["", "abc", "-5", "0", "NaN"])
def test_monto_invalido(malo):
    with pytest.raises(ValueError):
        datos.monto_valido(malo)
