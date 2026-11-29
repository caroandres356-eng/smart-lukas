"""Redes: elige la red de envío más barata dentro de límites y calcula comisión pagada de más.

Determinista y sin red. Dinero siempre `Decimal`.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from pydantic import BaseModel, Field

from core.modelos import Activo, RedTransferencia

CENT = Decimal("0.01")


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


class EleccionRed(BaseModel):
    """Resultado de elegir red: la red, su comisión y el motivo."""

    red: Optional[RedTransferencia] = None
    motivo: str
    alternativas: list[RedTransferencia] = Field(default_factory=list)


def elegir_red(
    redes: list[RedTransferencia],
    activo: Activo,
    comision_maxima: Optional[Decimal] = None,
    permitidas: Optional[list[str]] = None,
) -> EleccionRed:
    """Red más barata para `activo`, con comisión <= `comision_maxima` y dentro de `permitidas`."""
    candidatas = [r for r in redes if r.activo == activo]
    if permitidas is not None:
        candidatas = [r for r in candidatas if r.nombre in permitidas]
    if not candidatas:
        return EleccionRed(motivo=f"No hay redes disponibles para {activo}.")
    ordenadas = sorted(candidatas, key=lambda r: (r.comision, r.nombre))
    dentro = [r for r in ordenadas if comision_maxima is None or r.comision <= comision_maxima]
    if not dentro:
        return EleccionRed(
            motivo=(f"La red más barata ({ordenadas[0].nombre}) cobra {ordenadas[0].comision} {activo}, "
                    f"más que tu límite de {comision_maxima}."),
            alternativas=ordenadas,
        )
    elegida = dentro[0]
    return EleccionRed(
        red=elegida,
        motivo=f"{elegida.nombre} es la más barata para {activo}: comisión {elegida.comision}.",
        alternativas=ordenadas,
    )


class Envio(BaseModel):
    """Envío histórico observado: red usada y comisión pagada."""

    id: str
    activo: Activo
    red: str
    comision: Decimal = Field(ge=0)


class ComisionDeMas(BaseModel):
    total: Decimal
    activo: Activo
    envios_con_exceso: int
    detalle: list[tuple[str, Decimal]] = Field(default_factory=list)


def comision_pagada_de_mas(
    historial: list[Envio], redes: list[RedTransferencia], activo: Activo
) -> ComisionDeMas:
    """Suma lo pagado por encima de la red más barata disponible hoy (estimado, por activo)."""
    baratas = [r.comision for r in redes if r.activo == activo]
    minima = min(baratas) if baratas else None
    total = Decimal("0")
    detalle: list[tuple[str, Decimal]] = []
    if minima is not None:
        for e in historial:
            if e.activo != activo:
                continue
            exceso = e.comision - minima
            if exceso > 0:
                total += exceso
                detalle.append((e.id, _q(exceso)))
    return ComisionDeMas(total=_q(total), activo=activo, envios_con_exceso=len(detalle), detalle=detalle)
