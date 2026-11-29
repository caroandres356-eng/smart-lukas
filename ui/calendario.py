"""Calendario del mes con las operaciones del agente (Persona 3).

Cada ficha es un veredicto de la propuesta. Al pasar el cursor (o llegar con Tab) se abre una nube con
el detalle: estado, momento según el reloj, monto, fecha y la regla aplicada (motivo del motor).
Los días de pago de gastos fijos salen de la política. No se calcula nada: solo se ubica cada cosa en su día.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, timedelta
from html import escape

from aprobaciones.bandeja import clave_operacion
from core.modelos import Politica, Propuesta, Veredicto
from motor.rutas import fecha_del_gasto, fmt_cop, fmt_usd

DIAS_SEMANA = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")
CLASE = {"auto": "ok", "requiere_aprobacion": "warn", "bloqueada": "bad"}
NOMBRES = {
    "impuestos": "Impuestos",
    "rendimiento": "A rendir en USDT",
    "resto": "Resto a pesos",
    "mitad": "Mitad a pesos",
}
# estado -> (texto, clase de insignia); mismas clases que ui/componentes.py, sin importar Streamlit.
INSIGNIA = {
    "auto": ("● Automática", "ok"),
    "requiere_aprobacion": ("◐ Requiere tu permiso", "warn"),
    "bloqueada": ("✕ Bloqueada", "bad"),
}
CLASE_MOMENTO = {"hecha": "ok", "hoy": "ok", "prog": "neutral", "nohecha": "bad"}
MESES_CORTOS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def estado_solicitud(v: Veredicto, resueltas: dict | None) -> str | None:
    """Estado de la solicitud de la bandeja para una operación que pide permiso (o None si no hay)."""
    if v.estado != "requiere_aprobacion" or not resueltas:
        return None
    return resueltas.get(clave_operacion(v.operacion))


def _nube(v: Veredicto, texto: str, hoy: date, sol: str | None = None) -> str:
    """HTML de la nube de detalle (tooltip) de una operación."""
    op = v.operacion
    clave, cuando = momento(v, hoy, sol)
    etiqueta, clase = ("✓ Aprobada en la bandeja", "ok") if sol == "aprobada" else INSIGNIA[v.estado]
    destino = f" → {op.hacia}" if op.hacia else ""
    titulo = texto
    for sufijo in (" · espera", " · bloqueada", " · aprobada", " · venció"):
        titulo = titulo.split(sufijo)[0]
    accion = ""
    if sol == "aprobada":
        accion = "<div class='ac' style='color:#9fd8a6'>Aprobaste esta operación en la Bandeja</div>"
    elif sol == "vencida":
        accion = "<div class='ac'>La solicitud venció sin respuesta: no se ejecutó. Puedes volver a pedirla en la Bandeja</div>"
    elif v.estado == "requiere_aprobacion" and clave != "nohecha":
        accion = "<div class='ac'>Dale permiso en la Bandeja (menú de arriba)</div>"
    return (
        "<div class='tip' role='tooltip'>"
        f"<div class='tt'>{escape(titulo)}</div>"
        f"<div class='ps'><span class='sl-pill {clase}'>{etiqueta}</span>"
        f"<span class='sl-pill {CLASE_MOMENTO[clave]}'>{escape(cuando)}</span></div>"
        f"<div class='mv'>{fmt_usd(op.monto)} {op.desde}{destino}</div>"
        f"<div class='fd'>{op.fecha_programada.day:02d} {MESES_CORTOS[op.fecha_programada.month - 1]} · {escape(op.categoria)}</div>"
        f"<div class='rg'><b>Regla aplicada:</b> {escape(v.motivo)}</div>{accion}"
        "<div class='sm'>Simulación: el agente aún no ejecuta operaciones en el banco.</div></div>"
    )


def _texto(v: Veredicto, tramo: int | None, total_tramos: int, sol: str | None = None) -> str:
    op = v.operacion
    if op.categoria == "escalonado" and tramo is not None:
        base = f"Tramo {tramo} de {total_tramos}" + (" · con intereses" if tramo == total_tramos else "")
    else:
        base = NOMBRES.get(op.categoria, op.categoria.capitalize())
    if sol == "aprobada":
        return f"{base} · aprobada"
    if sol == "vencida":
        return f"{base} · venció sin respuesta"
    if v.estado == "requiere_aprobacion":
        return f"{base} · espera tu permiso"
    if v.estado == "bloqueada":
        return f"{base} · bloqueada"
    return base


def momento(v: Veredicto, hoy: date, sol: str | None = None) -> tuple[str, str]:
    """(clave, texto) del momento de la operación según el reloj de simulación.

    No se ejecuta nada en el banco: es lo que PASARÍA con las reglas. Una operación que pide permiso
    y cuya fecha ya pasó sin aprobación no se ejecuta (regla de la bandeja: sin respuesta, nada).
    """
    fecha = v.operacion.fecha_programada
    if sol == "aprobada":
        return ("prog", "Aprobada · programada") if fecha > hoy else ("hecha", "Aprobada y hecha")
    if sol == "vencida":
        return "nohecha", "Venció · no se ejecutó"
    if fecha > hoy:
        return "prog", "Programada"
    if fecha == hoy:
        return "hoy", "Hoy"
    if v.estado == "auto":
        return "hecha", "Hecha"
    if v.estado == "requiere_aprobacion":
        return "nohecha", "No se ejecutó · sin permiso"
    return "nohecha", "No se ejecuta"


def resumen(propuesta: Propuesta, resueltas: dict | None = None) -> dict[str, int]:
    """Conteo por estado. Con `resueltas` (de la bandeja), lo ya aprobado deja de contar como "espera tu permiso"."""
    conteo = {"total": len(propuesta.veredictos), "auto": 0, "requiere_aprobacion": 0, "bloqueada": 0, "aprobada": 0}
    for v in propuesta.veredictos:
        conteo["aprobada" if estado_solicitud(v, resueltas) == "aprobada" else v.estado] += 1
    return conteo


def html_calendario(propuesta: Propuesta, politica: Politica, hoy: date, resueltas: dict | None = None) -> str:
    """HTML del calendario del mes del pago."""
    inicio = propuesta.ingreso.fecha
    anio, mes = inicio.year, inicio.month
    por_dia: dict[date, list[Veredicto]] = defaultdict(list)
    for v in propuesta.veredictos:
        por_dia[v.operacion.fecha_programada].append(v)

    tramos = sorted(v.operacion.fecha_programada for v in propuesta.veredictos if v.operacion.categoria == "escalonado")
    numero_tramo = {f: i + 1 for i, f in enumerate(tramos)}

    gastos: dict[date, list[str]] = defaultdict(list)
    for g in politica.gastos_fijos:
        f = fecha_del_gasto(g, inicio)
        gastos[f].append(f"<div class='evt'>Pagas {escape(g.nombre)}<b>${fmt_cop(g.monto_cop)}</b>"
                         f"<span>ya convertido antes</span></div>")

    # Las columnas (días de la semana) donde hay operaciones van más anchas, para que las fichas respiren.
    columnas_hl = {d.weekday() for d in por_dia}
    plantilla = " ".join("minmax(0,2fr)" if i in columnas_hl else "minmax(96px,1fr)" for i in range(7))
    partes = [f"<div class='sl-cal-wrap'><div class='sl-cal' style='grid-template-columns:{plantilla}'>"]
    partes += [f"<div class='wd{' hl' if i in columnas_hl else ''}'>{d}</div>" for i, d in enumerate(DIAS_SEMANA)]

    primero = date(anio, mes, 1)
    ultimo = date(anio, mes, calendar.monthrange(anio, mes)[1])
    dia = primero - timedelta(days=primero.weekday())
    fin = ultimo + timedelta(days=6 - ultimo.weekday())
    while dia <= fin:
        if dia.month != mes:
            partes.append(f"<div class='day out'><div class='dn'>{dia.day}</div></div>")
        else:
            ops = por_dia.get(dia, [])
            clases = "day" + (" hot" if ops else "") + (" today" if dia == hoy else "")
            cab = f"<div class='dn'>{dia.day}</div>"
            if dia == hoy or dia == inicio:
                etiqueta = "Hoy · llega el pago" if dia == inicio == hoy else ("Hoy" if dia == hoy else "Llega el pago")
                cab = f"<div class='dh'><span class='dn'>{dia.day}</span><span class='tag'>{etiqueta}</span></div>"
            fichas = []
            for v in ops:
                op = v.operacion
                sol = estado_solicitud(v, resueltas)
                texto = _texto(v, numero_tramo.get(op.fecha_programada), len(tramos), sol)
                clave, cuando = momento(v, hoy, sol)
                clase = "ok" if sol == "aprobada" else CLASE[v.estado]
                # En los últimos días de la semana la nube se abre hacia la izquierda para no salirse de la pantalla.
                lado = " der" if dia.weekday() >= 4 else ""
                fichas.append(
                    f"<div class='chip {clase} m-{clave}{lado}' tabindex='0'><i class='dot'></i>"
                    f"<div><b>{fmt_usd(op.monto)} {op.desde} → {op.hacia or ''}</b><span>{escape(texto)}</span>"
                    f"<em>{escape(cuando)}</em></div>{_nube(v, texto, hoy, sol)}</div>"
                )
            partes.append(f"<div class='{clases}'>{cab}{''.join(fichas)}{''.join(gastos.get(dia, []))}</div>")
        dia += timedelta(days=1)
    partes.append("</div></div>")
    return "".join(partes)
