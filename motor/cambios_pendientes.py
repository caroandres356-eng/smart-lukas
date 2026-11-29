"""Cambios de reglas propuestos por el agente: quedan pendientes hasta que la persona los confirme.

La IA solo PROPONE (`proponer`); únicamente `resolver(..., "confirmar")`, llamado desde el botón
(código, no el LLM), aplica el cambio. Una propuesta vence a los 10 minutos y se usa una sola vez.
Se guarda en la bitácora (`regla_propuesta` / `regla_resuelta`).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from core.modelos import GastoFijo
from motor import metas as motor_metas
from motor.metas import ReglaInvalida
from motor.politica import cargar_politica
from core.modelos import Politica

VIGENCIA = timedelta(minutes=10)


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _politica(repo, usuario_id: int) -> Politica:
    vig = repo.politica_vigente(usuario_id)
    return Politica.model_validate(vig[1]) if vig else cargar_politica()


def _aplicar(repo, usuario_id: int, tipo: str, datos: dict, *, guardar: bool):
    pol = _politica(repo, usuario_id)
    kw = {"almacen": repo, "usuario_id": usuario_id} if guardar else {}
    if tipo == "regla":
        return motor_metas.cambiar_regla(pol, datos["campo"], datos["valor"], **kw)
    if tipo == "gasto_fijo":
        nuevo = GastoFijo(nombre=datos["nombre"], monto_cop=Decimal(datos["monto_cop"]), dia=int(datos["dia"]))
        otros = [g for g in pol.gastos_fijos if g.nombre.lower() != nuevo.nombre.lower()]
        return motor_metas.cambiar_gastos_fijos(pol, [*otros, nuevo], **kw)
    raise ReglaInvalida("Tipo de cambio desconocido.")


def _resumen(tipo: str, datos: dict) -> str:
    if tipo == "regla":
        return f"Cambiar «{datos['campo']}» a {datos['valor']}"
    return f"Gasto fijo «{datos['nombre']}»: {datos['monto_cop']} COP el día {datos['dia']} de cada mes"


def proponer(repo, usuario_id: int, tipo: str, datos: dict, ahora: datetime | None = None) -> dict:
    """Valida el cambio SIN aplicarlo y lo deja pendiente. Lanza `ReglaInvalida` si no es válido."""
    _aplicar(repo, usuario_id, tipo, datos, guardar=False)
    id_ = uuid.uuid4().hex[:10]
    ahora = ahora or _ahora()
    repo.registrar("regla_propuesta", {"id": id_, "tipo": tipo, "datos": datos, "creada": ahora.isoformat()},
                   usuario_id)
    return {"id": id_, "resumen": _resumen(tipo, datos), "vence_en_min": int(VIGENCIA.total_seconds() // 60)}


def resolver(repo, usuario_id: int, id_: str, accion: str, ahora: datetime | None = None) -> tuple[bool, str]:
    """`accion` = 'confirmar' | 'cancelar'. Devuelve (ok, mensaje para la persona)."""
    import json
    ahora = ahora or _ahora()
    propuesta = None
    for f in repo.listar_bitacora(usuario_id, "regla_propuesta"):
        d = json.loads(f.detalle_json)
        if d.get("id") == id_:
            propuesta = d
    if propuesta is None:
        return False, "No encontré ese cambio."
    if any(json.loads(f.detalle_json).get("id") == id_ for f in repo.listar_bitacora(usuario_id, "regla_resuelta")):
        return False, "Ese cambio ya se resolvió."
    resumen = _resumen(propuesta["tipo"], propuesta["datos"])
    if accion == "cancelar":
        repo.registrar("regla_resuelta", {"id": id_, "resultado": "cancelada"}, usuario_id)
        return True, f"❌ Cancelado: {resumen}. No cambió nada."
    if accion != "confirmar":
        return False, "Acción no válida."
    if ahora - datetime.fromisoformat(propuesta["creada"]) > VIGENCIA:
        repo.registrar("regla_resuelta", {"id": id_, "resultado": "vencida"}, usuario_id)
        return False, "⌛ Ese cambio venció (pasaron más de 10 minutos). Pídemelo de nuevo."
    try:
        _, version = _aplicar(repo, usuario_id, propuesta["tipo"], propuesta["datos"], guardar=True)
    except ReglaInvalida as e:
        repo.registrar("regla_resuelta", {"id": id_, "resultado": "invalida"}, usuario_id)
        return False, f"No se pudo aplicar: {e}"
    repo.registrar("regla_resuelta", {"id": id_, "resultado": "aplicada", "version": version}, usuario_id)
    return True, f"✅ Listo: {resumen}. (versión {version})"
