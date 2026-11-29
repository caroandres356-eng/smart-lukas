"""Gráfica de Escenarios · "¿Y si el dólar cambia durante el mes?" (curva de ECharts).

Eje X: cuánto se mueve el dólar en el mes (−10 % … +10 %). Eje Y: pesos de más (o de menos) de cada
ruta frente a «Todo hoy». La curva de la elegida cruza $0 justo en el punto de equilibrio, que se
marca con un punto. Arriba de $0 (verde) esperar conviene; abajo (rosa), convertir todo hoy.

No calcula nada: cada punto es un Escenario de web.analisis.escenarios.curva (el motor en cada %), y el
equilibrio viene de web.analisis.escenarios.punto_equilibrio. Devuelve el dict de opciones de ECharts.
"""

from __future__ import annotations

from decimal import Decimal

from web.analisis.escenarios import Escenario
from motor.rutas import RUTA_A
from web.graficas import estilo

VERDE_SUAVE = "#e8f3ea"
ROSA_SUAVE = "#fdeef4"
ROSA_TEXTO = "#9c2a5a"

JS_PESOS_SIGNO = ("function(v){v=Math.round(v);return (v>0?'+':v<0?'-':'')+'$'+Math.abs(v).toLocaleString('es-CO');}")
JS_PCT = "function(v){return (v>0?'+':'')+v+' %';}"
JS_TOOLTIP = (
    "function(ps){var f=" + JS_PESOS_SIGNO + ";var x=ps[0].value[0];"
    "var t=x==0?'El dólar se mantiene':(x>0?'El dólar sube ':'El dólar baja ')+Math.abs(x)+' %';"
    "return '<b>'+t+'</b><br>'+ps.map(function(p){return p.marker+p.seriesName.split(' (')[0]+': <b>'+f(p.value[1])+'</b>';})"
    ".join('<br>')+'<br><span style=\"opacity:.7\">frente a «Todo hoy» · escenario, no promesa</span>';}"
)


def diferencias(curva: list[Escenario], ruta: str) -> list[tuple[Decimal, Decimal]]:
    """[(variación %, pesos de la ruta − pesos de «Todo hoy»)] a lo largo de la curva."""
    return [(e.variacion_pct, e.ruta(ruta).cop_final - e.ruta(RUTA_A).cop_final) for e in curva]


def opciones_curva(curva: list[Escenario], elegida: str, equilibrio: Decimal | None, actual_pct: Decimal) -> dict:
    """Opciones de ECharts. `equilibrio` es cuánto tiene que BAJAR el dólar (positivo); `actual_pct` es el control."""
    nombres = [r.nombre for r in curva[0].rutas if r.nombre != RUTA_A]
    limite = max(abs(e.variacion_pct) for e in curva)
    series: list[dict] = []
    leyenda: list[str] = []

    # Las no elegidas primero (quedan detrás); la elegida al final, encima.
    for nombre in sorted(nombres, key=lambda n: n == elegida):
        es_elegida = nombre == elegida
        nunca_valida = all(not e.ruta(nombre).valida for e in curva)
        rotulo = f"{estilo.LETRAS.get(nombre, '')} · {nombre}" + (" (no cubre tus gastos)" if nunca_valida else "")
        leyenda.append(rotulo)
        color = estilo.color_ruta(nombre)
        serie: dict = {
            "name": rotulo, "type": "line", "showSymbol": False, "z": 4 if es_elegida else 2,
            "data": [[float(p), float(d)] for p, d in diferencias(curva, nombre)],
            "lineStyle": {"color": color, "width": 3.5 if es_elegida else 2, "type": "dashed" if nunca_valida else "solid"},
            "itemStyle": {"color": color},
            "emphasis": {"focus": "series"},
        }
        if es_elegida:
            actual = next((d for p, d in diferencias(curva, nombre) if p == actual_pct), None)
            puntos: list[dict] = []
            if equilibrio is not None:
                puntos.append({
                    "coord": [float(-equilibrio), 0], "symbolSize": 13,
                    "itemStyle": {"color": "#ffffff", "borderColor": color, "borderWidth": 3},
                    "label": {
                        "show": True, "position": "bottom", "distance": 10, "backgroundColor": "#ffffff",
                        "borderColor": "#e3e8e5", "borderWidth": 1, "borderRadius": 8, "padding": [6, 9], "lineHeight": 16,
                        "formatter": "{b|Punto de equilibrio}\n{s|si el dólar baja más de "
                                     + str(equilibrio).replace(".", ",") + " %}",
                        "rich": {"b": {"fontWeight": 700, "color": estilo.TINTA}, "s": {"color": estilo.TINTA_2, "fontSize": 11}},
                    },
                })
            if actual is not None:
                puntos.append({"coord": [float(actual_pct), float(actual)], "symbolSize": 11, "label": {"show": False},
                               "itemStyle": {"color": color, "borderColor": "#ffffff", "borderWidth": 2.5}})
            serie["markPoint"] = {"symbol": "circle", "tooltip": {"show": False}, "data": puntos}
            serie["markArea"] = {"silent": True, "data": [
                [{"yAxis": 0, "itemStyle": {"color": VERDE_SUAVE, "opacity": 0.6},
                  "label": {"show": True, "position": "insideTopLeft", "color": estilo.VERDE, "fontWeight": 700,
                            "formatter": "Esperar conviene"}}, {"yAxis": "max"}],
                [{"yAxis": "min", "itemStyle": {"color": ROSA_SUAVE, "opacity": 0.6},
                  "label": {"show": True, "position": "insideBottomRight", "color": ROSA_TEXTO, "fontWeight": 700,
                            "formatter": "Convertir todo hoy conviene"}}, {"yAxis": 0}],
            ]}
            serie["markLine"] = {"symbol": "none", "silent": True, "data": [
                {"yAxis": 0, "lineStyle": {"color": estilo.TINTA_2, "type": "solid", "width": 1.2},
                 "label": {"formatter": "«Todo hoy»", "position": "insideEndTop", "color": estilo.TINTA_2}},
                {"xAxis": float(actual_pct), "lineStyle": {"color": estilo.TINTA, "type": "dotted", "width": 1.5},
                 "label": {"formatter": "tú", "color": estilo.TINTA, "fontWeight": 700}},
            ]}
        series.append(serie)

    return {
        "backgroundColor": "transparent",
        "textStyle": estilo.TEXTO_ECHARTS,
        "animationDuration": 900,
        "grid": {"left": 76, "right": 28, "top": 46, "bottom": 52},
        "legend": {"data": leyenda[::-1], "top": 0, "left": 0, "icon": "roundRect", "itemWidth": 18, "itemHeight": 4,
                   "textStyle": {"color": estilo.TINTA_2, "fontSize": 12}},
        "tooltip": {**estilo.TOOLTIP_ECHARTS, "trigger": "axis", "formatter": estilo.js(JS_TOOLTIP),
                    "axisPointer": {"type": "line", "lineStyle": {"color": "#9aa7a0"}}},
        "xAxis": {
            "type": "value", "min": -float(limite), "max": float(limite), "interval": 2,
            "name": "Cuánto se mueve el dólar en el mes", "nameLocation": "middle", "nameGap": 32,
            "nameTextStyle": {"color": estilo.TINTA_2, "fontSize": 12},
            "axisLabel": {"color": estilo.TINTA_2, "formatter": estilo.js(JS_PCT)},
            "axisLine": {"lineStyle": {"color": "#cfd8d3"}}, "axisTick": {"show": False}, "splitLine": {"show": False},
        },
        "yAxis": {
            "type": "value", "name": "COP frente a «Todo hoy»", "nameTextStyle": {"color": estilo.TINTA_2, "fontSize": 11},
            "axisLabel": {"color": estilo.TINTA_2, "formatter": estilo.js(JS_PESOS_SIGNO)},
            "splitLine": {"lineStyle": {"color": "#eef1ef"}},
        },
        "series": series,
    }
