"""Pantallas Pagos y redes y Escenarios (qué pasa si el dólar cambia o un cobro se atrasa)."""

from __future__ import annotations

from decimal import Decimal

import streamlit as st

from analisis.escenarios import escenarios, punto_equilibrio
from motor.redes import elegir_red
from motor.saldo_seguro import _ESTABLES  # activos que el motor valora siempre 1:1 con el dólar
from ui import componentes as c
from ui import datos, estado
from viz.estilo import CONFIG, LETRAS
from viz.escenarios import grafica_escenarios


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


def _escenarios_dolar(prop, pol, historico) -> None:
    """¿Y si el dólar cambia? El usuario elige cuánto se mueve; el motor recalcula las rutas en cada escenario."""
    with st.container(border=True, key="card_esc_dolar"):
        c._html("<div class='sl-ct'><h2>¿Y si el dólar cambia durante el mes?</h2>"
                "<p>Mueve el control: el dólar sube o baja poco a poco hasta ese porcentaje el último día. "
                "Lo calcula el mismo motor con un histórico hipotético; es un escenario, no una promesa.</p></div>")
        variacion = st.slider("¿Cuánto se mueve el dólar en el mes?", min_value=0.5, max_value=10.0, value=3.0,
                              step=0.5, format="%.1f %%", key="esc_variacion_dolar")
        rendimiento = st.session_state["banco"].rendimiento("USDT")
        escs = escenarios(prop.ingreso, historico, rendimiento, pol, Decimal(str(variacion)))
        equilibrio = punto_equilibrio(prop.ingreso, historico, rendimiento, pol, prop.elegida)
        st.plotly_chart(grafica_escenarios(escs, prop.elegida, equilibrio), width="stretch", config=CONFIG)
        letra = LETRAS.get(prop.elegida, "")
        if equilibrio is not None:
            c._html(
                "<div class='sl-stats' style='margin-top:4px'><div class='warn'><div class='n'>"
                f"{str(equilibrio).replace('.', ',')} %</div><div class='t'>punto de equilibrio</div></div>"
                f"<div class='txt'>Si el dólar baja más de {str(equilibrio).replace('.', ',')} % de aquí a fin de mes, "
                f"habría sido mejor convertir todo hoy. Ese es el riesgo de esperar con la ruta {letra}; "
                "a cambio, si el dólar se mantiene o sube, terminas con más pesos.</div></div>"
            )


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
        # Fila 1: lo disponible hoy (no incluye cobros, así que el atraso no lo mueve).
        a, b = st.columns(2)
        a.metric("Libre hoy (base)", estado.fmt_usd(base.libre_usd))
        b.metric("Libre hoy en el escenario", estado.fmt_usd(esc.libre_usd), delta=_delta(esc.libre_usd, base.libre_usd))
        # Fila 2: si llegan los cobros dentro del horizonte (aquí sí pesa el atraso).
        d1, d2 = st.columns(2)
        d1.metric("Libre si cobran (base, estimado)", estado.fmt_usd(base.libre_si_cobran_usd))
        d2.metric("Libre si cobran en el escenario", estado.fmt_usd(esc.libre_si_cobran_usd),
                  delta=_delta(esc.libre_si_cobran_usd, base.libre_si_cobran_usd))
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
