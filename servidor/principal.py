"""Fábrica de la app FastAPI; producción integrada arranca desde ``scripts/arrancar.py``.

Arma el repositorio desde el entorno (``DATABASE_URL``, ``CIFRADO_LLAVE``) y activa las tareas diarias.
Carga el ``.env`` local si existe (sin sobrescribir variables ya definidas). Sin credenciales arranca
igual (``/salud`` responde); con ``BANCO_MODO=mcp`` cablea el OAuth real de solo lectura: el cliente
OAuth se registra solo por DCR en el primer ``/conectar`` (``BELO_OAUTH_CLIENT_ID`` opcional).
"""
from __future__ import annotations

import os
from pathlib import Path

from almacen.repositorio import Repositorio
from servidor.app import crear_app


def crear_desde_entorno(env: dict | None = None):
    """Crea la app FastAPI leyendo variables de entorno (inyectable para tests)."""
    if env is None:
        from dotenv import load_dotenv

        # Solo el .env del repo (nunca uno de un directorio padre) y sin sobrescribir
        # variables ya definidas en el proceso.
        load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
    e = os.environ if env is None else env
    repo = Repositorio(e.get("DATABASE_URL") or None, e.get("CIFRADO_LLAVE") or None)
    iniciar_oauth = completar_oauth = crear_herramientas = None
    if (e.get("BANCO_MODO") or "").strip().lower() == "mcp":
        try:
            from servidor.conectar import armar_conexion_belo

            conexion = armar_conexion_belo(e, repo)
            iniciar_oauth, completar_oauth = conexion.iniciar_oauth, conexion.completar_oauth
            crear_herramientas = conexion.crear_herramientas
        except ValueError as exc:  # /salud debe arrancar aunque falte config opcional de Belo.
            print(f"AVISO: OAuth de Belo quedó sin cablear: {exc}")
    from canales.enviador import crear_enviador
    from servidor.tareas import avisos_activos
    from servidor.webhook import cablear_desde_entorno, es_modo_webhook

    extra: dict = {}
    if es_modo_webhook(e) and (e.get("TELEGRAM_BOT_TOKEN") or "").strip():
        from agente.llm import crear_cliente_seguro as crear_cliente
        from servidor.conectar import armar_conexion_belo

        conexion_bot = armar_conexion_belo(e, repo)
        crear_herramientas = crear_herramientas or conexion_bot.crear_herramientas
        extra = cablear_desde_entorno(e, repo, conexion_bot, crear_cliente(e))

    token = (e.get("TELEGRAM_BOT_TOKEN") or "").strip()
    return crear_app(repo, crear_herramientas=crear_herramientas,
                     secreto_webhook=e.get("TELEGRAM_WEBHOOK_SECRETO") or None,
                     tareas_secreto=e.get("TAREAS_SECRETO") or None,
                     iniciar_oauth=iniciar_oauth, completar_oauth=completar_oauth,
                     enviar=crear_enviador(token) if token else None,
                     avisos_activos=lambda uid: avisos_activos(repo, uid),
                     programar=(e.get("PROGRAMAR_TAREAS", "true").lower() == "true"),
                     hora_avisos=int(e.get("HORA_AVISOS") or 9), **extra)


app = crear_desde_entorno()
