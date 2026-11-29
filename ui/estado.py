"""Estado de la app en st.session_state + utilidades comunes de la interfaz (Persona 3).

Claves en st.session_state:
    banco, mercado, reloj   -> adaptadores (desde banco.fabrica; si fallan, fakes)
    modo                    -> BANCO_MODO efectivo
    politica                -> Politica vigente (cambia cuando el usuario responde "Siempre"/"Nunca")
    bandeja                 -> aprobaciones.bandeja.Bandeja
    avisos                  -> {clave: mensaje} de módulos aún no implementados
    reloj_vivo, reloj_tick  -> reloj de simulación en vivo (ver avanzar_reloj_vivo)
    bandeja_claves, respuestas, ejecuciones -> ver la sección «bandeja ↔ motor ↔ banco»
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Callable

import streamlit as st

from core.modelos import Politica, Propuesta, Solicitud
from fakes import fakes


# --------------------------------------------------------------------------- utilidades


def intentar(fn: Callable[..., Any], *args: Any, respaldo: Callable[[], Any] | None = None, **kwargs: Any) -> Any:
    """Llama fn; si lanza NotImplementedError muestra quién la tiene pendiente y usa el respaldo."""
    try:
        return fn(*args, **kwargs)
    except NotImplementedError as e:
        aviso_pendiente(str(e))
        return respaldo() if respaldo else None


def aviso_pendiente(mensaje: str) -> None:
    st.warning(f"🚧 Pendiente: {mensaje or 'módulo sin implementar'} — se muestran datos de ejemplo.")


_MODULOS_BANCO = ("mcp", "httpx", "httpx2", "httpcore", "httpcore2", "banco")
log = logging.getLogger(__name__)


def es_error_de_banco(e: BaseException) -> bool:
    """True si el error (o su causa, o algo dentro de un ExceptionGroup) viene del banco o de su conexión."""
    pendientes, vistos = [e], set()
    while pendientes:
        x = pendientes.pop()
        if x is None or id(x) in vistos:
            continue
        vistos.add(id(x))
        if type(x).__module__.split(".")[0] in _MODULOS_BANCO:
            return True
        pendientes += [x.__cause__, x.__context__, *getattr(x, "exceptions", ())]
    return False


def aviso_error(e: Exception) -> None:
    """Aviso claro en vez de un traceback; la traza completa queda en el log de la terminal."""
    log.exception("Error al cargar la pantalla")
    if es_error_de_banco(e):
        # Incluye ErrorConsultaBelo y OAuthFlowError (vienen de banco/ y mcp/): nunca se muestra un saldo de respaldo.
        st.error("No pudimos leer tu banco (Belo): no respondió o la cuenta no está autorizada. "
                 "No se usará un saldo de respaldo; reintenta en un momento.")
    else:
        st.error("Algo falló al cargar esta pantalla. Reintenta en un momento.")
    with st.expander("Detalle técnico"):
        st.code(f"{type(e).__name__}: {str(e)[:300]}", language=None)


def pendiente_diseno() -> None:
    st.info("Persona 3: pendiente diseño final")


MODOS_SIMULADOS = ("fakes", "simulado")


def es_simulado() -> bool:
    """True si el banco de la sesión no es Belo real (BANCO_MODO fakes o simulado)."""
    return st.session_state.get("modo", "fakes") in MODOS_SIMULADOS


def etiqueta_fuente(fuente: str) -> None:
    if fuente == "simulado":
        st.caption("🧪 **Datos simulados**")


def fmt_cop(valor: Decimal) -> str:
    return "$" + f"{valor:,.0f}".replace(",", ".")


def fmt_usd(valor: Decimal, moneda: str = "USD") -> str:
    return f"{valor:,.2f} {moneda}"


# --------------------------------------------------------------------------- inicialización


def s_identificado() -> bool:
    """True si la sesión entró con el link de /web (uid de una persona real, no `web-local`)."""
    return bool(st.session_state.get("identificado"))


def inicializar() -> None:
    """Crea el estado una sola vez por sesión."""
    if "banco" in st.session_state:
        return
    from ui import datos

    repo, uid = datos.repo_sesion()
    from banco import fabrica

    avisos: dict[str, str] = {}
    try:
        modo = fabrica.modo_actual()
        if modo == "api":
            raise NotImplementedError("La conexión de Smart Lukas debe usar MCP, no la API de developer.")
        if modo == "mcp" and not s_identificado():
            raise NotImplementedError(
                "Sin identificar no se conecta Belo; entra desde Telegram con /web."
            )
        reloj = fabrica.obtener_reloj()
        mercado = fabrica.obtener_mercado()
        if modo == "mcp":  # solo identificados: banco de ESE usuario con su token de Belo (solo lectura)
            import os

            publico = (os.getenv("PUBLIC_BASE_URL") or "").rstrip("/")
            banco = fabrica.obtener_banco_mcp_usuario(
                repo, uid, client_id=(os.getenv("BELO_OAUTH_CLIENT_ID") or "").strip() or None,
                redirect_uri=publico + "/oauth/belo/callback", modo="mcp",
                url_mcp=os.getenv("BELO_MCP_URL") or None, ruta_clientes=os.getenv("BELO_OAUTH_CLIENTE_RUTA") or None,
            )
        else:
            banco = fabrica.obtener_banco(reloj)
    except NotImplementedError as e:
        avisos["fabrica"] = f"{e}. Se usan fakes."
        modo = "fakes"
        reloj, mercado, banco = fakes.RelojFalso(), fakes.MercadoFalso(), fakes.BancoFalso()

    from motor.politica import cargar_politica

    try:
        guardada = repo.politica_vigente(uid)
        politica = (
            Politica.model_validate(guardada[1]) if guardada else cargar_politica()
        )
    except NotImplementedError as e:
        avisos["politica"] = str(e)
        politica = fakes.cargar_politica_ejemplo()

    from aprobaciones.bandeja import Bandeja

    st.session_state.update(
        banco=banco,
        mercado=mercado,
        reloj=reloj,
        modo=modo,
        politica=politica,
        bandeja=Bandeja(reloj, politica.vence_en_segundos, politica.max_interrupciones_dia),
        avisos=avisos,
        reloj_vivo=True,
    )


def politica() -> Politica:
    return st.session_state["politica"]


def propuesta() -> Propuesta:
    """Propuesta del motor (Persona 2); si aún no existe, la de ejemplo."""
    from motor.decisor import proponer

    s = st.session_state
    ingreso = fakes.cargar_ingreso_ejemplo()
    return intentar(
        proponer, ingreso, s["banco"], s["mercado"], s["reloj"], s["politica"],
        respaldo=fakes.cargar_propuesta_ejemplo,
    )


def solicitudes() -> list[Solicitud]:
    """Historial de la bandeja (Persona 3); si aún no existe, las de ejemplo."""
    return intentar(st.session_state["bandeja"].historial, respaldo=fakes.cargar_solicitudes_ejemplo)


# --------------------------------------------------------------------------- bandeja ↔ motor ↔ banco
#   bandeja_claves  -> {clave_operacion: id de la última solicitud de esa operación}
#   respuestas      -> {id solicitud: {"respuesta", "hora", "cambio"}}
#   ejecuciones     -> {id solicitud: Resultado del banco}


def sincronizar_bandeja(prop: Propuesta) -> None:
    """Lleva a la bandeja, UNA sola vez, cada operación que el motor marcó como `requiere_aprobacion`.

    Se usa la clave estable (no op.id), porque proponer() genera ids nuevos en cada recarga.
    """
    from aprobaciones.bandeja import clave_operacion

    s = st.session_state
    claves = s.setdefault("bandeja_claves", {})
    for v in prop.veredictos:
        if v.estado != "requiere_aprobacion" or clave_operacion(v.operacion) in claves:
            continue
        sol = intentar(s["bandeja"].crear_solicitud, v.operacion, v.motivo)
        if sol is None:
            return
        claves[clave_operacion(v.operacion)] = sol.id


def pedir_de_nuevo(sol: Solicitud) -> None:
    """Crea una solicitud nueva para una operación cuya solicitud venció (misma operación, mismo id)."""
    from aprobaciones.bandeja import clave_operacion

    s = st.session_state
    nueva = s["bandeja"].crear_solicitud(sol.operacion, sol.motivo)
    s.setdefault("bandeja_claves", {})[clave_operacion(sol.operacion)] = nueva.id


def estados_bandeja() -> dict:
    """{clave_operacion: estado de su última solicitud}. Lo usa el calendario para mostrar lo aprobado."""
    s = st.session_state
    try:
        por_id = {sol.id: sol.estado for sol in s["bandeja"].historial()}
    except NotImplementedError:
        return {}
    return {k: por_id[i] for k, i in s.get("bandeja_claves", {}).items() if i in por_id}


def responder(solicitud_id: str, respuesta: str) -> None:
    """Responde en la bandeja, aplica lo aprendido a la política y, si quedó aprobada, la ejecuta en el banco."""
    from core.modelos import Resultado
    from motor.politica import aplicar_cambio

    s = st.session_state
    try:
        cambio = s["bandeja"].responder(solicitud_id, respuesta)
    except ValueError as e:  # venció justo antes del clic, o ya estaba respondida
        st.toast(f"No se pudo responder: {e}", icon=":material/schedule:")
        return
    s.setdefault("respuestas", {})[solicitud_id] = {"respuesta": respuesta, "hora": s["reloj"].ahora(), "cambio": cambio}
    if cambio is not None:
        s["politica"] = intentar(aplicar_cambio, s["politica"], cambio, respaldo=lambda: s["politica"])
    sol = next(x for x in s["bandeja"].historial() if x.id == solicitud_id)
    if sol.estado == "aprobada":
        try:
            resultado = s["banco"].ejecutar(sol.operacion)
        except NotImplementedError as e:
            resultado = Resultado(operacion_id=sol.operacion.id, ok=False, mensaje=str(e))
        s.setdefault("ejecuciones", {})[solicitud_id] = resultado


def avanzar_reloj_vivo() -> None:
    """Con «Reloj en vivo», el reloj de simulación avanza los segundos reales que pasaron desde la última vez.

    Así la cuenta regresiva de la bandeja baja sola. Apagado, el reloj solo se mueve con +61 s / +1 día.
    """
    import time

    s = st.session_state
    ahora = time.monotonic()
    ultimo, s["reloj_tick"] = s.get("reloj_tick"), ahora
    reloj = s["reloj"]
    if s.get("reloj_vivo", True) and ultimo is not None and hasattr(reloj, "avanzar_segundos"):
        reloj.avanzar_segundos(ahora - ultimo)


def fuente_actual() -> str:
    saldos = st.session_state["banco"].saldos()
    return saldos[0].fuente if saldos else "simulado"
