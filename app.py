"""Punto de entrada: `streamlit run app.py`.

Carga el .env, obtiene banco/mercado/reloj desde banco/fabrica.py (por defecto BANCO_MODO=fakes;
.env.example usa simulado) y muestra las pantallas con navegación arriba. La web no conecta cuentas MCP
sin identidad por usuario. Si un módulo aún no está implementado, la pantalla
muestra un aviso con el responsable en vez de romperse.
"""

from __future__ import annotations

import os
import secrets
import time
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

load_dotenv()

import streamlit as st  # noqa: E402

from web import componentes, estado, secciones  # noqa: E402

MARCA = Path(__file__).parent / "web" / "marca.svg"

# 5 secciones arriba; dentro, pestañas (ver web/secciones.py). (título, función, ícono, ruta en la URL)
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


SESION_HORAS = 12


def _acceso_por_token() -> bool:
    """Link mágico de /web: canjea `?t=` (un solo uso), fija el uid de ESE usuario y la sesión vence a las 12 h."""
    s = st.session_state
    if s.get("identificado"):
        if time.time() < s.get("sesion_vence", 0):
            return True
        s.clear()  # sesión vencida: se vuelve a pedir el link
        st.query_params.clear()
    token = st.query_params.get("t")
    if not token:
        return False
    from web import datos

    repo = datos.repo_compartido()
    uid = repo.canjear_token_web(token)
    st.query_params.clear()  # el token no se queda en la URL
    if uid is None:
        st.error("Este link ya se usó, venció o no es válido. Pide uno nuevo con /web en Telegram.")
        return False
    s.update(repo=repo, uid=uid, identificado=True, identificador_web=f"usuario:{uid}",
             sesion_vence=time.time() + SESION_HORAS * 3600)
    return True


def acceso_permitido() -> bool:
    """Puerta de la web: link de /web (usuario real) o WEB_CLAVE (demo, `web-local`); sin ninguno, solo modos simulados."""
    if _acceso_por_token():
        return True
    clave = os.getenv("WEB_CLAVE", "")
    if not clave:
        if os.getenv("BANCO_MODO", "fakes") in ("fakes", "simulado"):
            return True
        st.info("🔐 Entra desde Telegram con /web: el bot te manda un link personal a tu panel.")
        return False
    if st.session_state.get("web_autenticada"):
        return True
    st.caption("Tu panel personal se abre desde Telegram con /web. Esta clave es solo el acceso de demo.")
    with st.form("login"):
        ingresada = st.text_input("Clave de acceso", type="password")
        if st.form_submit_button("Entrar"):
            if secrets.compare_digest(ingresada.encode(), clave.encode()):
                st.session_state["web_autenticada"] = True
                st.rerun()
            st.error("Clave incorrecta.")
    return False


def main() -> None:
    st.set_page_config(page_title="Smart Lukas", page_icon=":material/savings:", layout="wide")
    if not acceso_permitido():
        return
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
