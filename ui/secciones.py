"""Navegación de la web (Persona 3): 5 secciones arriba y, dentro de cada una, pestañas.

Reúne las 15 pantallas en 5 secciones. Cada pestaña es una `render()` que ya existía; el selector
dibuja SOLO la pestaña elegida (no se repiten widgets ni se corren pantallas pesadas de más) y la
guarda en la URL (`?tab=...`) para que recargar o compartir el enlace no la pierda.
"""

from __future__ import annotations

from typing import Callable

import streamlit as st

from ui import (ajustes, bandeja, cierre, estado, gestion, operaciones, pago, panel, panorama, politica,
                redes_escenarios, rutas)

Render = Callable[[], None]
# (pestaña, función, clave en la URL)
Pestana = tuple[str, Render, str]

# (título, ícono, ruta en la URL, pestañas)
SECCIONES: list[tuple[str, str, str, list[Pestana]]] = [
    ("Inicio", ":material/home:", "inicio", [
        ("Panel", panel.render, "panel"),
        ("Saldo libre", panorama.render, "saldo"),
    ]),
    ("Tu pago", ":material/payments:", "pago", [
        ("Llega el pago", pago.render, "llega"),
        ("Rutas", rutas.render, "rutas"),
        ("Escenarios", redes_escenarios.render_escenarios, "escenarios"),
    ]),
    ("Agente", ":material/smart_toy:", "agente", [
        ("Bandeja", bandeja.render, "bandeja"),
        ("Operaciones", operaciones.render, "operaciones"),
        ("Cierre", cierre.render, "cierre"),
        ("Bitácora", gestion.render_bitacora, "bitacora"),
    ]),
    ("Tu plata", ":material/account_balance_wallet:", "plata", [
        ("Cobros", gestion.render_cobros, "cobros"),
        ("Compromisos y metas", gestion.render_compromisos, "compromisos"),
        ("Pagos y redes", redes_escenarios.render_redes, "redes"),
    ]),
    ("Reglas y ajustes", ":material/tune:", "reglas", [
        ("Política", politica.render, "politica"),
        ("Reglas", gestion.render_reglas, "reglas"),
        ("Reportes y ajustes", ajustes.render, "ajustes"),
    ]),
]


def segura(render: Render) -> Render:
    """Envuelve una pantalla: nunca muestra un traceback.

    - NotImplementedError -> aviso de módulo pendiente.
    - Cualquier otro error (p. ej. Belo caído, límite de llamadas o sin login) -> aviso claro.
    Las señales de control de Streamlit (st.rerun, st.stop) heredan de BaseException y no se atrapan.
    """

    def pantalla() -> None:
        try:
            render()
        except NotImplementedError as e:
            estado.aviso_pendiente(str(e))
        except Exception as e:  # noqa: BLE001 - es justo la red de seguridad de cada pantalla
            estado.aviso_error(e)

    return pantalla


def pestana_elegida(pestanas: list[Pestana], clave_url: str | None) -> Pestana:
    """La pestaña de la URL si existe; si no, la primera."""
    return next((p for p in pestanas if p[2] == clave_url), pestanas[0])


def render_seccion(ruta: str, pestanas: list[Pestana]) -> None:
    """Selector de pestañas + la pestaña elegida (solo esa)."""
    clave_widget = f"tab_{ruta}"
    if clave_widget not in st.session_state:
        st.session_state[clave_widget] = pestana_elegida(pestanas, st.query_params.get("tab"))[2]
    nombres = {clave: titulo for titulo, _, clave in pestanas}
    elegida = st.segmented_control("Sección", list(nombres), format_func=nombres.get, required=True,
                                   key=clave_widget, label_visibility="collapsed")
    titulo, fn, clave = pestana_elegida(pestanas, elegida)
    st.query_params["tab"] = clave
    segura(fn)()


def pagina(ruta: str, pestanas: list[Pestana]) -> Render:
    """Función de página para st.Page (con nombre propio: Streamlit lo usa para identificarla)."""

    def seccion() -> None:
        render_seccion(ruta, pestanas)

    seccion.__name__ = f"seccion_{ruta}"
    return seccion


def subpantallas() -> list[Pestana]:
    """Las 15 pantallas en una lista plana (para pruebas y documentación)."""
    return [p for *_, pestanas in SECCIONES for p in pestanas]
