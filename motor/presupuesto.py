"""Presupuesto mensual en USD: gastado del mes (observado) vs tope de la persona. Determinista, sin red."""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional

from pydantic import BaseModel

from motor.metas import Gasto

CENT = Decimal("0.01")
UMBRALES = (100, 80)  # de mayor a menor: al pasar el 100 % se avisa solo ese


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


class EstadoPresupuesto(BaseModel):
    definido: bool
    mes: str
    presupuesto_usd: Optional[Decimal] = None
    gastado_usd: Decimal = Decimal("0")
    restante_usd: Optional[Decimal] = None
    porcentaje: Optional[Decimal] = None
    origen: str = "observado"  # el gastado sale de transacciones de Belo


def gastado_en_mes(gastos: Iterable[Gasto], hoy: date) -> Decimal:
    return _q(sum((g.monto_usd for g in gastos if (g.fecha.year, g.fecha.month) == (hoy.year, hoy.month)),
                  Decimal("0")))


def estado_presupuesto(presupuesto: Optional[Decimal], gastos: Iterable[Gasto], hoy: date) -> EstadoPresupuesto:
    gastado = gastado_en_mes(gastos, hoy)
    mes = hoy.strftime("%Y-%m")
    if not presupuesto or presupuesto <= 0:
        return EstadoPresupuesto(definido=False, mes=mes, gastado_usd=gastado)
    return EstadoPresupuesto(definido=True, mes=mes, presupuesto_usd=_q(presupuesto), gastado_usd=gastado,
                             restante_usd=_q(presupuesto - gastado),
                             porcentaje=(gastado * 100 / presupuesto).quantize(Decimal("0.1"), ROUND_HALF_UP))


def umbral_alcanzado(est: EstadoPresupuesto) -> Optional[int]:
    """80 o 100 si el gasto del mes llegó a ese porcentaje; None si no hay presupuesto o va por debajo."""
    if not est.definido or est.porcentaje is None:
        return None
    for u in UMBRALES:
        if est.porcentaje >= u:
            return u
    return None


def excede(est: EstadoPresupuesto, pago_usd: Decimal) -> bool:
    return est.definido and est.gastado_usd + pago_usd > est.presupuesto_usd


def texto_aviso(est: EstadoPresupuesto, umbral: int) -> str:
    if umbral >= 100:
        return (f"Superaste tu presupuesto de {est.mes}: llevas {est.gastado_usd} de {est.presupuesto_usd} USD "
                "(gastos observados en Belo).")
    return (f"Ya llevas el {est.porcentaje} % de tu presupuesto de {est.mes}: {est.gastado_usd} de "
            f"{est.presupuesto_usd} USD (gastos observados en Belo).")
