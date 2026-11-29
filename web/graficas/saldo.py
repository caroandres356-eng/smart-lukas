"""Gráfica de Saldo libre · "¿Te alcanza la plata hasta fin de mes?" (ECharts).

- Línea escalonada del saldo con LO SEGURO (saldo observado − compromisos), tal como la arma
  motor.saldo_seguro (SaldoSeguro.linea). Verde mientras cubre el colchón; rosa si baja de él.
- Línea punteada del colchón y franja rosa en los días bajo el colchón (PuntoLinea.cubierto=False).
- Cada compromiso con su nombre y monto sobre la línea.
- Los cobros esperados van como marcas punteadas "estimado" en su fecha: NO se suman a la línea,
  porque un cobro esperado nunca cuenta como dinero disponible.
No calcula saldos: solo dibuja lo que trae SaldoSeguro. Devuelve el dict de opciones de ECharts.
"""

from __future__ import annotations

from datetime import date

from core.modelos import CobroEsperado, Compromiso
from motor.saldo_seguro import SaldoSeguro
from web.graficas import estilo
from web.graficas.escenarios_echarts import ROSA_SUAVE

ROSA = "#d6336c"  # bajo el colchón (alerta), legible sobre blanco
# Fondo blanco detrás de cada etiqueta para que se lea sobre la línea y el área.
ETIQUETA = {"backgroundColor": "rgba(255,255,255,0.92)", "borderRadius": 6, "padding": [3, 6]}
JS_FECHA = ("function(v){var d=new Date(v);var m=['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];"
            "return d.getUTCDate()+' '+m[d.getUTCMonth()];}")


def tramos_descubiertos(saldo: SaldoSeguro) -> list[tuple[date, date]]:
    """[(desde, hasta)] de los tramos en que el saldo queda bajo el colchón según el motor."""
    tramos: list[tuple[date, date]] = []
    inicio: date | None = None
    for p in saldo.linea:
        if not p.cubierto and inicio is None:
            inicio = p.fecha
        elif p.cubierto and inicio is not None:
            tramos.append((inicio, p.fecha))
            inicio = None
    if inicio is not None:
        tramos.append((inicio, saldo.horizonte_hasta))
    return tramos


def tramo_rosa(puntos: list[tuple[date, object]], tramos: list[tuple[date, date]]) -> list[list]:
    """Puntos [fecha, USD] de la línea dentro de cada tramo bajo el colchón; un null separa los tramos."""
    salida: list[list] = []
    for desde, hasta in tramos:
        dentro = [[f.isoformat(), float(v)] for f, v in puntos if desde <= f < hasta]
        if not dentro:
            continue
        if salida:
            salida.append([desde.isoformat(), None])
        salida += dentro + [[hasta.isoformat(), dentro[-1][1]]]  # cierra el escalón hasta el fin del tramo
    return salida


def _monto(monto, activo: str) -> str:
    return f"{estilo.fmt_usd(monto)} {activo}"


def opciones_saldo(saldo: SaldoSeguro, hoy: date, compromisos: list[Compromiso], cobros: list[CobroEsperado]) -> dict:
    fin = saldo.horizonte_hasta
    # La línea del motor: hoy el saldo observado; luego un punto por cada fecha con compromisos.
    puntos = [(hoy, saldo.saldo_observado_usd)] + [(p.fecha, p.saldo_usd) for p in saldo.linea if hoy <= p.fecha <= fin]
    ultimo = puntos[-1][1]
    datos = [[f.isoformat(), float(v)] for f, v in puntos] + [[fin.isoformat(), float(ultimo)]]
    nivel = {f: v for f, v in puntos}

    # Nombre y monto de cada compromiso sobre su escalón (varios el mismo día van juntos).
    por_dia: dict[date, list[str]] = {}
    for c in compromisos:
        if hoy <= c.fecha <= fin:
            por_dia.setdefault(c.fecha, []).append(f"{c.nombre} −{_monto(c.monto, c.activo)}")
    marcas_gasto = [{"coord": [f.isoformat(), float(nivel.get(f, ultimo))], "name": " · ".join(n),
                     "label": {"formatter": "\n".join(n)}} for f, n in sorted(por_dia.items())]

    colchon = float(saldo.colchon_usd)
    techo = max([v for _, v in datos] + [colchon]) or 1.0
    # Cada cobro esperado: línea vertical punteada "estimado" en su fecha (no se suma al saldo).
    marcas_cobro = [
        {"xAxis": c.fecha_esperada.isoformat(),
         "lineStyle": {"color": estilo.TEAL, "type": "dashed", "width": 1.5},
         # Horizontal, arriba de la línea (insideEndTop la giraba a lo largo de la línea vertical).
         "label": {"formatter": f"{c.cliente} +{_monto(c.monto, c.activo)} (estimado)", "position": "end", "distance": 6,
                   "color": estilo.TEAL, "fontWeight": 700, "fontSize": 11, **ETIQUETA}}
        for c in sorted(cobros, key=lambda c: c.fecha_esperada) if hoy <= c.fecha_esperada <= fin
    ]

    serie = {
        "name": "Tu saldo (sin contar cobros)", "type": "line", "step": "end", "showSymbol": False,
        "data": datos, "lineStyle": {"width": 3, "color": estilo.VERDE}, "itemStyle": {"color": estilo.VERDE},
        "areaStyle": {"color": estilo.VERDE, "opacity": 0.12}, "z": 4,
        "markLine": {"symbol": "none", "silent": True, "data": [
            {"yAxis": colchon, "lineStyle": {"color": estilo.TINTA_2, "type": "dashed", "width": 1.3},
             "label": {"formatter": f"Tu colchón · {estilo.fmt_usd(saldo.colchon_usd)} USD", "position": "insideEndTop",
                       "color": estilo.TINTA_2}},
        ] + marcas_cobro},
        "markPoint": {
            "symbol": "circle", "symbolSize": 9, "tooltip": {"show": False},
            "itemStyle": {"color": "#ffffff", "borderColor": estilo.TINTA_2, "borderWidth": 2},
            "label": {"show": True, "position": "top", "distance": 10, "color": estilo.TINTA_2, "fontSize": 11,
                      "fontWeight": 600, "lineHeight": 15, **ETIQUETA},
            "data": marcas_gasto,
        },
        "markArea": {"silent": True, "itemStyle": {"color": ROSA_SUAVE, "opacity": 0.8},
                     "label": {"color": ROSA, "fontWeight": 700, "position": "insideTop"},
                     "data": [[{"xAxis": a.isoformat(), "name": "Bajo el colchón"}, {"xAxis": b.isoformat()}]
                              for a, b in tramos_descubiertos(saldo)]},
    }
    series = [serie]
    # Tramo rosa encima de la línea en los días bajo el colchón. Sin visualMap: su degradado por valor
    # revienta en el navegador con eje de tiempo ("Cannot read properties of undefined (reading 'coord')").
    rosa = tramo_rosa(puntos, tramos_descubiertos(saldo))
    if rosa:  # nunca una serie vacía: ECharts también falla al dibujar una serie sin datos
        series.append({"name": "Bajo el colchón", "type": "line", "step": "end", "showSymbol": False, "z": 5,
                       "data": rosa, "connectNulls": False, "tooltip": {"show": False},
                       "lineStyle": {"width": 3.5, "color": ROSA}, "itemStyle": {"color": ROSA}})
    return {
        "backgroundColor": "transparent",
        "textStyle": estilo.TEXTO_ECHARTS,
        "animationDuration": 1000,
        "grid": {"left": 64, "right": 40, "top": 40, "bottom": 40},
        "tooltip": {**estilo.TOOLTIP_ECHARTS, "trigger": "axis", "valueFormatter": estilo.js(estilo.JS_USD)},
        "xAxis": {"type": "time", "min": hoy.isoformat(), "max": fin.isoformat(),
                  "axisLabel": {"color": estilo.TINTA_2, "formatter": estilo.js(JS_FECHA)},
                  "axisLine": {"lineStyle": {"color": "#cfd8d3"}}, "axisTick": {"show": False}, "splitLine": {"show": False}},
        "yAxis": {"type": "value", "min": 0, "max": round(techo * 1.25, 2),
                  "axisLabel": {"color": estilo.TINTA_2, "formatter": "{value} USD"},
                  "splitLine": {"lineStyle": {"color": "#eef1ef"}}},
        "series": series,
    }
