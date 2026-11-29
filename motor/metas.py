"""Metas y reglas: gastos por categoría, factibilidad de una meta y cambio validado de reglas.

Determinista y sin red. Una meta solo sale de plata OBSERVADA y libre (después de colchón y compromisos);
los cobros esperados son estimados y no cuentan. Lo proyectado nunca se llama "ahorro".
"""

from __future__ import annotations

import math
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field, ValidationError

from core.modelos import Activo, GastoFijo, Meta, Politica
from motor.saldo_seguro import SaldoSeguro

CENT = Decimal("0.01")
RECORTE_MAX_PCT = Decimal("30")  # tope de recorte razonable por categoría
CAMPOS_ENTEROS = {"vence_en_segundos", "max_interrupciones_dia"}
CAMPOS_EDITABLES = CAMPOS_ENTEROS | {
    "auto_max_usd_por_operacion", "auto_max_usd_por_dia", "impuestos_pct", "colchon_usd",
    "presupuesto_mensual_usd",
}


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


class Gasto(BaseModel):
    """Gasto observado (derivado de `belo_list_transactions`), ya en USD."""

    categoria: str
    monto_usd: Decimal = Field(gt=0)
    fecha: date
    activo: Activo = "USDC"


class Recorte(BaseModel):
    categoria: str
    gasto_mensual_usd: Decimal
    recorte_usd: Decimal


class EvaluacionMeta(BaseModel):
    posible: bool
    falta_usd: Decimal
    libre_usd: Decimal
    aporte_mensual_usd: Decimal = Decimal("0")
    recortes: list[Recorte] = Field(default_factory=list)
    origen: Literal["saldo_libre", "recortes", "ninguno"] = "ninguno"
    motivo: str = ""


def gastos_por_categoria(gastos: list[Gasto], meses: int = 1) -> dict[str, Decimal]:
    """Promedio mensual por categoría, de mayor a menor."""
    meses = max(1, meses)
    tot: dict[str, Decimal] = {}
    for g in gastos:
        k = " ".join(g.categoria.lower().split())
        tot[k] = tot.get(k, Decimal("0")) + g.monto_usd
    prom = {k: _q(v / meses) for k, v in tot.items()}
    return dict(sorted(prom.items(), key=lambda kv: kv[1], reverse=True))


def evaluar_meta(meta: Meta, saldo: SaldoSeguro, gastos_mensuales: dict[str, Decimal],
                 hoy: date) -> EvaluacionMeta:
    """¿Se puede cumplir la meta sin romper colchón ni compromisos?

    1) Si lo que falta cabe en el saldo libre observado, sale de ahí.
    2) Si no, y hay fecha límite, propone recortes (máx. 30 % por categoría) para el aporte mensual.
    3) Si tampoco alcanza, es imposible y se dice por qué.
    """
    if not saldo.determinable:
        return EvaluacionMeta(posible=False, falta_usd=Decimal("0"), libre_usd=Decimal("0"),
                              motivo=saldo.mensaje)
    falta = _q(max(meta.objetivo - meta.apartado, Decimal("0")))
    libre = max(saldo.libre_usd, Decimal("0"))
    if falta == 0:
        return EvaluacionMeta(posible=True, falta_usd=falta, libre_usd=libre, origen="saldo_libre",
                              motivo="La meta ya está completa.")
    if falta <= libre:
        return EvaluacionMeta(
            posible=True, falta_usd=falta, libre_usd=libre, origen="saldo_libre",
            motivo=f"Salen {falta} USD del saldo libre y quedan {_q(libre - falta)} USD libres; "
                   "el colchón y los compromisos no se tocan.")
    if not meta.fecha_limite or meta.fecha_limite <= hoy:
        return EvaluacionMeta(
            posible=False, falta_usd=falta, libre_usd=libre,
            motivo=f"Faltan {falta} USD y el saldo libre es {libre} USD. Sin fecha límite futura "
                   "no se puede repartir en aportes.")
    meses = max(1, math.ceil((meta.fecha_limite - hoy).days / 30))
    aporte = _q((falta - libre) / meses)
    recortes: list[Recorte] = []
    restante = aporte
    for cat, gasto in gastos_mensuales.items():
        if restante <= 0:
            break
        r = min(_q(gasto * RECORTE_MAX_PCT / Decimal("100")), restante)
        if r > 0:
            recortes.append(Recorte(categoria=cat, gasto_mensual_usd=gasto, recorte_usd=r))
            restante -= r
    if restante > 0:
        return EvaluacionMeta(
            posible=False, falta_usd=falta, libre_usd=libre, aporte_mensual_usd=aporte,
            motivo=f"Faltan {falta} USD; harían falta {aporte} USD al mes y recortando hasta "
                   f"{RECORTE_MAX_PCT} % de tus gastos no alcanza.")
    return EvaluacionMeta(
        posible=True, falta_usd=falta, libre_usd=libre, aporte_mensual_usd=aporte,
        recortes=recortes, origen="recortes",
        motivo=f"Se puede en {meses} mes(es) apartando {aporte} USD al mes, recortando gastos.")


class ReglaInvalida(ValueError):
    """El cambio de regla no es válido; la política no se modifica."""


def cambiar_regla(politica: Politica, campo: str, valor: str | Decimal | int, *,
                  almacen=None, usuario_id: Optional[int] = None) -> tuple[Politica, Optional[int]]:
    """Devuelve (política nueva, versión guardada). Valida con `Politica`; no muta la original.

    Si se pasa `almacen` y `usuario_id`, guarda una versión nueva (el historial no se sobrescribe).
    """
    if campo not in CAMPOS_EDITABLES:
        raise ReglaInvalida(f"No se puede cambiar '{campo}'. Opciones: {', '.join(sorted(CAMPOS_EDITABLES))}.")
    try:
        nuevo = int(valor) if campo in CAMPOS_ENTEROS else Decimal(str(valor))
        datos = politica.model_dump(mode="python")
        datos[campo] = nuevo
        nueva = Politica.model_validate(datos)
    except (ValidationError, ArithmeticError, ValueError) as e:
        raise ReglaInvalida(f"Valor inválido para '{campo}': {valor}.") from e
    if nueva.auto_max_usd_por_operacion > nueva.auto_max_usd_por_dia:
        raise ReglaInvalida("El tope por operación no puede ser mayor que el tope por día.")
    version = None
    if almacen is not None and usuario_id is not None:
        version = almacen.guardar_politica(usuario_id, nueva.model_dump(mode="json"))
    return nueva, version


def cambiar_gastos_fijos(politica: Politica, gastos: list[GastoFijo], *,
                         almacen=None, usuario_id: Optional[int] = None) -> tuple[Politica, Optional[int]]:
    """Valida y versiona la lista de gastos fijos sin mutar la política vigente."""
    try:
        datos = politica.model_dump(mode="python")
        datos["gastos_fijos"] = gastos
        nueva = Politica.model_validate(datos)
    except ValidationError as e:
        raise ReglaInvalida("La lista de gastos fijos no es válida.") from e
    version = None
    if almacen is not None and usuario_id is not None:
        version = almacen.guardar_politica(usuario_id, nueva.model_dump(mode="json"))
    return nueva, version
