"""Pantalla Panorama: saldo observado vs libre vs estimado, y próximos cobros/compromisos."""

from __future__ import annotations

import streamlit as st

from ui import datos, estado


def render() -> None:
    s = st.session_state
    repo, uid = datos.repo_sesion()
    st.title("Panorama")
    if s["modo"] in ("simulado", "fakes"):
        estado.etiqueta_fuente("simulado")
    ss = datos.saldo_seguro_sesion(repo, uid, s["banco"], s["reloj"].hoy(), s["politica"])
    if not ss.determinable:
        st.warning(f"No puedo calcular tu saldo libre: faltan tasas para {', '.join(ss.faltantes)}.")
    c = st.columns(4)
    c[0].metric("Observado en Belo", estado.fmt_usd(ss.saldo_observado_usd))
    c[1].metric("Colchón + comprometido", estado.fmt_usd(ss.colchon_usd + ss.comprometido_usd))
    c[2].metric("Libre hoy", estado.fmt_usd(ss.libre_usd))
    c[3].metric("Libre si cobran (estimado)", estado.fmt_usd(ss.libre_si_cobran_usd))
    st.caption("Los cobros esperados son estimados: no cuentan como dinero disponible.")
    if ss.mensaje:
        st.info(ss.mensaje)
    if ss.linea:
        st.line_chart({"Saldo USD": [float(p.saldo_usd) for p in ss.linea]})
    a, b = st.columns(2)
    with a:
        st.subheader("Cobros esperados")
        st.dataframe([{"Cliente": x.cliente, "Monto": str(x.monto), "Activo": x.activo, "Fecha": str(x.fecha_esperada)}
                      for x in datos.cobros(repo, uid)], hide_index=True)
    with b:
        st.subheader("Compromisos")
        st.dataframe([{"Concepto": x.nombre, "Monto": str(x.monto), "Activo": x.activo, "Fecha": str(x.fecha)}
                      for x in datos.compromisos(repo, uid)], hide_index=True)
