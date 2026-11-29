"""Saldo seguro: cuánto es realmente libre vs comprometido en un horizonte (determinista, sin red).

Todo se valora en USD. USDC/USDT valen 1; otros activos (COLt) necesitan `tasas_usd`;
si falta una tasa que se necesita, el resultado dice "no se puede determinar" (nunca inventa).
Observado = saldo de Belo. Los cobros esperados son ESTIMADOS: no suman al libre.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from pydantic import BaseModel, Field

from core.modelos import CobroEsperado, Compromiso, GastoFijo
from motor.rutas import fecha_del_gasto

CENT = Decimal("0.01")
_ESTABLES = {"USDC": Decimal("1"), "USDT": Decimal("1"), "USD": Decimal("1")}


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


class PuntoLinea(BaseModel):
    fecha: date
    saldo_usd: Decimal
    cubierto: bool


class SaldoSeguro(BaseModel):
    determinable: bool
    faltantes: list[str] = Field(default_factory=list, description="Activos sin tasa a USD.")
    horizonte_hasta: date
    saldo_observado_usd: Decimal = Decimal("0")
    colchon_usd: Decimal = Decimal("0")
    comprometido_usd: Decimal = Decimal("0")
    libre_usd: Decimal = Decimal("0")  # observado - colchón - comprometido (puede ser negativo)
    cobros_estimados_usd: Decimal = Decimal("0")  # ESTIMADO, ya sin impuestos; no es disponible
    impuestos_reservados_usd: Decimal = Decimal("0")
    libre_si_cobran_usd: Decimal = Decimal("0")  # estimado
    cobertura_ok: bool = True  # el saldo (sin cobros) nunca baja del colchón en el horizonte
    primer_descubierto: Optional[date] = None
    linea: list[PuntoLinea] = Field(default_factory=list)
    mensaje: str = ""


def _tasa(activo: str, tasas: dict[str, Decimal], ajuste: Decimal) -> Optional[Decimal]:
    if activo in _ESTABLES:
        return _ESTABLES[activo]
    t = tasas.get(activo)
    return None if t is None else Decimal(t) * ajuste


def _compromisos_fijos(gastos: list[GastoFijo], hoy: date, fin: date) -> list[Compromiso]:
    salida: list[Compromiso] = []
    for gasto in gastos:
        if gasto.monto_cop == 0:
            continue
        fecha = fecha_del_gasto(gasto, hoy)
        while fecha <= fin:
            salida.append(Compromiso(
                nombre=gasto.nombre, monto=gasto.monto_cop, activo="COP", fecha=fecha, recurrente=True
            ))
            fecha = fecha_del_gasto(gasto, fecha + timedelta(days=1))
    return salida


def calcular_saldo_seguro(
    saldos: dict[str, Decimal],
    compromisos: list[Compromiso],
    cobros: list[CobroEsperado],
    hoy: date,
    horizonte_dias: int = 30,
    colchon_usd: Decimal = Decimal("0"),
    impuestos_pct: Decimal = Decimal("0"),
    tasas_usd: Optional[dict[str, Decimal]] = None,
    atraso_cobro_dias: int = 0,
    variacion_cambio_pct: Decimal = Decimal("0"),
    gastos_fijos: Optional[list[GastoFijo]] = None,
) -> SaldoSeguro:
    """Calcula libre vs comprometido hasta `hoy + horizonte_dias`.

    - `tasas_usd`: USD por unidad de cada activo no estable (ej. COLt -> 0.00025).
    - `atraso_cobro_dias`: escenario, los cobros llegan N días tarde.
    - `variacion_cambio_pct`: escenario, los activos no estables cambian ±X puntos (-5 = baja 5 %).
    """
    tasas = tasas_usd or {}
    ajuste = Decimal("1") + Decimal(variacion_cambio_pct) / Decimal("100")
    fin = hoy + timedelta(days=horizonte_dias)
    vig_comp = [c for c in compromisos if hoy <= c.fecha <= fin]
    vig_comp.extend(_compromisos_fijos(gastos_fijos or [], hoy, fin))
    vig_cobros = [
        c for c in cobros
        if c.estado == "esperado" and hoy <= c.fecha_esperada + timedelta(days=atraso_cobro_dias) <= fin
    ]

    usados = {a for a, m in saldos.items() if m != 0} | {c.activo for c in vig_comp} | {c.activo for c in vig_cobros}
    faltantes = sorted(a for a in usados if _tasa(a, tasas, ajuste) is None)
    if faltantes:
        return SaldoSeguro(
            determinable=False, faltantes=faltantes, horizonte_hasta=fin,
            mensaje="No se puede determinar el saldo seguro: falta la tasa a USD de " + ", ".join(faltantes) + ".",
        )

    def usd(activo: str, monto: Decimal) -> Decimal:
        return monto * _tasa(activo, tasas, ajuste)  # type: ignore[operator]

    observado = sum((usd(a, m) for a, m in saldos.items() if m != 0), Decimal("0"))
    colchon = Decimal(colchon_usd)
    comprometido = sum((usd(c.activo, c.monto) for c in vig_comp), Decimal("0"))
    bruto_cobros = sum((usd(c.activo, c.monto) for c in vig_cobros), Decimal("0"))
    impuestos = bruto_cobros * Decimal(impuestos_pct) / Decimal("100")
    cobros_netos = bruto_cobros - impuestos
    libre = observado - colchon - comprometido

    # Línea de tiempo solo con lo seguro (saldo observado y compromisos): ¿cubre el colchón cada día?
    eventos: dict[date, Decimal] = {}
    for c in vig_comp:
        eventos[c.fecha] = eventos.get(c.fecha, Decimal("0")) - usd(c.activo, c.monto)
    acumulado = observado
    linea: list[PuntoLinea] = []
    primer: Optional[date] = None
    for f in sorted(eventos):
        acumulado += eventos[f]
        ok = acumulado >= colchon
        if not ok and primer is None:
            primer = f
        linea.append(PuntoLinea(fecha=f, saldo_usd=_q(acumulado), cubierto=ok))

    if primer:
        msg = f"Ojo: el {primer.isoformat()} el saldo baja del colchón. Libre hoy: {_q(libre)} USD."
    else:
        msg = f"Libre y seguro hasta {fin.isoformat()}: {_q(libre)} USD (sin contar cobros estimados)."
    return SaldoSeguro(
        determinable=True, horizonte_hasta=fin,
        saldo_observado_usd=_q(observado), colchon_usd=_q(colchon), comprometido_usd=_q(comprometido),
        libre_usd=_q(libre), cobros_estimados_usd=_q(cobros_netos), impuestos_reservados_usd=_q(impuestos),
        libre_si_cobran_usd=_q(libre + cobros_netos), cobertura_ok=primer is None,
        primer_descubierto=primer, linea=linea, mensaje=msg,
    )
