"""Pantallas Pagos y redes y Escenarios (qué pasa si el dólar cambia o un cobro se atrasa)."""

from __future__ import annotations

from decimal import Decimal

import streamlit as st

from motor.redes import elegir_red
from motor.saldo_seguro import _ESTABLES  # activos que el motor valora siempre 1:1 con el dólar
from ui import datos, estado


def _delta(nuevo: Decimal, base: Decimal) -> str | None:
    d = nuevo - base
    return None if d == 0 else f"{d:+,.2f} USD"


def render_redes() -> None:
    st.title("Pagos y redes")
    estado.etiqueta_fuente("simulado")  # siempre: las redes son de ejemplo (datos.REDES_EJEMPLO)
    activo = st.selectbox("Activo", ["USDC", "USDT"])
    tope = st.text_input("Comisión máxima que aceptas (opcional)", value="")
    try:
        maximo = datos.monto_valido(tope) if tope.strip() else None
    except ValueError as e:
        st.error(str(e))
        return
    e = elegir_red(datos.REDES_EJEMPLO, activo, maximo)
    (st.success if e.red else st.warning)(e.motivo)
    st.dataframe([{"Red": r.nombre, "Comisión": str(r.comision), "Fuente": r.fuente} for r in e.alternativas],
                 hide_index=True)
    st.caption("Antes de enviar a un destinatario nuevo se verifica la dirección; nada sale sin tu aprobación en Belo.")


def render_escenarios() -> None:
    s = st.session_state
    repo, uid = datos.repo_sesion()
    st.title("Escenarios")
    if estado.es_simulado():  # los saldos vienen del banco: con Belo real son reales
        estado.etiqueta_fuente("simulado")
    var = Decimal(str(st.slider("Cambio del dólar (%)", -20, 20, 0)))
    atraso = st.slider("Atraso de tus cobros (días)", 0, 30, 0)
    base = datos.saldo_seguro_sesion(repo, uid, s["banco"], s["reloj"].hoy(), s["politica"])
    esc = datos.saldo_seguro_sesion(repo, uid, s["banco"], s["reloj"].hoy(), s["politica"],
                                    variacion_cambio_pct=var, atraso_cobro_dias=atraso)
    if not esc.determinable:
        st.warning(esc.mensaje or "No se puede calcular este escenario con los datos actuales.")
        return

    # Fila 1: lo disponible hoy (no incluye cobros, así que el atraso no lo mueve).
    a, b = st.columns(2)
    a.metric("Libre hoy (base)", estado.fmt_usd(base.libre_usd))
    b.metric("Libre hoy en el escenario", estado.fmt_usd(esc.libre_usd), delta=_delta(esc.libre_usd, base.libre_usd))
    # Fila 2: si llegan los cobros dentro del horizonte (aquí sí pesa el atraso).
    c, d = st.columns(2)
    c.metric("Libre si cobran (base, estimado)", estado.fmt_usd(base.libre_si_cobran_usd))
    d.metric("Libre si cobran en el escenario", estado.fmt_usd(esc.libre_si_cobran_usd),
             delta=_delta(esc.libre_si_cobran_usd, base.libre_si_cobran_usd))
    st.caption(f"Horizonte hasta {base.horizonte_hasta}. Proyección estimada, no es ahorro.")

    sensibles = sorted(act for act, m in datos.saldos_dict(s["banco"]).items() if m != 0 and act not in _ESTABLES)
    if not sensibles:
        st.info("Tus saldos están en " + "/".join(sorted(_ESTABLES)) + ": el cambio del dólar no los mueve. "
                "Afecta a activos locales como COLt.")
    else:
        st.caption("El cambio del dólar afecta a: " + ", ".join(sensibles) + ".")
    if atraso and esc.cobros_estimados_usd == base.cobros_estimados_usd:
        st.caption(f"Un atraso de {atraso} días no saca ni mete cobros del horizonte, por eso no cambia nada.")
    if esc.primer_descubierto:
        st.warning(f"En este escenario te quedarías bajo el colchón desde {esc.primer_descubierto}.")
