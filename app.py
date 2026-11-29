"""Punto de entrada: `streamlit run app.py`.

Carga el .env, obtiene banco/mercado/reloj desde banco/fabrica.py (por defecto BANCO_MODO=fakes;
.env.example usa simulado) y muestra las pantallas con navegación arriba. La web no conecta cuentas MCP
sin identidad por usuario. Si un módulo aún no está implementado, la pantalla
muestra un aviso con el responsable en vez de romperse.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import httpx
import httpx2
from mcp.client.auth.exceptions import OAuthFlowError
from dotenv import load_dotenv

load_dotenv()

import streamlit as st  # noqa: E402

from banco.belo_mcp import ErrorConsultaBelo  # noqa: E402
from ui import (ajustes, bandeja, cierre, componentes, estado, gestion, operaciones, pago, panel,  # noqa: E402
                panorama, politica, redes_escenarios, rutas)

MARCA = Path(__file__).parent / "ui" / "marca.svg"

# (título, función, ícono, ruta en la URL)
PANTALLAS: list[tuple[str, Callable[[], None], str, str]] = [
    ("Panorama", panorama.render, ":material/home:", "panorama"),
    ("Cobros", gestion.render_cobros, ":material/request_quote:", "cobros"),
    ("Compromisos y metas", gestion.render_compromisos, ":material/flag:", "compromisos"),
    ("Reglas", gestion.render_reglas, ":material/rule:", "reglas"),
    ("Pagos y redes", redes_escenarios.render_redes, ":material/lan:", "redes"),
    ("Escenarios", redes_escenarios.render_escenarios, ":material/query_stats:", "escenarios"),
    ("Bitácora", gestion.render_bitacora, ":material/history:", "bitacora"),
    ("Reportes y ajustes", ajustes.render, ":material/settings:", "ajustes"),
    ("Panel", panel.render, ":material/dashboard:", "panel"),
    ("Llega el pago", pago.render, ":material/payments:", "pago"),
    ("Rutas", rutas.render, ":material/alt_route:", "rutas"),
    ("Operaciones", operaciones.render, ":material/swap_horiz:", "operaciones"),
    ("Bandeja", bandeja.render, ":material/inbox:", "bandeja"),
    ("Política", politica.render, ":material/tune:", "politica"),
    ("Cierre", cierre.render, ":material/task_alt:", "cierre"),
]


def _segura(render: Callable[[], None]) -> Callable[[], None]:
    """Evita romper la navegación y no presenta como cero una consulta bancaria fallida."""

    def pantalla() -> None:
        try:
            render()
        except NotImplementedError as e:
            estado.aviso_pendiente(str(e))
        except (ErrorConsultaBelo, httpx.HTTPError, httpx2.HTTPError, OAuthFlowError):
            st.error("Belo no respondió o la cuenta no está autorizada. No se usará un saldo de respaldo.")

    return pantalla


def barra_simulacion() -> None:
    """Controles del reloj en un popover discreto, arriba a la derecha (la insignia de datos simulados va en cada pantalla)."""
    s = st.session_state
    reloj = s["reloj"]
    _, der = st.columns([5, 2], vertical_alignment="center")
    with der:
        with st.popover(f"Simulación · {reloj.hoy():%d/%m/%Y}", icon=":material/schedule:", width="stretch"):
            st.caption(f"Banco: `{s['modo']}` · {reloj.ahora():%H:%M:%S} UTC")
            if hasattr(reloj, "avanzar_segundos"):
                c1, c2 = st.columns(2)
                if c1.button("+61 s", width="stretch", help="Adelanta el reloj para ver vencer una solicitud"):
                    reloj.avanzar_segundos(61)
                if c2.button("+1 día", width="stretch"):
                    reloj.avanzar(1)
            st.caption("Hackathon 30X · reto Banca agéntica de Belo")
    if "fabrica" in s["avisos"]:
        st.error(s["avisos"]["fabrica"])


def main() -> None:
    st.set_page_config(page_title="Smart Lukas", page_icon=":material/savings:", layout="wide")
    componentes.inyectar_css()
    estado.inicializar()
    st.logo(str(MARCA), size="large")

    paginas = [
        st.Page(_segura(fn), title=titulo, icon=icono, url_path=ruta, default=i == 0)
        for i, (titulo, fn, icono, ruta) in enumerate(PANTALLAS)
    ]
    pagina = st.navigation(paginas, position="top")
    barra_simulacion()
    pagina.run()


if __name__ == "__main__":
    main()
