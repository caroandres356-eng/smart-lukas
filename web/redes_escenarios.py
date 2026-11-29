"""Pantallas Pagos y redes y Escenarios (qué pasa si el dólar cambia o un cobro se atrasa)."""

from __future__ import annotations

from decimal import Decimal

import streamlit as st

from web.analisis.escenarios import curva, punto_equilibrio
from motor.redes import elegir_red
from motor.rutas import fmt_usd
from motor.saldo_seguro import _ESTABLES  # activos que el motor valora siempre 1:1 con el dólar
from web import componentes as c
from web import datos, estado
from web.graficas.escenarios_echarts import diferencias, opciones_curva
from web.graficas.estilo import LETRAS, pesos_con_signo
from web.graficas.redes import opciones_atraso, opciones_redes


def _delta(nuevo: Decimal, base: Decimal) -> str | None:
    d = nuevo - base
    return None if d == 0 else f"{d:+,.2f} USD"


def render_redes() -> None:
    # Siempre "Datos simulados": las redes son de ejemplo (datos.REDES_EJEMPLO) hasta tener el MCP real.
    c.encabezado("Pagos y redes", "Por dónde conviene enviar tu plata. El agente propone la red más barata.", simulado=True)
    izq, der = st.columns(2)
    activo = izq.selectbox("Activo", ["USDC", "USDT"])
    tope = der.text_input("Comisión máxima que aceptas (opcional)", value="")
    try:
        maximo = datos.monto_valido(tope) if tope.strip() else None
    except ValueError as e:
        st.error(str(e))
        return
    e = elegir_red(datos.REDES_EJEMPLO, activo, maximo)
    (st.success if e.red else st.warning)(e.motivo)
    if e.alternativas:
        with st.container(border=True, key="card_redes"):
            c._html(f"<div class='sl-ct'><h2>Comisión por red · {activo}</h2>"
                    "<p>La más barata va en verde y es la que propone el agente.</p></div>")
            c.echarts(opciones_redes(e, activo), alto=60 + 44 * len(e.alternativas), clave=f"redes_{activo}")
    st.caption("Antes de enviar a un destinatario nuevo se verifica la dirección; nada sale sin tu aprobación en Belo.")


def _lectura_dolar(dif: Decimal, pct: int, letra: str) -> str:
    """Frase grande sobre la gráfica: cuánto deja la elegida frente a «Todo hoy» en el % del control."""
    que = "se mantiene" if pct == 0 else f"{'sube' if pct > 0 else 'baja'} {abs(pct)} %"
    fondo, color = ("#fdeef4", "#9c2a5a") if dif < 0 else ("#e8f3ea", "#1f5f24")
    return (f"<div style='display:flex;gap:12px;align-items:center;background:{fondo};border-radius:12px;padding:10px 14px'>"
            f"<span style='font-size:1.35rem;font-weight:800;color:{color};white-space:nowrap'>{pesos_con_signo(dif)}</span>"
            f"<span>Si el dólar {que}, la ruta <b>{letra}</b> te deja {'menos' if dif < 0 else 'más'} pesos que convertir "
            "todo hoy.</span></div>")


def _escenarios_dolar(prop, pol, historico) -> None:
    """¿Y si el dólar cambia? Curva del motor de −10 % a +10 % con el punto de equilibrio marcado."""
    with st.container(border=True, key="card_esc_dolar"):
        c._html("<div class='sl-ct'><h2>¿Y si el dólar cambia durante el mes?</h2>"
                "<p>Arriba de la línea, esperar te deja más pesos que convertir todo hoy. Abajo, habría sido mejor "
                "convertir hoy. Lo calcula el mismo motor con un dólar hipotético: es un escenario, no una promesa.</p></div>")
        pct = st.slider("¿Cuánto se mueve el dólar en el mes?", min_value=-10, max_value=10, value=3, step=1,
                        format="%+d %%", key="esc_variacion_dolar")
        rendimiento = st.session_state["banco"].rendimiento("USDT")
        puntos = curva(prop.ingreso, historico, rendimiento, pol)
        equilibrio = punto_equilibrio(prop.ingreso, historico, rendimiento, pol, prop.elegida)
        dif = dict(diferencias(puntos, prop.elegida))[Decimal(pct)]
        c._html(_lectura_dolar(dif, pct, LETRAS.get(prop.elegida, "")))
        c.echarts(opciones_curva(puntos, prop.elegida, equilibrio, Decimal(pct)), alto=400, clave="esc_curva")


def _nota_saldos(banco) -> None:
    """Dice si el cambio del dólar mueve tus saldos (solo los activos locales, como COLt)."""
    sensibles = sorted(act for act, m in datos.saldos_dict(banco).items() if m != 0 and act not in _ESTABLES)
    if not sensibles:
        st.info("Tus saldos están en " + "/".join(sorted(_ESTABLES)) + ": el cambio del dólar no los mueve. "
                "Afecta a activos locales como COLt.")
    else:
        st.caption("El cambio del dólar afecta a tus saldos en: " + ", ".join(sensibles) + ".")


def _atraso_cobros() -> None:
    """¿Y si un cobro se atrasa? Saldo libre base vs escenario con el motor de saldo seguro."""
    s = st.session_state
    repo, uid = datos.repo_sesion()
    with st.container(border=True, key="card_esc_atraso"):
        c._html("<div class='sl-ct'><h2>¿Y si un cobro se atrasa?</h2>"
                "<p>Mueve el control para ver cuánto te queda libre si tus clientes pagan tarde.</p></div>")
        atraso = st.slider("Atraso de tus cobros (días)", 0, 30, 0)
        base = datos.saldo_seguro_sesion(repo, uid, s["banco"], s["reloj"].hoy(), s["politica"])
        esc = datos.saldo_seguro_sesion(repo, uid, s["banco"], s["reloj"].hoy(), s["politica"],
                                        atraso_cobro_dias=atraso)
        if not esc.determinable:
            st.warning(esc.mensaje or "No se puede calcular este escenario con los datos actuales.")
            return
        # Libre hoy no incluye cobros, así que el atraso no lo mueve; «Libre si cobran» sí.
        cambio = _delta(esc.libre_si_cobran_usd, base.libre_si_cobran_usd)
        c.fila_kpis([
            {"titulo": "Libre hoy", "valor": fmt_usd(esc.libre_usd), "unidad": "USD",
             "detalle": _delta(esc.libre_usd, base.libre_usd) or "El atraso no lo mueve"},
            {"titulo": "Libre si cobran (estimado)", "valor": fmt_usd(esc.libre_si_cobran_usd), "unidad": "USD",
             "detalle": f"{cambio} frente a sin atraso" if cambio else "Igual que sin atraso", "resaltada": cambio is None},
        ], columnas=2)
        c.echarts(opciones_atraso(base, esc, atraso), alto=120, clave="esc_atraso")
        st.caption(f"Horizonte hasta {base.horizonte_hasta}. Proyección estimada, no es ahorro.")
        if atraso and esc.cobros_estimados_usd == base.cobros_estimados_usd:
            st.caption(f"Un atraso de {atraso} días no saca ni mete cobros del horizonte, por eso no cambia nada.")
        if esc.primer_descubierto:
            st.warning(f"En este escenario te quedarías bajo el colchón desde {esc.primer_descubierto}.")


def render_escenarios() -> None:
    s = st.session_state
    c.encabezado("Escenarios", "¿Qué pasa si el dólar cambia o un cliente paga tarde? Son escenarios, no promesas.",
                 simulado=estado.es_simulado())
    _escenarios_dolar(estado.propuesta(), estado.politica(), s["mercado"].historico("USD", "COP", 30))
    _nota_saldos(s["banco"])
    _atraso_cobros()
