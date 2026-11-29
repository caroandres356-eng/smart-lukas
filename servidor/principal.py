"""Punto de entrada para producción: ``uvicorn servidor.principal:app``.

Arma el repositorio desde el entorno (``DATABASE_URL``, ``CIFRADO_LLAVE``) y activa las tareas diarias.
Sin credenciales arranca igual (``/salud`` responde); el webhook y OAuth se conectan al llenar el ``.env``.
"""
from __future__ import annotations

import os

from almacen.repositorio import Repositorio
from servidor.app import crear_app


def crear_desde_entorno(env: dict | None = None):
    """Crea la app FastAPI leyendo variables de entorno (inyectable para tests)."""
    e = os.environ if env is None else env
    repo = Repositorio(e.get("DATABASE_URL") or None, e.get("CIFRADO_LLAVE") or None)
    return crear_app(repo, secreto_webhook=e.get("TELEGRAM_WEBHOOK_SECRETO") or None,
                     programar=(e.get("PROGRAMAR_TAREAS", "true").lower() == "true"),
                     hora_avisos=int(e.get("HORA_AVISOS") or 9))


app = crear_desde_entorno()
