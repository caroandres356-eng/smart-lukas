"""Aprobación → ejecutor: guarda las operaciones preparadas y las ejecuta solo cuando la persona aprueba.

`guardar_operacion` deja la operación (y su destino, si es un pago) en la bitácora con su `operacion_id`;
`aprobar_operacion` la recupera y llama a `Ejecutor` (preview → confirm → estado). Con
`BELO_ESCRITURA_HABILITADA=false` solo se registra y se explica. Nunca se ejecuta dos veces la misma.
"""

from __future__ import annotations

import json
from typing import Any

from core.modelos import Operacion
from servidor.ejecutor import Ejecutor

EVENTO = "operacion_preparada"


def guardar_operacion(repo: Any, usuario_id: int, op: Operacion, destino: dict | None = None) -> None:
    repo.registrar(EVENTO, {"operacion_id": op.id, "operacion": op.model_dump(mode="json"),
                            "destino": destino}, usuario_id)


def _buscar(repo: Any, usuario_id: int, ref: str) -> tuple[Operacion, dict | None] | None:
    for fila in repo.listar_bitacora(usuario_id, EVENTO):
        d = json.loads(fila.detalle_json)
        if d.get("operacion_id") == ref:
            return Operacion.model_validate(d["operacion"]), d.get("destino")
    return None


def aprobar_operacion(repo: Any, usuario_id: int, ref: str, banco: Any,
                      *, ejecutor: Ejecutor | None = None) -> str | None:
    """Ejecuta la operación `ref` si existe. Devuelve el mensaje para la persona, o None si no es una operación."""
    hallada = _buscar(repo, usuario_id, ref)
    if hallada is None:
        return None
    op, destino = hallada
    repo.registrar("aprobacion:operacion", {"operacion_id": ref}, usuario_id)
    if ejecutor is None:
        if not hasattr(banco, "preview_swap"):
            return "Aprobación registrada, pero este banco no puede ejecutar operaciones."
        ejecutor = Ejecutor(banco, repo, usuario_id=usuario_id)
    r = ejecutor.ejecutar(op, destino)
    return ("✅ " if r.ok else "ℹ️ ") + r.mensaje


def rechazar_operacion(repo: Any, usuario_id: int, ref: str) -> bool:
    if _buscar(repo, usuario_id, ref) is None:
        return False
    repo.registrar("rechazo:operacion", {"operacion_id": ref}, usuario_id)
    return True
