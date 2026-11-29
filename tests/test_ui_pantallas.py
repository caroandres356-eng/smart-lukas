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


def test_bitacora_muestra_solo_la_actividad_del_usuario():
    repo = crear_repositorio()  # misma base temporal que la pantalla (DATABASE_URL del fixture)
    repo.registrar("evento_web", {"de": "web"}, datos.usuario_id(repo))
    otro = repo.obtener_o_crear_usuario("chat-123", "Telegram")
    repo.registrar("evento_telegram", {"direccion": "0xPRUEBA"}, otro.id)

    def script():
        from ui import gestion
        gestion.render_bitacora()

    at = AppTest.from_function(script, default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    eventos = list(at.dataframe[0].value["Evento"])
    assert "evento_web" in eventos
    assert "evento_telegram" not in eventos


GESTION = ["render_cobros", "render_compromisos", "render_reglas", "render_bitacora"]


def _textos(at) -> str:
    return " ".join(str(m.value) for m in at.markdown)


@pytest.mark.parametrize("fn", GESTION)
def test_gestion_muestra_insignia_de_datos_simulados(fn):
    def script(fn):
        from ui import estado, gestion
        estado.inicializar()  # BANCO_MODO=simulado (fixture)
        getattr(gestion, fn)()

    at = AppTest.from_function(script, args=(fn,), default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    assert "Datos simulados" in _textos(at)


@pytest.mark.parametrize("fn", GESTION)
def test_gestion_sin_insignia_con_banco_real(fn):
    def script(fn):
        import streamlit as st

        from ui import estado, gestion
        estado.inicializar()
        st.session_state["modo"] = "mcp"  # como si el banco fuera Belo real
        getattr(gestion, fn)()

    at = AppTest.from_function(script, args=(fn,), default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    assert "Datos simulados" not in _textos(at)


def test_bitacora_vacia_muestra_aviso():
    def script():
        from ui import gestion
        gestion.render_bitacora()

    at = AppTest.from_function(script, default_timeout=30).run()
    assert not at.exception
    assert any("Aún no hay actividad" in i.value for i in at.info)


def test_datos_agregar_y_leer(tmp_path):
    repo = crear_repositorio(f"sqlite:///{tmp_path / 'd.db'}")
    uid = datos.usuario_id(repo)
    datos.agregar_cobro(repo, uid, "Acme", "250,5", "USDC", date(2026, 12, 1))
    datos.agregar_compromiso(repo, uid, "Arriendo", "100", "USDC", date(2026, 12, 5))
    datos.agregar_meta(repo, uid, "Viaje", "500", "USDC")
    assert str(datos.cobros(repo, uid)[0].monto) == "250.5"
    assert datos.compromisos(repo, uid)[0].nombre == "Arriendo"
    assert datos.metas(repo, uid)[0].nombre == "Viaje"


@pytest.mark.parametrize("malo", ["", "abc", "-5", "0", "NaN"])
def test_monto_invalido(malo):
    with pytest.raises(ValueError):
        datos.monto_valido(malo)
