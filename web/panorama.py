"""Pantalla Saldo libre (antes Panorama): observado vs libre vs estimado, saldo de los próximos días y listas."""

from __future__ import annotations

from html import escape

import streamlit as st

from web import componentes as c
from motor.rutas import fmt_usd
from web import datos, estado
from web.graficas.saldo import opciones_saldo

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]


def _fecha_larga(f) -> str:
    return f"{f.day} de {MESES[f.month - 1]}"


def _lectura(ss) -> str:
    """La conclusión en una frase, con los números del motor (primer día descubierto o 'te alcanza')."""
    if ss.primer_descubierto:
        punto = next((p for p in ss.linea if p.fecha == ss.primer_descubierto), None)
        saldo = f"{estado.fmt_usd(punto.saldo_usd)}" if punto else "menos"
        return (f"<div style='display:flex;gap:12px;align-items:center;background:#fdeef4;border-radius:12px;padding:10px 14px'>"
                f"<span style='font-size:1.3rem;font-weight:800;color:#9c2a5a;white-space:nowrap'>Ojo</span>"
                f"<span>El <b>{_fecha_larga(ss.primer_descubierto)}</b> tu saldo baja a <b>{escape(saldo)}</b>, por debajo de "
                f"tu colchón de {estado.fmt_usd(ss.colchon_usd)}. Los cobros que esperas podrían cubrirlo, pero aún no son "
                "dinero disponible.</span></div>")
    return (f"<div style='display:flex;gap:12px;align-items:center;background:#e8f3ea;border-radius:12px;padding:10px 14px'>"
            f"<span style='font-size:1.3rem;font-weight:800;color:#1f5f24;white-space:nowrap'>Te alcanza</span>"
            f"<span>Con lo que ya tienes en Belo cubres tus compromisos sin tocar tu colchón hasta el "
            f"<b>{_fecha_larga(ss.horizonte_hasta)}</b>, sin contar cobros.</span></div>")


def render() -> None:
    s = st.session_state
    repo, uid = datos.repo_sesion()
    c.encabezado("¿Te alcanza la plata hasta fin de mes?",
                 "Empieza con lo que tienes hoy en Belo. Cada compromiso lo baja; la línea punteada es tu colchón.",
                 simulado=estado.es_simulado())
    hoy = s["reloj"].hoy()
    ss = datos.saldo_seguro_sesion(repo, uid, s["banco"], hoy, s["politica"])
    if not ss.determinable:
        st.warning(f"No puedo calcular tu saldo libre: faltan tasas para {', '.join(ss.faltantes)}.")
        return
    compromisos, cobros = datos.compromisos(repo, uid), datos.cobros(repo, uid)

    libre = ss.libre_usd > 0
    c.fila_kpis([
        {"titulo": "Observado en Belo", "valor": fmt_usd(ss.saldo_observado_usd), "unidad": "USD",
         "detalle": "Dato de Belo"},
        {"titulo": "Colchón + comprometido", "valor": fmt_usd(ss.colchon_usd + ss.comprometido_usd), "unidad": "USD",
         "detalle": f"{fmt_usd(ss.colchon_usd)} colchón · {fmt_usd(ss.comprometido_usd)} compromisos"},
        {"titulo": "Libre hoy", "valor": fmt_usd(ss.libre_usd), "unidad": "USD", "detalle": "Sin contar cobros",
         "resaltada": libre, "insignia": "<span class='tag'>puedes usarlo</span>" if libre else ""},
        {"titulo": "Libre si cobran", "valor": fmt_usd(ss.libre_si_cobran_usd), "unidad": "USD",
         "detalle": "Estimado · no es dinero disponible"},
    ])

    with st.container(border=True, key="card_saldo_linea"):
        c._html(_lectura(ss))
        c.echarts(opciones_saldo(ss, hoy, compromisos, cobros), alto=380, clave="saldo_linea")

    a, b = st.columns(2)
    with a:
        c.seccion("Cobros esperados")
        st.dataframe([{"Cliente": x.cliente, "Monto": str(x.monto), "Activo": x.activo, "Fecha": str(x.fecha_esperada)}
                      for x in cobros], hide_index=True)
    with b:
        c.seccion("Compromisos")
        st.dataframe([{"Concepto": x.nombre, "Monto": str(x.monto), "Activo": x.activo, "Fecha": str(x.fecha)}
                      for x in compromisos], hide_index=True)
