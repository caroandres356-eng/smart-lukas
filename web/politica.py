"""Pantalla 5: Política (reglas claras definidas por la persona)."""

from decimal import Decimal
from html import escape

import streamlit as st

from core.modelos import CambioPolitica
from web import componentes as c
from web import estado

TIPOS = {"conversion": "conversión", "pago": "pago"}


def _frase(regla: CambioPolitica) -> tuple[str, str]:
    """(frase, clase de la insignia) para una regla aprendida."""
    que = f"{TIPOS.get(regla.tipo, regla.tipo)} de {regla.categoria}"
    if regla.accion == "permitir_hasta" and regla.monto_max_usd is not None:
        return f"Permitir {que} hasta {c.dolares(regla.monto_max_usd)} sin preguntarte", "ok"
    return f"Nunca hacer {que}", "bad"


def _barra(valor: Decimal, limite: Decimal, texto: str) -> str:
    """Barra de uso del límite: verde si cabe, ámbar si lo supera (esa operación pide permiso)."""
    supera = valor > limite
    ancho = 100 if supera or limite <= 0 else float(valor / limite * 100)
    color = "#c98a1b" if supera else "#2e7d32"
    aviso = " · supera el límite, pide permiso" if supera else " · dentro del límite"
    return (f"<div style='height:9px;background:#eef1ef;border-radius:999px;overflow:hidden;margin:8px 0 6px'>"
            f"<div style='width:{ancho:.0f}%;height:100%;background:{color};border-radius:999px'></div></div>"
            f"{escape(texto)}<b style='color:{'#7a4a00' if supera else '#1f5f24'}'>{aviso}</b>")


def render() -> None:
    c.encabezado("Política", "Tus reglas. El agente nunca las rompe y te avisa siempre que una aplica.",
                 simulado=estado.fuente_actual() == "simulado")
    if "politica" in st.session_state.get("avisos", {}):
        estado.aviso_pendiente(st.session_state["avisos"]["politica"])
    pol = estado.politica()

    c.seccion("Límites sin aprobación")
    # Cómo encaja el plan del motor en tus límites (solo se comparan montos de la propuesta con la política).
    prop = estado.propuesta()
    a_pesos = [v.operacion for v in prop.veredictos if v.operacion.hacia == "COP" and v.estado != "bloqueada"]
    mayor = max(a_pesos, key=lambda o: o.monto, default=None)
    por_dia: dict = {}
    for o in a_pesos:
        por_dia[o.fecha_programada] = por_dia.get(o.fecha_programada, Decimal(0)) + o.monto
    dia_max = max(por_dia, key=por_dia.get, default=None)
    por_op = {"titulo": "Por operación", "valor": c.dolares(pol.auto_max_usd_por_operacion),
              "detalle": "Más que esto va a tu bandeja"}
    if mayor:
        por_op["detalle_html"] = _barra(mayor.monto, pol.auto_max_usd_por_operacion,
                                        f"La mayor del plan: {c.dolares(mayor.monto)} ({mayor.categoria})")
    por_dia_kpi = {"titulo": "Por día", "valor": c.dolares(pol.auto_max_usd_por_dia),
                   "detalle": "Suma de las conversiones del día"}
    if dia_max:
        por_dia_kpi["detalle_html"] = _barra(
            por_dia[dia_max], pol.auto_max_usd_por_dia,
            f"El día con más conversiones ({c.fecha_corta(dia_max)}): {c.dolares(por_dia[dia_max])}")
    # Mismas filas de KPIs que el Panel: tarjetas de igual altura y títulos sin mayúsculas.
    c.fila_kpis([por_op, por_dia_kpi], columnas=2)

    c.seccion("Reservas")
    c.fila_kpis([
        {"titulo": "Impuestos", "valor": f"{pol.impuestos_pct} %", "detalle": "Del ingreso, guardado en USDT"},
        {"titulo": "Colchón", "valor": c.dolares(pol.colchon_usd), "detalle": "Se queda en USD y nunca se convierte"},
    ], columnas=2)

    c.seccion("Bandeja")
    c.fila_kpis([
        {"titulo": "Las solicitudes vencen en", "valor": f"{pol.vence_en_segundos} s",
         "detalle": "Sin respuesta, no se ejecuta nada"},
        {"titulo": "Interrupciones al día", "valor": f"máx. {pol.max_interrupciones_dia}",
         "detalle": "Las demás esperan en cola"},
    ], columnas=2)

    c.seccion("Gastos fijos")
    if pol.gastos_fijos:
        c.fila_kpis([{"titulo": g.nombre.capitalize(), "valor": c.pesos(g.monto_cop), "detalle": f"Se paga el día {g.dia}"}
                     for g in pol.gastos_fijos], columnas=min(len(pol.gastos_fijos), 4))

    c.seccion("Lo que el agente aprendió")
    if pol.reglas_aprendidas:
        for regla in pol.reglas_aprendidas:
            frase, clase = _frase(regla)
            c.fila(frase, "Aprendida de tu respuesta en la bandeja", "", insignia=c.pill("Regla aprendida", clase))
    else:
        st.caption("Todavía nada. Responde «Siempre en este rango» o «Nunca» en la bandeja y aparecerá aquí.")

    with st.expander("Ver la política como JSON"):
        st.json(pol.model_dump(mode="json"))
