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
  y las "en_cola" pueden promoverse a "pendiente" (con un nuevo `vence`) en `actualizar_vencidas`.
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


class Bandeja:
    def __init__(self, reloj: Reloj, vence_en_segundos: int, max_interrupciones_dia: int) -> None:
        self.reloj = reloj
        self.vence_en_segundos = vence_en_segundos
        self.max_interrupciones_dia = max_interrupciones_dia
        self._solicitudes: list[Solicitud] = []
        self._interrupciones: dict[date, int] = {}

    def crear_solicitud(self, op: Operacion, motivo: str) -> Solicitud:
        ahora = self.reloj.ahora()
        hoy = self.reloj.hoy()
        usadas = self._interrupciones.get(hoy, 0)
        if usadas < self.max_interrupciones_dia:
            self._interrupciones[hoy] = usadas + 1
            estado = "pendiente"
        else:
            estado = "en_cola"
        s = Solicitud(
            operacion=op, motivo=motivo, creada=ahora,
            vence=ahora + timedelta(seconds=self.vence_en_segundos), estado=estado,
        )
        self._solicitudes.append(s)
        return s

    def _buscar(self, solicitud_id: str) -> int:
        for i, s in enumerate(self._solicitudes):
            if s.id == solicitud_id:
                return i
        raise ValueError(f"No existe la solicitud {solicitud_id}")

    def responder(self, solicitud_id: str, respuesta: Respuesta) -> CambioPolitica | None:
        i = self._buscar(solicitud_id)
        s = self._solicitudes[i]
        if s.estado != "pendiente":
            raise ValueError(f"La solicitud está {s.estado}: ya no se puede responder")
        if s.vence <= self.reloj.ahora():
            self._solicitudes[i] = s.model_copy(update={"estado": "vencida"})
            raise ValueError("La solicitud ya venció")
        op = s.operacion
        if respuesta == "solo_esta_vez":
            self._solicitudes[i] = s.model_copy(update={"estado": "aprobada"})
            return None
        if respuesta == "siempre":
            self._solicitudes[i] = s.model_copy(update={"estado": "aprobada"})
            tope = (op.monto / Decimal(100)).to_integral_value(rounding=ROUND_CEILING) * 100
            return CambioPolitica(accion="permitir_hasta", tipo=op.tipo, categoria=op.categoria, monto_max_usd=tope)
        if respuesta == "nunca":
            self._solicitudes[i] = s.model_copy(update={"estado": "rechazada"})
            return CambioPolitica(accion="bloquear", tipo=op.tipo, categoria=op.categoria)
        raise ValueError(f"Respuesta desconocida: {respuesta}")

    def actualizar_vencidas(self) -> list[Solicitud]:
        """Marca como "vencida" toda pendiente con vence <= reloj.ahora(). Devuelve las que vencieron.

        Además promueve las "en_cola" a "pendiente" si ya hay cupo de interrupciones hoy.
        """
        ahora = self.reloj.ahora()
        vencidas: list[Solicitud] = []
        for i, s in enumerate(self._solicitudes):
            if s.estado == "pendiente" and s.vence <= ahora:
                nueva = s.model_copy(update={"estado": "vencida"})
                self._solicitudes[i] = nueva
                vencidas.append(nueva)
        hoy = self.reloj.hoy()
        for i, s in enumerate(self._solicitudes):
            usadas = self._interrupciones.get(hoy, 0)
            if s.estado == "en_cola" and usadas < self.max_interrupciones_dia:
                self._interrupciones[hoy] = usadas + 1
                self._solicitudes[i] = s.model_copy(update={
                    "estado": "pendiente", "vence": ahora + timedelta(seconds=self.vence_en_segundos)})
        return vencidas

    def pendientes(self) -> list[Solicitud]:
        return [s for s in self._solicitudes if s.estado == "pendiente"]

    def en_cola(self) -> list[Solicitud]:
        return [s for s in self._solicitudes if s.estado == "en_cola"]

    def historial(self) -> list[Solicitud]:
        """Todas las solicitudes (cualquier estado), en orden de creación."""
        return list(self._solicitudes)
