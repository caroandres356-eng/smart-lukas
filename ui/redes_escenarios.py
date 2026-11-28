"""Pantallas Pagos y redes y Escenarios (qué pasa si el dólar cambia o un cobro se atrasa)."""

from __future__ import annotations

from decimal import Decimal

import streamlit as st

from motor.redes import elegir_red
from ui import datos, estado


def render_redes() -> None:
    st.title("Pagos y redes")
    estado.etiqueta_fuente("simulado")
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
    estado.etiqueta_fuente("simulado")
    var = Decimal(str(st.slider("Cambio del dólar (%)", -20, 20, 0)))
    atraso = st.slider("Atraso de tus cobros (días)", 0, 30, 0)
    base = datos.saldo_seguro_sesion(repo, uid, s["banco"], s["reloj"].hoy(), s["politica"])
    esc = datos.saldo_seguro_sesion(repo, uid, s["banco"], s["reloj"].hoy(), s["politica"],
                                    variacion_cambio_pct=var, atraso_cobro_dias=atraso)
    a, b = st.columns(2)
    a.metric("Libre hoy (base)", estado.fmt_usd(base.libre_usd))
    b.metric("Libre en el escenario", estado.fmt_usd(esc.libre_usd), delta=str(esc.libre_usd - base.libre_usd))
    st.caption("Proyección estimada, no es ahorro.")
    if esc.primer_descubierto:
        st.warning(f"En este escenario te quedarías bajo el colchón desde {esc.primer_descubierto}.")
