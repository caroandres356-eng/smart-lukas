"""Pantalla 4: Bandeja de aprobaciones (control humano). Sigue la maqueta aprobada por Cristian.

Arriba, los indicadores. Luego la tarjeta foco con la solicitud más urgente: anillo de cuenta regresiva,
la regla del motor y tres opciones, cada una con su consecuencia antes de pulsar. Al lado, la cola, y
abajo el historial como línea de tiempo.

Nada se calcula aquí: las solicitudes y su estado vienen de motor.bandeja, la regla que se
aprendería viene de `cambio_para`, y la ejecución la hace el banco (web.estado.responder).
"""

from __future__ import annotations

from html import escape

import streamlit as st

from motor.bandeja import cambio_para, clave_operacion
from core.modelos import Solicitud
from web import componentes as c
from web import estado

RESPUESTAS = {"solo_esta_vez": "Solo esta vez", "siempre": "Siempre en este rango", "nunca": "Nunca"}
AYUDAS = {
    "solo_esta_vez": "Aprueba esta operación; tus reglas no cambian.",
    "siempre": "Aprueba y el agente aprende a permitir montos como este sin preguntarte.",
    "nunca": "Rechaza y el agente aprende a bloquear operaciones como esta.",
}
# clave -> (ícono, qué pasa ahora, texto del botón)
OPCIONES = {
    "solo_esta_vez": ("✓", "Se ejecuta ahora en el banco.", "Aprobar solo esta vez"),
    "siempre": ("↻", "Se ejecuta y el agente deja de preguntarte por esto.", "Aprobar siempre"),
    "nunca": ("✕", "No se ejecuta y el agente la bloqueará.", "Rechazar"),
}


def _html(texto: str) -> None:
    st.markdown(texto, unsafe_allow_html=True)


def _minuscula(texto: str) -> str:
    """Solo la primera letra en minúscula (para no romper siglas como USD)."""
    return texto[:1].lower() + texto[1:]


def consecuencia(sol: Solicitud, respuesta: str, corta: bool = False) -> str:
    """Lo que aprendería el agente con esa respuesta, en palabras (la regla la calcula la bandeja)."""
    from web.politica import _frase

    cambio = cambio_para(sol.operacion, respuesta)
    if cambio is None:
        return "Tus reglas no cambian"
    if not corta:
        return "Nueva regla: " + _minuscula(_frase(cambio)[0])
    if cambio.accion == "permitir_hasta":
        return f"Nueva regla: {cambio.categoria} hasta {c.dolares(cambio.monto_max_usd)}"
    return f"Nueva regla: bloquear {cambio.categoria}"


def _quedan(sol: Solicitud) -> int:
    return max(int((sol.vence - st.session_state["reloj"].ahora()).total_seconds()), 0)


def _en_vivo() -> bool:
    """La pantalla se refresca cada segundo solo si hay algo contando hacia atrás."""
    s = st.session_state
    try:
        hay = bool(s["bandeja"].pendientes())
    except NotImplementedError:
        return False
    return hay and s.get("reloj_vivo", True)


def _tick() -> None:
    """Avanza el reloj en vivo y marca vencidas; si algo venció, recarga toda la app (Panel, calendario)."""
    estado.avanzar_reloj_vivo()
    vencidas = estado.intentar(st.session_state["bandeja"].actualizar_vencidas) or []
    if vencidas and st.session_state.get("_en_fragmento"):
        st.rerun()


def _responder_y_recargar(sol_id: str, respuesta: str) -> None:
    estado.responder(sol_id, respuesta)
    st.rerun()


# --------------------------------------------------------------------------- piezas


def _kpis(pendientes, cola, pol) -> None:
    b = st.session_state["bandeja"]
    usadas = b.interrupciones_hoy()
    cupo = "".join(f"<i class='{'u' if i < usadas else ''}'></i>" for i in range(pol.max_interrupciones_dia))
    reglas = pol.reglas_aprendidas
    if reglas:
        from web.politica import _frase

        detalle_reglas = escape(_frase(reglas[-1])[0])
    else:
        detalle_reglas = "Con «Siempre» o «Nunca»"
    _html(
        "<div class='sl-kpis'>"
        f"<div class='sl-kpi{' warn' if pendientes else ''}'><div class='k'>Esperando tu respuesta</div>"
        f"<div class='v'>{len(pendientes)}</div>"
        f"<div class='d'>{'Vencen en ' + str(pol.vence_en_segundos) + ' s si no respondes' if pendientes else 'Nada pendiente'}</div></div>"
        f"<div class='sl-kpi'><div class='k'>En cola</div><div class='v'>{len(cola)}</div>"
        f"<div class='d'>Entran cuando haya cupo</div></div>"
        f"<div class='sl-kpi'><div class='k'>Interrupciones hoy</div>"
        f"<div class='v'>{usadas} <small>de {pol.max_interrupciones_dia}</small></div><div class='sl-cupo' aria-hidden='true'>{cupo}</div></div>"
        f"<div class='sl-kpi'><div class='k'>Reglas aprendidas</div><div class='v'>{len(reglas)}</div>"
        f"<div class='d'>{detalle_reglas}</div></div>"
        "</div>"
    )


def _foco(sol: Solicitud, total: int, ruta: str) -> None:
    op = sol.operacion
    quedan = _quedan(sol)
    clave = "card_bandeja_urge_" if quedan <= 15 else "card_bandeja_foco_"
    with st.container(border=True, key=clave + sol.id):
        izq, der = st.columns([4, 1], vertical_alignment="top")
        izq.markdown(
            f"{c.insignia_estado('pendiente')}"
            f"<div class='sl-foco-monto'>{c.fmt_usd(op.monto)} {op.desde} <span>→ {escape(op.hacia or '')}</span></div>"
            f"<div class='sl-meta'><span>Para <b>{escape(op.categoria)}</b></span>"
            f"<span>Programada el <b>{c.fecha_corta(op.fecha_programada)}</b></span>"
            + (f"<span>{escape(ruta)}</span>" if ruta else "") + "</div>",
            unsafe_allow_html=True,
        )
        der.markdown(c.anillo(quedan, total), unsafe_allow_html=True)
        _html(f"<div class='sl-regla'><span class='ic'>!</span><div><b>Regla aplicada:</b> {escape(sol.motivo)}</div></div>")
        cols = st.columns(3, gap="medium")
        for col, (respuesta, (icono, ahora, boton)) in zip(cols, OPCIONES.items()):
            with col.container(key=f"opc_{respuesta}_{sol.id}", height="stretch"):
                _html(
                    f"<div class='sl-opc {respuesta}'><div class='t'><i>{icono}</i>{RESPUESTAS[respuesta]}</div>"
                    f"<div class='c'>{escape(ahora)}</div><span class='r'>{escape(consecuencia(sol, respuesta, corta=True))}</span></div>"
                )
                tipo = "primary" if respuesta == "solo_esta_vez" else "secondary"
                if st.button(boton, key=f"{sol.id}-{respuesta}", type=tipo, width="stretch", help=AYUDAS[respuesta]):
                    _responder_y_recargar(sol.id, respuesta)
        _html("<div class='sl-aviso'>Si no respondes antes de que el anillo llegue a cero, la operación vence y "
              "<b>no se ejecuta nada</b>.</div>")


def _vacio() -> None:
    _html("<div class='sl-vacio'><div class='ic'>✓</div><h3>Todo en orden</h3>"
          "<p>No hay nada esperando tu permiso. El agente sigue solo, dentro de tus reglas.</p></div>")


def _cola(cola: list[Solicitud], pol) -> None:
    _html(f"<div class='sl-sec'><span>En cola</span><span>{len(cola)}</span></div>")
    if not cola:
        _html("<div class='sl-porque'><b>Nada en cola</b>Si un día llegan más de "
              f"{pol.max_interrupciones_dia} solicitudes, las demás esperan aquí para no llenarte de avisos.</div>")
        return
    partes = ["<div class='sl-cola'>"]
    for sol in cola:
        op = sol.operacion
        partes.append(
            f"<div class='sl-cola-it'><div class='a'><span class='m'>{escape(c.monto_op(op))}</span>{c.insignia_estado('en_cola')}</div>"
            f"<div class='s'>{escape(op.categoria.capitalize())} · {c.fecha_corta(op.fecha_programada)}</div>"
            f"<div class='e'>{escape(sol.motivo)}</div></div>"
        )
    partes.append(
        f"<div class='sl-porque'><b>¿Por qué espera?</b>Ya usaste las {pol.max_interrupciones_dia} interrupciones de hoy. "
        f"Entra mañana con un nuevo plazo de {pol.vence_en_segundos} s, para no llenarte de avisos.</div></div>"
    )
    _html("".join(partes))


def _item_historial(sol: Solicitud) -> str:
    s = st.session_state
    op = sol.operacion
    resp = s.get("respuestas", {}).get(sol.id, {})
    tags = [c.insignia_estado(sol.estado)]
    if sol.estado == "aprobada":
        clase, icono = "ok", "✓"
        texto = "Aprobada siempre en este rango." if resp.get("respuesta") == "siempre" else "Aprobada solo esta vez. Tus reglas no cambiaron."
        res = s.get("ejecuciones", {}).get(sol.id)
        if res is not None:
            tags.append(c.pill("Ejecutada en el banco", "ok") if res.ok else c.pill("No se pudo ejecutar: " + res.mensaje, "bad"))
    elif sol.estado == "rechazada":
        clase, icono = "bad", "✕"
        texto = "Rechazada. El agente bloqueará esta operación."
        tags.append(c.pill("No se ejecutó", "neutral"))
    else:  # vencida
        clase, icono = "neutral", "◷"
        texto = f"Nadie respondió a tiempo. {sol.motivo}"
        tags = [c.pill("◷ Vencida", "neutral"), c.pill("No se ejecutó nada", "neutral")]
    if resp.get("cambio") is not None:
        from web.politica import _frase

        tags.append(c.pill("Regla nueva: " + _minuscula(_frase(resp["cambio"])[0]), "neutral"))
    hora = resp.get("hora") or sol.vence
    return (
        f"<li class='{clase}'><span class='dot'>{icono}</span>"
        f"<div><div class='t'>{escape(c.monto_op(op))} <span>· {escape(op.categoria)}</span></div>"
        f"<div class='s'>{escape(texto)}</div><div class='tags'>{''.join(tags)}</div></div>"
        f"<div class='h'>{hora:%H:%M:%S} UTC</div></li>"
    )


def _historial(historial: list[Solicitud]) -> None:
    resueltas = [s for s in historial if s.estado in ("aprobada", "rechazada", "vencida")]
    with st.container(border=True, key="card_historial"):
        _html("<div class='sl-sec'><span>Historial</span><span>No se puede editar</span></div>")
        if not resueltas:
            st.caption("Todavía no hay solicitudes respondidas ni vencidas.")
            return
        _html("<ol class='sl-tl'>" + "".join(_item_historial(s) for s in reversed(resueltas)) + "</ol>")
        # Una vencida no es un callejón sin salida: se puede volver a pedir permiso (si nadie lo pidió ya).
        ultimas = st.session_state.get("bandeja_claves", {})
        for sol in resueltas:
            if sol.estado == "vencida" and ultimas.get(clave_operacion(sol.operacion)) == sol.id:
                etiqueta = f"Volver a pedir permiso · {c.monto_op(sol.operacion)} · {sol.operacion.categoria}"
                if st.button(etiqueta, key=f"repetir-{sol.id}", icon=":material/refresh:", type="tertiary"):
                    estado.pedir_de_nuevo(sol)
                    st.rerun()


# --------------------------------------------------------------------------- pantalla


def _cuerpo(ruta: str) -> None:
    s = st.session_state
    _tick()
    b = s["bandeja"]
    pol = estado.politica()
    pendientes = estado.intentar(b.pendientes, respaldo=list)
    cola = estado.intentar(b.en_cola, respaldo=list)
    _kpis(pendientes, cola, pol)
    izq, der = st.columns([2, 1], gap="medium")
    with izq:
        _html("<div class='sl-sec'><span>Necesita tu permiso</span></div>")
        if not pendientes:
            _vacio()
        for sol in pendientes:
            _foco(sol, pol.vence_en_segundos, ruta)
    with der:
        _cola(cola, pol)
    _historial(estado.solicitudes())


def _fragmento(fn, *args) -> None:
    """Corre fn como fragmento que se refresca cada segundo mientras haya una cuenta regresiva."""
    s = st.session_state

    def envuelta(*a) -> None:
        s["_en_fragmento"] = True
        try:
            fn(*a)
        finally:
            s["_en_fragmento"] = False

    st.fragment(envuelta, run_every=1 if _en_vivo() else None)(*args)


def render() -> None:
    from web.graficas.estilo import LETRAS

    c.encabezado("Bandeja", "Lo que supera tus límites espera tu permiso. Si no respondes a tiempo, no se ejecuta nada.",
                 simulado=estado.fuente_actual() == "simulado")
    prop = estado.propuesta()
    estado.sincronizar_bandeja(prop)
    estado.intentar(st.session_state["bandeja"].actualizar_vencidas)
    ruta = f"Ruta {LETRAS.get(prop.elegida, '')} · {prop.elegida}" if prop.elegida else ""
    _fragmento(_cuerpo, ruta)


# --------------------------------------------------------------------------- tarjeta del Panel


def _compacta() -> None:
    s = st.session_state
    _tick()
    pol = estado.politica()
    solicitudes = estado.solicitudes()
    pendientes = [x for x in solicitudes if x.estado == "pendiente"]

    cab_izq, cab_der = st.columns([1, 1], vertical_alignment="center")
    cab_izq.markdown("<div class='sl-ct'><h2>Bandeja</h2></div>", unsafe_allow_html=True)
    if not pendientes:
        _html("<div class='sl-vacio' style='padding:22px 16px;margin-top:10px'><div class='ic'>✓</div><h3>Todo en orden</h3>"
              "<p>No hay nada esperando tu permiso. El agente sigue solo dentro de tus reglas.</p></div>")
    else:
        cab_der.markdown(f"<div style='text-align:right'>{c.insignia_estado('requiere_aprobacion')}</div>", unsafe_allow_html=True)
        sol = pendientes[0]
        op = sol.operacion
        izq, der = st.columns([3, 1], vertical_alignment="center")
        izq.markdown(
            f"<div class='sl-foco-monto c'>{c.fmt_usd(op.monto)} {op.desde}</div>"
            f"<div style='color:#4d5a53;font-size:.88rem'>a {escape(op.hacia or '')} para "
            f"<b style='color:#17201b'>{escape(op.categoria)}</b></div>",
            unsafe_allow_html=True,
        )
        der.markdown(c.anillo(_quedan(sol), pol.vence_en_segundos, compacto=True), unsafe_allow_html=True)
        _html(f"<div class='sl-regla' style='margin:12px 0'><span class='ic'>!</span><div>{escape(sol.motivo)}</div></div>")
        if st.button("Aprobar solo esta vez", key=f"panel-{sol.id}-una", type="primary", width="stretch",
                     help=consecuencia(sol, "solo_esta_vez")):
            _responder_y_recargar(sol.id, "solo_esta_vez")
        b1, b2 = st.columns([3, 2])
        tope = cambio_para(op, "siempre").monto_max_usd
        if b1.button(f"Siempre ≤ {c.fmt_usd(tope)} USD", key=f"panel-{sol.id}-siempre", width="stretch",
                     help=consecuencia(sol, "siempre")):
            _responder_y_recargar(sol.id, "siempre")
        if b2.button("Nunca", key=f"panel-{sol.id}-nunca", width="stretch", help=consecuencia(sol, "nunca")):
            _responder_y_recargar(sol.id, "nunca")
    extras = []
    if len(pendientes) > 1:
        extras.append(f"{len(pendientes) - 1} pendientes más")
    en_cola = sum(1 for x in solicitudes if x.estado == "en_cola")
    vencidas = sum(1 for x in solicitudes if x.estado == "vencida")
    if en_cola:
        extras.append(f"{en_cola} en cola")
    if vencidas:
        extras.append(f"{vencidas} vencida{'s' if vencidas > 1 else ''} · no se ejecutó")
    if extras:
        _html("<div class='sl-chips' style='margin-top:10px'>" + "".join(c.pill(t, "neutral") for t in extras) + "</div>")


def tarjeta_compacta() -> None:
    """Tarjeta de la Bandeja para el Panel (versión compacta de la maqueta), con su propia cuenta regresiva."""
    _fragmento(_compacta)
