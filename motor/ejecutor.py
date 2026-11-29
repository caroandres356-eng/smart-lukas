"""Ejecutor: lleva una operación aprobada a Belo (preview → confirm → esperar → estado) con bitácora.

Reglas: respeta `BELO_ESCRITURA_HABILITADA` (banco.escritura_habilitada); nunca reintenta a ciegas
(tras un timeout consulta `belo_get_transaction`); no repite una operación ya enviada (idempotencia
por `operacion.id` en la bitácora); el dinero solo se mueve cuando la persona aprueba en Belo.
"""

from __future__ import annotations

import json
import time
from typing import Any, Callable

from core.modelos import Operacion, Resultado

_FINALES_OK = {"completed", "complete", "success", "succeeded"}
_FINALES_MAL = {"failed", "rejected", "cancelled", "canceled", "expired"}


class Ejecutor:
    """Ejecuta operaciones ya aprobadas por la persona.

    banco:   `BeloMcpBanco` (o compatible: preview_*, confirmar, transaccion, escritura_habilitada).
    repo:    repositorio con `registrar` / `listar_bitacora` (bitácora).
    intentos / espera_s: consultas de estado tras confirmar (con `dormir` inyectable en tests).
    """

    def __init__(self, banco: Any, repo: Any, *, usuario_id: int | None = None, intentos: int = 3,
                 espera_s: float = 2.0, dormir: Callable[[float], None] = time.sleep) -> None:
        self.banco, self.repo, self.usuario_id = banco, repo, usuario_id
        self.intentos, self.espera_s, self.dormir = intentos, espera_s, dormir

    def _log(self, evento: str, **detalle: Any) -> None:
        self.repo.registrar(evento, detalle, usuario_id=self.usuario_id)

    def _tx_previa(self, operacion_id: str) -> str | None:
        for fila in self.repo.listar_bitacora(self.usuario_id, "ejecucion_preview"):
            d = json.loads(fila.detalle_json)
            if d.get("operacion_id") == operacion_id:
                return d.get("transaccion_id")
        return None

    def _preview(self, op: Operacion, destino: dict | None) -> tuple[str, Any]:
        if op.tipo == "conversion":
            if not op.hacia:
                raise ValueError("La conversión necesita moneda destino")
            return "swap", self.banco.preview_swap(f"{op.desde}/{op.hacia}", op.monto, op.desde, "sell")
        if not destino:
            raise ValueError("El pago necesita un destino verificado")
        if destino.get("tipo") == "pix":
            return "pix", self.banco.preview_pix(destino["direccion"], op.monto)
        return "transfer", self.banco.preview_transfer(
            destino["direccion"], destino.get("tipo_direccion"), op.monto, op.desde)

    def _estado(self, tx_id: str) -> str:
        """Consulta el estado con reintentos; ante errores de red no asume nada."""
        estado = "desconocido"
        for i in range(self.intentos):
            try:
                estado = str(self.banco.transaccion(tx_id).get("status", "desconocido")).lower()
            except (TimeoutError, OSError):
                estado = "desconocido"
            if estado in _FINALES_OK or estado in _FINALES_MAL:
                return estado
            if i < self.intentos - 1:
                self.dormir(self.espera_s)
        return estado

    def _resultado(self, op: Operacion, tx_id: str, estado: str) -> Resultado:
        if estado in _FINALES_OK:
            self._log("ejecucion_completada", operacion_id=op.id, transaccion_id=tx_id)
            return Resultado(operacion_id=op.id, ok=True, mensaje="Listo, la operación quedó completada en Belo.")
        if estado in _FINALES_MAL:
            self._log("ejecucion_fallida", operacion_id=op.id, transaccion_id=tx_id, estado=estado)
            return Resultado(operacion_id=op.id, ok=False, mensaje=f"Belo no la completó (estado: {estado}).")
        self._log("ejecucion_pendiente", operacion_id=op.id, transaccion_id=tx_id, estado=estado)
        return Resultado(operacion_id=op.id, ok=False,
                         mensaje="Quedó esperando tu aprobación en Belo; todavía no se movió dinero.")

    def ejecutar(self, op: Operacion, destino: dict | None = None) -> Resultado:
        """`destino` solo para pagos: `{"tipo": "pix"|"transfer", "direccion": ..., "tipo_direccion": ...}`."""
        if not getattr(self.banco, "escritura_habilitada", False):
            self._log("ejecucion_bloqueada", operacion_id=op.id, motivo="escritura apagada")
            return Resultado(operacion_id=op.id, ok=False,
                             mensaje="La escritura en Belo está apagada (BELO_ESCRITURA_HABILITADA=false).")
        previa = self._tx_previa(op.id)
        if previa:  # ya se envió: solo consultar estado, nunca repetir
            return self._resultado(op, previa, self._estado(previa))
        try:
            tipo, prev = self._preview(op, destino)
            tx_id = str(prev["id"])
        except (ValueError, KeyError, TimeoutError, OSError) as e:
            self._log("ejecucion_error", operacion_id=op.id, etapa="preview", error=str(e))
            return Resultado(operacion_id=op.id, ok=False, mensaje=f"No pude preparar la operación: {e}")
        self._log("ejecucion_preview", operacion_id=op.id, transaccion_id=tx_id, tipo=tipo, monto=str(op.monto))
        try:
            self.banco.confirmar(tipo, tx_id, esperar_aprobacion=False)
        except (ValueError, KeyError) as e:
            self._log("ejecucion_error", operacion_id=op.id, transaccion_id=tx_id, etapa="confirm", error=str(e))
            return Resultado(operacion_id=op.id, ok=False, mensaje=f"Belo rechazó la confirmación: {e}")
        return self._resultado(op, tx_id, self._estado(tx_id))
