"""Bandeja de aprobaciones (Persona 3): control humano antes de operaciones importantes.

REGLAS DE LA BANDEJA:

| Situación                                         | Resultado                                                    |
|---------------------------------------------------|--------------------------------------------------------------|
| crear_solicitud y quedan interrupciones hoy       | "pendiente", vence = ahora + vence_en_segundos               |
| crear_solicitud y ya hubo max_interrupciones_dia  | "en_cola" (no interrumpe al usuario)                         |
| Nadie responde antes de `vence`                   | "vencida" y NO se ejecuta nada                               |
| Respuesta "solo_esta_vez"                         | "aprobada", devuelve None (la política no cambia)            |
| Respuesta "siempre"                               | "aprobada" + CambioPolitica("permitir_hasta", tipo, categoria,|
|                                                   |   monto redondeado a la siguiente centena: 450 -> 500)       |
| Respuesta "nunca"                                 | "rechazada" + CambioPolitica("bloquear", tipo, categoria)    |
| Responder una solicitud vencida o ya resuelta     | ValueError                                                   |

Notas:
- Las interrupciones se cuentan por día (reloj.hoy()); al cambiar de día el contador vuelve a 0
  y las "en_cola" pueden promoverse a "pendiente" (con un nuevo `vence`).
- La bandeja NO ejecuta operaciones ni modifica la política: devuelve el CambioPolitica
  y quien la usa llama a motor.politica.aplicar_cambio y a banco.ejecutar.
- Nota (Idea 3 · AP2): al aprobar una solicitud, puede asociarse un mandato firmado
  mediante `banco.mandatos` (llenando `Solicitud.mandato_id` / `Operacion.mandato_firma`).
- Todo con el Reloj inyectado (nunca datetime.now()), para poder probar el vencimiento.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal
from typing import Literal

from core.modelos import CambioPolitica, Operacion, Solicitud
from core.puertos import Reloj

Respuesta = Literal["solo_esta_vez", "siempre", "nunca"]
RESPUESTAS: tuple[str, ...] = ("solo_esta_vez", "siempre", "nunca")
CENTENA = Decimal(100)


def clave_operacion(op: Operacion) -> tuple[str, str, str, date]:
    """Identifica "la misma operación" del plan aunque el motor le dé otro id o recalcule el monto.

    `proponer()` genera ids nuevos en cada recarga y el monto puede moverse unos centavos con la TRM;
    tipo + categoría + moneda + fecha programada no cambian. Sirve para no pedir permiso dos veces.
    """
    return (op.tipo, op.categoria, op.desde, op.fecha_programada)


def cambio_para(op: Operacion, respuesta: Respuesta) -> CambioPolitica | None:
    """Lo que aprendería el agente con esta respuesta (sin responder nada).

    Lo usa `Bandeja.responder` y también la UI, para mostrar la consecuencia de cada botón antes de pulsarlo.
    """
    if respuesta not in RESPUESTAS:
        raise ValueError(f"Respuesta desconocida: {respuesta!r}")
    if respuesta == "solo_esta_vez":
        return None
    if respuesta == "nunca":
        return CambioPolitica(accion="bloquear", tipo=op.tipo, categoria=op.categoria)
    tope = (op.monto / CENTENA).to_integral_value(rounding=ROUND_CEILING) * CENTENA
    return CambioPolitica(accion="permitir_hasta", tipo=op.tipo, categoria=op.categoria, monto_max_usd=tope)


class Bandeja:
    def __init__(self, reloj: Reloj, vence_en_segundos: int, max_interrupciones_dia: int) -> None:
        self.reloj = reloj
        self.vence_en_segundos = vence_en_segundos
        self.max_interrupciones_dia = max_interrupciones_dia
        self._solicitudes: dict[str, Solicitud] = {}  # en orden de creación
        self._interrupciones: dict[date, int] = {}  # cuántas pasaron a "pendiente" cada día

    # ------------------------------------------------------------------ internos

    def _hay_cupo(self) -> bool:
        return self._interrupciones.get(self.reloj.hoy(), 0) < self.max_interrupciones_dia

    def _interrumpir(self, sol: Solicitud) -> Solicitud:
        """Pasa una solicitud a "pendiente" con un plazo nuevo y gasta una interrupción del día."""
        ahora = self.reloj.ahora()
        hoy = self.reloj.hoy()
        self._interrupciones[hoy] = self._interrupciones.get(hoy, 0) + 1
        return sol.model_copy(update={
            "estado": "pendiente", "vence": ahora + timedelta(seconds=self.vence_en_segundos),
        })

    def _promover_cola(self) -> None:
        """Si hay cupo hoy (p. ej. cambió el día), las "en_cola" pasan a "pendiente" en orden de llegada."""
        for sid, sol in list(self._solicitudes.items()):
            if sol.estado != "en_cola" or not self._hay_cupo():
                continue
            self._solicitudes[sid] = self._interrumpir(sol)

    def _por_estado(self, estado: str) -> list[Solicitud]:
        return [s for s in self._solicitudes.values() if s.estado == estado]

    # ------------------------------------------------------------------ API

    def interrupciones_hoy(self) -> int:
        """Cuántas interrupciones se usaron hoy (para mostrar el cupo en la UI)."""
        return self._interrupciones.get(self.reloj.hoy(), 0)

    def crear_solicitud(self, op: Operacion, motivo: str) -> Solicitud:
        self.actualizar_vencidas()
        ahora = self.reloj.ahora()
        sol = Solicitud(operacion=op, motivo=motivo, creada=ahora, vence=ahora, estado="en_cola")
        if self._hay_cupo():
            sol = self._interrumpir(sol)
        self._solicitudes[sol.id] = sol
        return sol

    def responder(self, solicitud_id: str, respuesta: Respuesta) -> CambioPolitica | None:
        self.actualizar_vencidas()
        sol = self._solicitudes.get(solicitud_id)
        if sol is None:
            raise ValueError(f"No existe la solicitud {solicitud_id!r}")
        if sol.estado != "pendiente":
            raise ValueError(f"La solicitud {solicitud_id!r} está {sol.estado!r}: ya no se puede responder")
        cambio = cambio_para(sol.operacion, respuesta)  # valida la respuesta antes de cambiar nada
        estado = "rechazada" if respuesta == "nunca" else "aprobada"
        self._solicitudes[solicitud_id] = sol.model_copy(update={"estado": estado})
        return cambio

    def actualizar_vencidas(self) -> list[Solicitud]:
        """Marca como "vencida" toda pendiente con vence <= reloj.ahora(). Devuelve las que vencieron."""
        ahora = self.reloj.ahora()
        vencidas = []
        for sid, sol in list(self._solicitudes.items()):
            if sol.estado == "pendiente" and sol.vence <= ahora:
                self._solicitudes[sid] = sol.model_copy(update={"estado": "vencida"})
                vencidas.append(self._solicitudes[sid])
        self._promover_cola()
        return vencidas

    def pendientes(self) -> list[Solicitud]:
        return self._por_estado("pendiente")

    def en_cola(self) -> list[Solicitud]:
        return self._por_estado("en_cola")

    def historial(self) -> list[Solicitud]:
        """Todas las solicitudes (cualquier estado), en orden de creación."""
        return list(self._solicitudes.values())
