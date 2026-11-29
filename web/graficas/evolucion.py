"""Serie de la evolución de los pesos durante el mes, por ruta (la dibuja web/graficas/evolucion_echarts.py).

Cada punto son los pesos ya convertidos hasta ese día. No es un cálculo nuevo: suma las operaciones
que armó el motor (`Ruta.operaciones`) con la misma tasa del motor (`motor.rutas.tasa_neta`), día por día.
El último punto de cada ruta coincide con su `cop_final` (lo verifica tests/test_viz.py).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from core.modelos import Cotizacion, Ruta
from motor.rutas import DIAS_PERIODO, cop, tasa_neta

MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")


def serie_pesos(ruta: Ruta, historico: list[Cotizacion]) -> list[tuple[date, Decimal]]:
    """[(fecha, COP acumulados hasta esa fecha)] para los 30 días del periodo."""
    periodo = historico[:DIAS_PERIODO]
    tasas = {c.fecha: tasa_neta(c) for c in periodo}
    serie, acumulado = [], Decimal(0)
    hacia_cop = sorted((o for o in ruta.operaciones if o.hacia == "COP"), key=lambda o: o.fecha_programada)
    i = 0
    for cot in periodo:
        while i < len(hacia_cop) and hacia_cop[i].fecha_programada <= cot.fecha:
            acumulado += hacia_cop[i].monto * tasas[hacia_cop[i].fecha_programada]
            i += 1
        serie.append((cot.fecha, cop(acumulado)))
    return serie
