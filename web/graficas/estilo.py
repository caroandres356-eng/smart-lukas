"""Sistema visual común de las gráficas de Smart Lukas.

Colores, letras de ruta, formato de pesos y estilo de ECharts para que todas se vean como un mismo sistema.

Decisiones:
- Todas las gráficas son de ECharts: web/graficas/ arma el dict de opciones y web/ lo dibuja con componentes.echarts.
- Cada ruta tiene SU color (el color sigue a la ruta, no a su puesto): B verde, A azul, C rosa.
  La paleta pasó el validador de daltonismo y contraste. La elegida además va más gruesa.
"""

from __future__ import annotations

from decimal import Decimal

from motor.rutas import RUTA_A, RUTA_B, RUTA_C, fmt_cop, fmt_usd

# --------------------------------------------------------------------------- colores

VERDE = "#2e7d32"  # ruta elegida / lo que se decide (igual que web/rutas.py)
GRIS = "#9e9e9e"  # rutas no elegidas

AZUL = "#3b6fd8"  # ruta A · Todo hoy
ROSA = "#e0558f"  # ruta C · Mitad y mitad
TEAL = "#1f7a8c"  # dinero que queda rindiendo en USDT
TINTA = "#17201b"  # texto principal (igual que el tema)
TINTA_2 = "#4d5a53"  # texto secundario sobre fondo blanco (contraste 6:1)

FUENTE = 'Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'

LETRAS = {RUTA_A: "A", RUTA_B: "B", RUTA_C: "C"}
COLOR_RUTA = {RUTA_A: AZUL, RUTA_B: VERDE, RUTA_C: ROSA}


def color_ruta(nombre: str) -> str:
    return COLOR_RUTA.get(nombre, GRIS)


# --------------------------------------------------------------------------- ECharts

# streamlit-echarts (0.7) reconoce una función de JavaScript cuando va envuelta en este marcador
# (es lo que hace su clase JsCode). Lo generamos aquí para que web/graficas/ no importe Streamlit.
_MARCA_JS = "--x_x--0_0--"


def js(codigo: str) -> str:
    """Función de JavaScript para una opción de ECharts (formateadores de ejes y tooltips)."""
    return f"{_MARCA_JS}{codigo}{_MARCA_JS}"


JS_PESOS = "function(v){return '$'+Math.round(v).toLocaleString('es-CO');}"
JS_USD = "function(v){return Number(v).toLocaleString('es-CO',{maximumFractionDigits:2})+' USD';}"

TEXTO_ECHARTS = {"fontFamily": FUENTE, "color": TINTA}
TOOLTIP_ECHARTS = {
    "backgroundColor": TINTA,
    "borderWidth": 0,
    "padding": [10, 12],
    "textStyle": {"color": "#e7ece9", "fontFamily": FUENTE, "fontSize": 12},
    "extraCssText": "border-radius:10px;box-shadow:0 6px 20px rgba(0,0,0,.18);",
}


# --------------------------------------------------------------------------- formato


def pesos(valor: Decimal) -> str:
    """Decimal -> "$2.612.480" (usa el formato del motor; web.estado.fmt_cop importa Streamlit)."""
    signo = "-" if valor < 0 else ""
    return f"{signo}${fmt_cop(abs(valor))}"


def pesos_con_signo(valor: Decimal) -> str:
    """Decimal -> "+$6.949" / "-$1.200" / "$0"."""
    if valor == 0:
        return "$0"
    return ("+" if valor > 0 else "-") + f"${fmt_cop(abs(valor))}"


def dolares(valor: Decimal) -> str:
    """Decimal -> "650 USD" o "454,55 USD"."""
    return f"{fmt_usd(valor)} USD"
