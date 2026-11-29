"""Webhook de Telegram: conecta la ``Application`` de python-telegram-bot (sin polling) con FastAPI.

``armar_webhook`` devuelve ``(procesar_update, al_arrancar)``: el primero atiende ``POST /telegram/webhook``;
el segundo inicializa el bot y registra (idempotente) ``PUBLIC_BASE_URL/telegram/webhook`` con el secreto.
Un fallo al registrar no tumba el servidor: queda en consola y el siguiente arranque lo reintenta.
"""
from __future__ import annotations

from typing import Any, Callable


def es_modo_webhook(env: dict) -> bool:
    return (env.get("TELEGRAM_MODO") or "polling").strip().lower() == "webhook"


def armar_webhook(aplicacion: Any, url_base: str, secreto: str,
                  crear_update: Callable[[dict, Any], Any] | None = None):
    """``aplicacion``: ``telegram.ext.Application``. ``crear_update`` es inyectable para tests."""
    if crear_update is None:
        from telegram import Update
        crear_update = Update.de_json
    listo = False

    async def _iniciar() -> None:
        nonlocal listo
        if not listo:
            await aplicacion.initialize()
            listo = True

    async def procesar_update(datos: dict) -> None:
        await _iniciar()
        await aplicacion.process_update(crear_update(datos, aplicacion.bot))

    async def al_arrancar() -> None:
        await _iniciar()
        try:
            await aplicacion.bot.set_webhook(url=f"{url_base.rstrip('/')}/telegram/webhook",
                                             secret_token=secreto)
        except Exception as exc:  # No exponer el token que va dentro de la URL de la API.
            print(f"AVISO: no se pudo registrar el webhook de Telegram ({type(exc).__name__}).")

    async def al_cerrar() -> None:
        if listo:
            await aplicacion.shutdown()

    return procesar_update, al_arrancar, al_cerrar


def cablear_desde_entorno(env: dict, repo, conexion, llm) -> dict:
    """Kwargs para ``crear_app`` cuando ``TELEGRAM_MODO=webhook`` y hay token; si no, ``{}``."""
    token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not es_modo_webhook(env) or not token:
        return {}
    if not (env.get("TELEGRAM_WEBHOOK_SECRETO") or "").strip():
        # Sin secreto cualquiera podría enviar updates falsos al webhook: no se cablea el bot.
        print("AVISO: TELEGRAM_MODO=webhook sin TELEGRAM_WEBHOOK_SECRETO; el bot no se conecta (webhook responde 503).")
        return {}
    from urllib.parse import urlencode

    from canales.telegram_bot import BotLukas, crear_aplicacion

    def url_conectar(uid: int) -> str | None:
        if not conexion.oauth_activo:
            return None
        u = next((x for x in repo.listar_usuarios() if x.id == uid), None)
        if u is None:
            return None
        return f"{conexion.public_base_url}/oauth/belo/inicio?{urlencode({'chat_id': u.chat_id})}"

    bot = BotLukas(repo, conexion.crear_herramientas, llm, url_conectar=url_conectar,
              url_web=env.get("WEB_PUBLIC_URL") or "", url_base=conexion.public_base_url,
              oauth_manual=getattr(conexion, "oauth_manual", False))
    proc, arrancar, cerrar = armar_webhook(crear_aplicacion(token, bot), conexion.public_base_url,
                                           (env.get("TELEGRAM_WEBHOOK_SECRETO") or "").strip())
    return {"procesar_update": proc, "al_arrancar": arrancar, "al_cerrar": cerrar}
