"""Gráficas de Pagos y redes y del atraso de cobros (barras de ECharts).

- opciones_redes: comisión de cada red para un activo; la que elige motor.redes.elegir_red en verde.
- opciones_atraso: "Libre si cobran" sin atraso vs con N días de atraso (dos SaldoSeguro del motor).
No calculan nada: solo dibujan EleccionRed y SaldoSeguro. Devuelven el dict de opciones de ECharts.
"""

from __future__ import annotations

from motor.redes import EleccionRed
from motor.saldo_seguro import SaldoSeguro
from web.graficas import estilo
from web.graficas.saldo import ROSA


def _barras_base(categorias: list[str], datos: list[dict], izquierda: int, derecha: int) -> dict:
    return {
        "backgroundColor": "transparent",
        "textStyle": estilo.TEXTO_ECHARTS,
        "animationDuration": 700,
        "grid": {"left": izquierda, "right": derecha, "top": 6, "bottom": 6, "containLabel": False},
        "xAxis": {"type": "value", "show": False, "min": 0},
        "yAxis": {"type": "category", "inverse": True, "data": categorias,
                  "axisLabel": {"color": estilo.TINTA, "fontWeight": 600, "fontSize": 13},
                  "axisLine": {"show": False}, "axisTick": {"show": False}},
        "series": [{"type": "bar", "barWidth": 20, "data": datos, "showBackground": True,
                    "backgroundStyle": {"color": "#f0f2f1", "borderRadius": [0, 6, 6, 0]}}],
    }


def opciones_redes(eleccion: EleccionRed, activo: str) -> dict:
    """Comisión por red (de la más barata a la más cara); la elegida en verde."""
    elegida = eleccion.red.nombre if eleccion.red else None
    datos = []
    for r in eleccion.alternativas:
        es = r.nombre == elegida
        texto = f"{estilo.fmt_usd(r.comision)} {activo}" + ("  ✓ más barata" if es else "")
        datos.append({"value": float(r.comision), "itemStyle": {"color": estilo.VERDE if es else estilo.GRIS,
                                                                "borderRadius": [0, 6, 6, 0]},
                      "label": {"show": True, "position": "right", "formatter": texto,
                                "color": estilo.VERDE if es else estilo.TINTA_2, "fontWeight": 800 if es else 600}})
    return _barras_base([r.nombre for r in eleccion.alternativas], datos, izquierda=86, derecha=150)


def opciones_atraso(base: SaldoSeguro, escenario: SaldoSeguro, dias: int) -> dict:
    """«Libre si cobran» sin atraso (gris) vs con `dias` de atraso (verde si no cambia, rosa si baja)."""
    baja = escenario.libre_si_cobran_usd < base.libre_si_cobran_usd
    filas = [("Sin atraso", base.libre_si_cobran_usd, estilo.GRIS),
             (f"Con {dias} {'día' if dias == 1 else 'días'}", escenario.libre_si_cobran_usd, ROSA if baja else estilo.VERDE)]
    datos = [{"value": max(float(v), 0.0), "itemStyle": {"color": color, "borderRadius": [0, 6, 6, 0]},
              "label": {"show": True, "position": "right", "formatter": f"{estilo.fmt_usd(v)} USD",
                        "color": estilo.TINTA, "fontWeight": 700}} for _, v, color in filas]
    return _barras_base([f for f, _, _ in filas], datos, izquierda=96, derecha=110)
