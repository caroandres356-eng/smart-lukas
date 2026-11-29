"""Humo de las pantallas nuevas (AppTest, sin red) y lógica de web/datos.py."""
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

from almacen.repositorio import crear_repositorio
from web import datos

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

        from web import estado
        estado.inicializar()
        getattr(importlib.import_module(f"web.{modulo}"), fn)()

    at = AppTest.from_function(script, args=(modulo, fn), default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]


def test_app_importa_todas_las_pantallas():
    import app
    assert len(app.PANTALLAS) == 5  # 5 secciones arriba
    assert len(app.SUBPANTALLAS) == 15  # ninguna pantalla se perdió
    assert len({clave for *_, clave in app.SUBPANTALLAS}) == 15


def _pestanas():
    from web import secciones
    return [(ruta, clave) for _, _, ruta, pestanas in secciones.SECCIONES for _, _, clave in pestanas]


@pytest.mark.parametrize("ruta,clave", _pestanas())
def test_cada_pestana_de_cada_seccion_abre(ruta, clave):
    def script(ruta, clave):
        import streamlit as st

        from web import estado, secciones
        estado.inicializar()
        st.query_params["tab"] = clave
        pestanas = next(p for _, _, r, p in secciones.SECCIONES if r == ruta)
        secciones.render_seccion(ruta, pestanas)

    at = AppTest.from_function(script, args=(ruta, clave), default_timeout=60).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    assert not at.error, [e.value for e in at.error]  # segura() no tuvo que tapar ningún error
    assert at.query_params["tab"] in (clave, [clave])


def test_pestana_desconocida_abre_la_primera():
    from web import secciones
    pestanas = secciones.SECCIONES[0][3]
    assert secciones.pestana_elegida(pestanas, "no-existe") == pestanas[0]
    assert secciones.pestana_elegida(pestanas, None) == pestanas[0]


def test_escenario_del_dolar_esta_en_escenarios_y_no_en_rutas():
    def script(cual):
        from web import estado, redes_escenarios, rutas
        estado.inicializar()
        (rutas.render if cual == "rutas" else redes_escenarios.render_escenarios)()

    for cual, esperado in (("escenarios", True), ("rutas", False)):
        at = AppTest.from_function(script, args=(cual,), default_timeout=60).run()
        assert not at.exception, [e.stack_trace for e in at.exception]
        hay = any(s.label.startswith("¿Cuánto se mueve el dólar") for s in at.slider)
        assert hay == esperado, cual


def test_regla_invalida_muestra_error():
    def script():
        from web import estado, gestion
        estado.inicializar()
        gestion.render_reglas()

    at = AppTest.from_function(script, default_timeout=30).run()
    at.text_input[0].set_value("abc")
    at.button[0].click().run()
    assert at.error and not at.exception


def test_regla_y_gasto_fijo_persisten_entre_sesiones():
    def script():
        from web import estado, gestion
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
        from web import estado

        estado.inicializar()
        assert st.session_state["politica"].colchon_usd == Decimal("350")
        assert st.session_state["politica"].gastos_fijos[-1].nombre == "Arriendo"

    at = AppTest.from_function(verificar, default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
def test_bitacora_muestra_solo_la_actividad_del_usuario():
    def script():
        from web import datos, gestion
        repo, uid = datos.repo_sesion()  # cada sesión web tiene su propio usuario aleatorio
        repo.registrar("evento_web", {"de": "web"}, uid)
        otro = repo.obtener_o_crear_usuario("chat-123", "Telegram")
        repo.registrar("evento_telegram", {"direccion": "0xPRUEBA"}, otro.id)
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
        from web import estado, gestion
        estado.inicializar()  # BANCO_MODO=simulado (fixture)
        getattr(gestion, fn)()

    at = AppTest.from_function(script, args=(fn,), default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    assert "Datos simulados" in _textos(at)


@pytest.mark.parametrize("fn", GESTION)
def test_gestion_sin_insignia_con_banco_real(fn):
    def script(fn):
        import streamlit as st

        from web import estado, gestion
        estado.inicializar()
        st.session_state["modo"] = "mcp"  # como si el banco fuera Belo real
        getattr(gestion, fn)()

    at = AppTest.from_function(script, args=(fn,), default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    assert "Datos simulados" not in _textos(at)


def _escenarios_con_cobro_a(dias: int):
    def script(dias):
        from datetime import timedelta

        import streamlit as st

        from web import datos, estado, redes_escenarios
        estado.inicializar()
        if not st.session_state.get("_cobro_creado"):
            repo, uid = datos.repo_sesion()
            datos.agregar_cobro(repo, uid, "Cliente", "500", "USDC", st.session_state["reloj"].hoy() + timedelta(days=dias))
            st.session_state["_cobro_creado"] = True
        redes_escenarios.render_escenarios()

    return AppTest.from_function(script, args=(dias,), default_timeout=30)


def _tarjeta(at, titulo: str) -> str:
    """HTML de la tarjeta de componentes.fila_kpis cuyo título es `titulo`."""
    import re
    fila = next(m.value for m in at.markdown if "sl-kpis" in m.value and f"class='k'>{titulo}<" in m.value)
    return next(t for t in re.split(r"(?=<div class='sl-kpi)", fila) if f"class='k'>{titulo}<" in t)


def test_escenarios_el_atraso_mueve_libre_si_cobran():
    at = _escenarios_con_cobro_a(25).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    antes = _tarjeta(at, "Libre si cobran (estimado)")
    assert "Igual que sin atraso" in antes
    at.slider[1].set_value(10).run()  # el cobro sale del horizonte de 30 días
    despues = _tarjeta(at, "Libre si cobran (estimado)")
    assert antes != despues and "frente a sin atraso" in despues
    assert "El atraso no lo mueve" in _tarjeta(at, "Libre hoy")


def test_escenarios_explica_que_el_dolar_no_mueve_saldos_estables():
    at = _escenarios_con_cobro_a(5).run()
    assert not at.exception
    assert any("no los mueve" in i.value for i in at.info)


def test_escenarios_avisa_si_el_atraso_no_cambia_nada():
    at = _escenarios_con_cobro_a(5).run()
    at.slider[1].set_value(3).run()  # el cobro sigue dentro del horizonte
    assert any("no saca ni mete cobros" in c.value for c in at.caption)


def _segura_que_lanza(tipo: str):
    def script(tipo):
        import httpx

        import app

        def pantalla():
            if tipo == "banco":
                raise httpx.ConnectError("All connection attempts failed")
            if tipo == "pendiente":
                raise NotImplementedError("Persona X: algo")
            raise ValueError("dato raro")

        app._segura(pantalla)()

    return AppTest.from_function(script, args=(tipo,), default_timeout=30).run()


def _errores(at) -> str:
    return " ".join(str(e.value) for e in at.error)


def test_segura_error_de_banco_muestra_aviso_y_no_traceback():
    at = _segura_que_lanza("banco")
    assert not at.exception, [e.stack_trace for e in at.exception]
    assert "No pudimos leer tu banco" in _errores(at)


def test_segura_error_generico_muestra_aviso():
    at = _segura_que_lanza("otro")
    assert not at.exception
    assert "Algo falló al cargar esta pantalla" in _errores(at)


def test_segura_pendiente_sigue_igual():
    at = _segura_que_lanza("pendiente")
    assert not at.exception and not at.error
    assert any("Pendiente" in w.value for w in at.warning)


def test_es_error_de_banco_dentro_de_exceptiongroup():
    import httpx

    from web import estado
    grupo = ExceptionGroup("unhandled errors in a TaskGroup", [httpx.ConnectError("x")])
    assert estado.es_error_de_banco(grupo)
    assert not estado.es_error_de_banco(ValueError("x"))


def test_panorama_con_modo_mcp_usa_fakes_sin_traceback(monkeypatch):
    # La web aún no tiene OAuth por usuario: con BANCO_MODO=mcp vuelve a fakes (Belo se prueba desde Telegram).
    monkeypatch.setenv("BANCO_MODO", "mcp")
    monkeypatch.setenv("BELO_MCP_URL", "http://127.0.0.1:9/mcp")  # puerto local cerrado: nunca Belo

    def script():
        import app
        import streamlit as st
        from web import estado, panorama
        estado.inicializar()
        assert st.session_state["modo"] == "fakes"
        app._segura(panorama.render)()

    at = AppTest.from_function(script, default_timeout=60).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    assert not at.error, [e.value for e in at.error]


def test_error_de_consulta_belo_se_trata_como_error_de_banco():
    from banco.belo_mcp import ErrorConsultaBelo
    from web import estado
    assert estado.es_error_de_banco(ErrorConsultaBelo("formato de saldos no reconocido"))


def test_bitacora_vacia_muestra_aviso():
    def script():
        from web import gestion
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
        from web import estado

        estado.inicializar()
        assert st.session_state["modo"] == "fakes"
        mensaje = "/web" if modo == "mcp" else "MCP, no la API"
        assert mensaje in st.session_state["avisos"]["fabrica"]

    at = AppTest.from_function(script, args=(modo,), default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]


@pytest.mark.parametrize("malo", ["", "abc", "-5", "0", "NaN"])
def test_monto_invalido(malo):
    with pytest.raises(ValueError):
        datos.monto_valido(malo)


ETIQUETA_SEGUN_MODO = [("panorama", "render"), ("ajustes", "render"), ("redes_escenarios", "render_escenarios")]


def _captions(at) -> str:
    """Texto de captions y markdown (la insignia va en un caption o en el encabezado HTML)."""
    return " ".join(str(c.value) for c in [*at.caption, *at.markdown])


@pytest.mark.parametrize("modo,esperada", [("simulado", True), ("mcp", False)])
@pytest.mark.parametrize("modulo,fn", ETIQUETA_SEGUN_MODO)
def test_etiqueta_simulado_segun_modo(modulo, fn, modo, esperada):
    def script(modulo, fn, modo):
        import importlib

        import streamlit as st

        from web import estado
        estado.inicializar()
        st.session_state["modo"] = modo
        getattr(importlib.import_module(f"web.{modulo}"), fn)()

    at = AppTest.from_function(script, args=(modulo, fn, modo), default_timeout=30).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    assert ("Datos simulados" in _captions(at)) == esperada


def test_redes_siempre_rotula_simulado():
    def script():
        import streamlit as st

        from web import estado, redes_escenarios
        estado.inicializar()
        st.session_state["modo"] = "mcp"
        redes_escenarios.render_redes()

    at = AppTest.from_function(script, default_timeout=30).run()
    assert not at.exception
    assert "Datos simulados" in _captions(at)


def test_saldo_libre_kpis_en_una_sola_fila_sin_mayusculas():
    def script():
        from web import estado, panorama
        estado.inicializar()
        panorama.render()

    at = AppTest.from_function(script, default_timeout=60).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    filas = [m.value for m in at.markdown if "sl-kpis" in m.value]
    import re
    assert len(filas) == 1 and len(re.findall(r"class='sl-kpi( on)?'", filas[0])) == 4  # misma cuadrícula = misma altura
    assert "sl-card" not in " ".join(m.value for m in at.markdown)  # sl-card pone el título en mayúsculas


def test_politica_usa_filas_de_kpis_y_la_barra_de_limite():
    def script():
        from web import estado, politica
        estado.inicializar()
        politica.render()

    at = AppTest.from_function(script, default_timeout=60).run()
    assert not at.exception, [e.stack_trace for e in at.exception]
    textos = " ".join(m.value for m in at.markdown)
    assert "sl-card" not in textos  # sin títulos en mayúsculas
    filas = [m.value for m in at.markdown if "sl-kpis" in m.value]
    assert len(filas) == 4  # límites, reservas, bandeja y gastos fijos
    assert "La mayor del plan" in filas[0] and "border-radius:999px" in filas[0]  # la barra va como HTML, sin escapar
