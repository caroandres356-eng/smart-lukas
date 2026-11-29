"""Gráfica de Rutas · "La ruta B te deja $X más que convertir todo hoy" (barras de ECharts).

Misma idea honesta que web/graficas/rutas.py: barras de DIFERENCIA frente a «Todo hoy» que empiezan en $0
(las 3 rutas dejan ~2,6 M y se separan por miles). Ahora en ECharts, animada y con el estilo del Panel:
cada ruta con su color, la elegida resaltada y la que no cubre los gastos con rayas.
Datos: Propuesta del motor (cop_final, valida, ahorro_cop). Devuelve el dict de opciones de ECharts.
"""

from __future__ import annotations

from decimal import Decimal

from core.modelos import Propuesta
from motor.rutas import RUTA_A
from web.graficas import estilo

RAYAS = {"symbol": "rect", "dashArrayX": [1, 0], "dashArrayY": [3, 5], "rotation": -0.785,
         "color": "rgba(255,255,255,0.6)"}


def diferencia(propuesta: Propuesta, nombre: str) -> Decimal:
    """Pesos de la ruta frente a «Todo hoy» (para la elegida, el ahorro que reporta el motor)."""
    todo_hoy = next(r for r in propuesta.rutas if r.nombre == RUTA_A)
    if nombre == propuesta.elegida:
        return propuesta.ahorro_cop
    return next(r for r in propuesta.rutas if r.nombre == nombre).cop_final - todo_hoy.cop_final


def titulo_rutas(propuesta: Propuesta) -> tuple[str, str]:
    """(título, subtítulo) con la conclusión, para la tarjeta que contiene la gráfica."""
    elegida = propuesta.ruta_elegida()
    todo_hoy = next(r for r in propuesta.rutas if r.nombre == RUTA_A)
    if propuesta.ahorro_cop > 0:
        titulo = (f"La ruta {estilo.LETRAS.get(elegida.nombre, '')} te deja {estilo.pesos(propuesta.ahorro_cop)} "
                  "más que convertir todo hoy")
    else:
        titulo = "Este mes conviene convertir todo hoy"
    return titulo, f"Terminas con {estilo.pesos(elegida.cop_final)} en vez de {estilo.pesos(todo_hoy.cop_final)}."


def opciones_rutas(propuesta: Propuesta) -> dict:
    nombres, barras = [], []
    for ruta in propuesta.rutas:  # orden fijo A, B, C: el color sigue a la ruta, no a su puesto
        es_elegida = ruta.nombre == propuesta.elegida
        dif = diferencia(propuesta, ruta.nombre)
        if ruta.nombre == RUTA_A:
            texto = f"referencia · {estilo.pesos(ruta.cop_final)}"
        else:
            texto = estilo.pesos_con_signo(dif)
        if es_elegida:
            texto += "  ✓ elegida"
        if not ruta.valida:
            texto += " · no cubre tus gastos"
        nombres.append(f"{estilo.LETRAS.get(ruta.nombre, '')} · {ruta.nombre}")
        barras.append({
            "value": float(dif),
            "name": ruta.nombre,
            "pesos": estilo.pesos(ruta.cop_final),
            "itemStyle": {"color": estilo.color_ruta(ruta.nombre), "borderRadius": [0, 8, 8, 0],
                          "opacity": 1 if ruta.valida else 0.55, **({"decal": RAYAS} if not ruta.valida else {})},
            "label": {"show": True, "position": "right", "formatter": texto,
                      "color": estilo.VERDE if es_elegida else estilo.TINTA_2, "fontWeight": 800 if es_elegida else 600},
        })
    maximo = max([b["value"] for b in barras] + [0.0])
    minimo = min([b["value"] for b in barras] + [0.0])
    return {
        "backgroundColor": "transparent",
        "textStyle": estilo.TEXTO_ECHARTS,
        "animationDuration": 1100,
        "animationEasing": "cubicOut",
        "aria": {"enabled": True, "decal": {"show": False}},
        "grid": {"left": 250, "right": 230, "top": 10, "bottom": 34},
        "tooltip": {**estilo.TOOLTIP_ECHARTS, "trigger": "item", "formatter": estilo.js(
            "function(p){var v=Math.round(p.value);var s=(v>0?'+':v<0?'-':'')+'$'+Math.abs(v).toLocaleString('es-CO');"
            "return '<b>'+p.name+'</b><br>Pesos finales: '+p.data.pesos+(v!==0?'<br>Frente a «Todo hoy»: '+s:'');}")},
        "xAxis": {"type": "value", "min": min(minimo * 1.1, 0), "max": maximo * 1.15 or 1,
                  "name": "COP frente a «Todo hoy»", "nameLocation": "middle", "nameGap": 24,
                  "nameTextStyle": {"color": estilo.TINTA_2, "fontSize": 11},
                  "axisLabel": {"color": estilo.TINTA_2, "formatter": estilo.js(
                      "function(v){v=Math.round(v);return (v>0?'+':v<0?'-':'')+'$'+Math.abs(v).toLocaleString('es-CO');}")},
                  "splitLine": {"lineStyle": {"color": "#eef1ef"}}},
        "yAxis": {"type": "category", "inverse": True, "data": nombres,
                  "axisLabel": {"color": estilo.TINTA, "fontSize": 13, "fontWeight": 600},
                  "axisLine": {"show": False}, "axisTick": {"show": False}},
        "series": [{"type": "bar", "barWidth": 26, "data": barras, "showBackground": True,
                    "backgroundStyle": {"color": "#f0f2f1", "borderRadius": [0, 8, 8, 0]}}],
    }
