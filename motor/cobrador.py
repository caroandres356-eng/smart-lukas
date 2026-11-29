"""Cobrador: registra cobros esperados, los concilia con depósitos observados y redacta recordatorios.

Determinista y sin red. Un cobro esperado es ESTIMADO hasta que un depósito observado lo cubre.
El recordatorio es solo texto: este módulo nunca envía nada.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

from core.modelos import Activo, CobroEsperado

CENT = Decimal("0.01")


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


class Deposito(BaseModel):
    """Depósito entrante observado (derivado de `belo_list_transactions`)."""

    id: str
    cliente: str
    monto: Decimal = Field(gt=0)
    activo: Activo = "USDC"
    fecha: date


class Conciliacion(BaseModel):
    cobro_id: str
    cliente: str
    estado: Literal["total", "parcial", "excedente", "vencido", "pendiente"]
    esperado: Decimal
    recibido: Decimal
    pendiente: Decimal  # lo que aún falta (0 si total/excedente)
    excedente: Decimal  # lo recibido de más (0 si no hay)
    dias_atraso: int = 0
    depositos: list[str] = Field(default_factory=list)
    origen: Literal["observado", "estimado"] = "estimado"


def registrar_cobro(cliente: str, monto: str | Decimal, fecha_esperada: date,
                    activo: Activo = "USDC") -> CobroEsperado:
    """Crea un cobro esperado (siempre `estimado` hasta conciliarse)."""
    return CobroEsperado(cliente=cliente.strip(), monto=Decimal(str(monto)),
                         activo=activo, fecha_esperada=fecha_esperada, origen="estimado")


def _clave(nombre: str) -> str:
    return " ".join(nombre.lower().split())


def conciliar(cobros: list[CobroEsperado], depositos: list[Deposito],
              hoy: date) -> list[Conciliacion]:
    """Cruza cobros con depósitos (mismo cliente y activo). Un depósito se usa una sola vez.

    Cobros más antiguos primero. Estado: total (cubierto exacto), excedente (recibido > esperado),
    parcial (algo, falta), vencido (nada o parcial y ya pasó la fecha), pendiente (aún a tiempo).
    """
    usados: set[str] = set()
    salida: dict[str, Conciliacion] = {}
    for c in sorted(cobros, key=lambda c: (c.fecha_esperada, c.id)):
        if c.estado == "cancelado":
            continue
        recibido = Decimal("0")
        ids: list[str] = []
        for d in sorted(depositos, key=lambda d: (d.fecha, d.id)):
            if d.id in usados or _clave(d.cliente) != _clave(c.cliente) or d.activo != c.activo:
                continue
            if recibido >= c.monto:
                break
            usados.add(d.id)
            recibido += d.monto
            ids.append(d.id)
        atraso = max((hoy - c.fecha_esperada).days, 0)
        if recibido > c.monto:
            estado = "excedente"
        elif recibido == c.monto:
            estado = "total"
        elif atraso > 0:
            estado = "vencido"
        elif recibido > 0:
            estado = "parcial"
        else:
            estado = "pendiente"
        salida[c.id] = Conciliacion(
            cobro_id=c.id, cliente=c.cliente, estado=estado, esperado=_q(c.monto),
            recibido=_q(recibido), pendiente=_q(max(c.monto - recibido, Decimal("0"))),
            excedente=_q(max(recibido - c.monto, Decimal("0"))),
            dias_atraso=atraso if estado in ("vencido",) else 0, depositos=ids,
            origen="observado" if recibido > 0 else "estimado",
        )
    return [salida[c.id] for c in cobros if c.id in salida]


def redactar_recordatorio(c: Conciliacion, activo: str = "USDC") -> Optional[str]:
    """Texto cordial para el cliente. None si no hace falta recordar (total/excedente/pendiente)."""
    if c.estado == "vencido":
        base = (f"Hola {c.cliente}, te escribo por el pago pendiente de {c.pendiente} {activo}, "
                f"que venció hace {c.dias_atraso} día(s).")
        if c.recibido > 0:
            base += f" Ya recibí {c.recibido} {activo}; faltan {c.pendiente}."
        return base + " ¿Me confirmas cuándo lo puedes enviar? ¡Gracias!"
    if c.estado == "parcial":
        return (f"Hola {c.cliente}, recibí {c.recibido} {activo} de {c.esperado}. "
                f"Quedan {c.pendiente} {activo} por pagar. ¡Gracias!")
    return None
