"""Punto de entrada: `streamlit run app.py`.

Carga el .env, obtiene banco/mercado/reloj desde banco/fabrica.py (por defecto BANCO_MODO=fakes;
.env.example usa simulado) y muestra las pantallas con navegación arriba. La web no conecta cuentas MCP
sin identidad por usuario. Si un módulo aún no está implementado, la pantalla
muestra un aviso con el responsable en vez de romperse.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

load_dotenv()

import streamlit as st  # noqa: E402

from ui import componentes, estado, secciones  # noqa: E402

MARCA = Path(__file__).parent / "ui" / "marca.svg"

# 5 secciones arriba; dentro, pestañas (ver ui/secciones.py). (título, función, ícono, ruta en la URL)
PANTALLAS: list[tuple[str, Callable[[], None], str, str]] = [
    (titulo, secciones.pagina(ruta, pestanas), icono, ruta) for titulo, icono, ruta, pestanas in secciones.SECCIONES
]
SUBPANTALLAS = secciones.subpantallas()
_segura = secciones.segura  # nombre de antes (lo usan las pruebas)


def barra_simulacion() -> None:
    """Controles del reloj en un popover discreto, arriba a la derecha (la insignia de datos simulados va en cada pantalla)."""
    s = st.session_state
    reloj = s["reloj"]
    _, der = st.columns([5, 2], vertical_alignment="center")
    with der:
        with st.popover(f"Simulación · {reloj.hoy():%d/%m/%Y}", icon=":material/schedule:", width="stretch"):
            st.caption(f"Banco: `{s['modo']}` · {reloj.ahora():%H:%M:%S} UTC")
            if hasattr(reloj, "avanzar_segundos"):
                st.toggle("Reloj en vivo", key="reloj_vivo",
                          help="El reloj avanza con el tiempo real y la cuenta regresiva de la bandeja baja sola")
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
    estado.avanzar_reloj_vivo()
    st.logo(str(MARCA), size="large")

    paginas = [
        st.Page(fn, title=titulo, icon=icono, url_path=ruta, default=i == 0)
        for i, (titulo, fn, icono, ruta) in enumerate(PANTALLAS)
    ]
    pagina = st.navigation(paginas, position="top")
    barra_simulacion()
    pagina.run()


if __name__ == "__main__":
    main()
