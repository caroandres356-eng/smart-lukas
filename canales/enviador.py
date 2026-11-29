"""Envío de mensajes de Telegram desde el servidor (avisos diarios y "cuenta conectada").

Usa la API HTTP de Telegram (``sendMessage``) con ``httpx`` síncrono, así funciona desde el hilo del
servidor sin depender del event loop del bot. Nunca lanza excepciones: si Telegram falla, registra el
error en el log y devuelve ``False`` (un aviso perdido no debe tumbar la tarea diaria).

Solo envía a chats de Telegram reales (``chat_id`` entero, positivo o negativo). Identificadores
locales como ``web-local`` (el perfil de la web) se ignoran.
"""
from __future__ import annotations

import logging
import re
from typing import Callable

import httpx

log = logging.getLogger(__name__)

URL_API = "https://api.telegram.org"
_CHAT_TELEGRAM = re.compile(r"^-?\d+$")


def es_chat_telegram(chat_id: object) -> bool:
    """True si ``chat_id`` es un id de chat de Telegram (entero), no un perfil local."""
    return bool(_CHAT_TELEGRAM.match(str(chat_id).strip()))


def crear_enviador(token: str, *, cliente: httpx.Client | None = None,
                   timeout: float = 10.0) -> Callable[[str, str], bool]:
    """Devuelve ``enviar(chat_id, texto) -> bool`` para el token dado.

    ``cliente`` es inyectable para tests (``httpx.Client(transport=httpx.MockTransport(...))``).
    """
    token = (token or "").strip()
    if not token:
        raise ValueError("Falta TELEGRAM_BOT_TOKEN para enviar mensajes.")
    http = cliente or httpx.Client(timeout=timeout)
    url = f"{URL_API}/bot{token}/sendMessage"

    def enviar(chat_id: str, texto: str) -> bool:
        if not es_chat_telegram(chat_id):
            log.info("Mensaje omitido: '%s' no es un chat de Telegram.", chat_id)
            return False
        try:
            r = http.post(url, json={"chat_id": int(str(chat_id).strip()), "text": texto})
            datos = r.json() if r.content else {}
            if r.status_code == 200 and datos.get("ok"):
                return True
            # Nunca se registra la URL (lleva el token); solo el código y la descripción de Telegram.
            log.warning("Telegram rechazó el mensaje (%s): %s", r.status_code, datos.get("description", ""))
        except (httpx.HTTPError, ValueError) as e:
            log.warning("No se pudo enviar el mensaje de Telegram: %s", type(e).__name__)
        return False

    return enviar
