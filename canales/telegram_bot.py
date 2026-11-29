"""Bot de Telegram de Smart Lukas: comandos, texto libre → agente, botones y envío de reportes.

Los handlers son funciones async que solo usan ``update.effective_chat``, ``update.message`` y
``context.args``; así se prueban con objetos falsos. Nada aquí mueve dinero: los botones de aprobación
solo dejan registro en la bitácora (el pago real lo aprueba la persona en Belo).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from agente.agente import Agente
from agente.herramientas import Herramientas

AYUDA = ("Soy Smart Lukas, tu copiloto de caja. Comandos: /saldo, /libre, /cobros, /metas, /reglas, "
         "/reporte <mes> excel|word, /avisos on|off, /conectar. También puedes escribirme en texto libre.")
COMANDOS_LECTURA = {"saldo": "ver_panorama", "libre": "ver_saldo_seguro", "cobros": "ver_cobros",
                    "metas": "ver_metas", "reglas": "ver_reglas"}


def formatear(datos: Any, nivel: int = 0) -> str:
    """Convierte el JSON de una herramienta en texto simple (los montos ya vienen como texto)."""
    pad = "  " * nivel
    if isinstance(datos, dict):
        lineas = []
        for k, v in datos.items():
            if k == "ok":
                continue
            nombre = k.replace("_", " ")
            if isinstance(v, (dict, list)):
                lineas.append(f"{pad}{nombre}:\n{formatear(v, nivel + 1)}")
            else:
                lineas.append(f"{pad}{nombre}: {v}")
        return "\n".join(lineas)
    if isinstance(datos, list):
        return "\n".join(f"{pad}- " + formatear(x, nivel + 1).lstrip() for x in datos) or f"{pad}(vacío)"
    return f"{pad}{datos}"


def teclado_aprobacion(ref: str):
    """Registra una decisión local; no aprueba pagos en Belo ni ejecuta operaciones."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton("Registrar decisión ✅", callback_data=f"aprobar:{ref}"),
                                  InlineKeyboardButton("Rechazar ❌", callback_data=f"rechazar:{ref}")]])


class BotLukas:
    """Handlers del bot. ``crear_herramientas(usuario_id)`` e ``llm`` se inyectan (sin adaptadores concretos)."""

    def __init__(self, repo, crear_herramientas: Callable[[int], Herramientas], llm,
                 url_conectar: Callable[[int], str | None] | None = None) -> None:
        self.repo, self.crear_herramientas, self.llm = repo, crear_herramientas, llm
        self.url_conectar = url_conectar

    def _usuario(self, update) -> int:
        chat = update.effective_chat
        return self.repo.obtener_o_crear_usuario(str(chat.id), getattr(chat, "first_name", "") or "").id

    # ---- comandos
    async def start(self, update, context) -> None:
        self._usuario(update)
        await update.message.reply_text(AYUDA)

    async def conectar(self, update, context) -> None:
        uid = self._usuario(update)
        url = self.url_conectar(uid) if self.url_conectar else None
        await update.message.reply_text(
            f"Abre este enlace para conectar tu cuenta de Belo: {url}" if url else
            "Aún no está configurada la conexión con Belo. Cuando se configure, aquí te llegará el enlace.")

    async def lectura(self, update, context, comando: str) -> None:
        uid = self._usuario(update)
        herramientas = self.crear_herramientas(uid)
        res = herramientas.ejecutar(COMANDOS_LECTURA[comando], {})
        texto = Agente._resumir_resultado(res) if res.get("ok") else res["error"]
        await update.message.reply_text(self._etiquetar_fuente(texto, herramientas))

    async def reporte(self, update, context) -> None:
        uid = self._usuario(update)
        args = [a.lower() for a in (context.args or [])]
        formato = next((a for a in args if a in ("excel", "word")), None)
        if not formato:
            await update.message.reply_text("Uso: /reporte <mes> excel|word (ej. /reporte 2026-11 excel).")
            return
        periodo = next((a for a in args if a != formato), "")
        herramientas = self.crear_herramientas(uid)
        res = herramientas.ejecutar("generar_reporte", {"formato": formato, "periodo": periodo})
        if not res.get("ok"):
            await update.message.reply_text(res["error"])
            return
        ruta = Path(res["ruta"])
        if self._es_simulado(herramientas):
            await update.message.reply_text("🧪 Datos simulados.")
        with ruta.open("rb") as f:
            await update.message.reply_document(document=f, filename=ruta.name)

    async def avisos(self, update, context) -> None:
        uid = self._usuario(update)
        arg = ((context.args or [""])[0]).lower()
        if arg not in ("on", "off"):
            estado = "activados." if self.avisos_activos(uid) else "desactivados."
            await update.message.reply_text("Uso: /avisos on|off. Ahora están " + estado)
            return
        self.repo.registrar(f"avisos:{arg}", {}, uid)
        await update.message.reply_text("Avisos activados." if arg == "on" else "Avisos desactivados.")

    def avisos_activos(self, usuario_id: int) -> bool:
        """Activos por defecto; manda el último /avisos de la persona."""
        eventos = [b.evento for b in self.repo.listar_bitacora(usuario_id) if b.evento.startswith("avisos:")]
        return not eventos or eventos[-1] == "avisos:on"

    # ---- texto, voz y botones
    async def texto(self, update, context) -> None:
        uid = self._usuario(update)
        herramientas = self.crear_herramientas(uid)
        agente = Agente(self.llm, herramientas)
        respuesta = agente.responder(update.message.text)
        await update.message.reply_text(self._etiquetar_fuente(respuesta, herramientas))

    @staticmethod
    def _es_simulado(herramientas: Herramientas) -> bool:
        return getattr(herramientas.ctx, "fuente_datos", "simulado") == "simulado"

    @classmethod
    def _etiquetar_fuente(cls, texto: str, herramientas: Herramientas) -> str:
        return f"🧪 Datos simulados.\n{texto}" if cls._es_simulado(herramientas) else texto

    async def voz(self, update, context) -> None:
        await update.message.reply_text("Todavía no entiendo notas de voz; escríbeme el mensaje, por favor.")

    async def boton(self, update, context) -> None:
        q = update.callback_query
        accion, _, ref = (q.data or "").partition(":")
        if accion not in ("aprobar", "rechazar") or not ref:
            await q.answer("Acción no válida.")
            return
        uid = self._usuario(update)
        self.repo.registrar(f"aprobacion:{accion}", {"ref": ref}, uid)
        await q.answer("Listo")
        await q.edit_message_text(
            "Decisión registrada localmente. Esto no aprueba pagos en Belo ni ejecuta operaciones."
            if accion == "aprobar" else "Rechazado localmente. No se hizo nada."
        )


def crear_aplicacion(token: str, bot: BotLukas):
    """Arma la ``Application`` de python-telegram-bot con todos los handlers."""
    from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", bot.start))
    app.add_handler(CommandHandler("conectar", bot.conectar))
    for cmd in COMANDOS_LECTURA:
        app.add_handler(CommandHandler(cmd, lambda u, c, _c=cmd: bot.lectura(u, c, _c)))
    app.add_handler(CommandHandler("reporte", bot.reporte))
    app.add_handler(CommandHandler("avisos", bot.avisos))
    app.add_handler(CallbackQueryHandler(bot.boton))
    app.add_handler(MessageHandler(filters.VOICE, bot.voz))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.texto))
    return app


def ejecutar(app, env: dict | None = None) -> None:
    """Arranca en polling (local) o webhook (``TELEGRAM_MODO=webhook`` + ``PUBLIC_BASE_URL``)."""
    e = os.environ if env is None else env
    if (e.get("TELEGRAM_MODO") or "polling").lower() == "webhook":
        base = (e.get("PUBLIC_BASE_URL") or "").rstrip("/")
        if not base:
            raise ValueError("Para el modo webhook falta PUBLIC_BASE_URL.")
        app.run_webhook(listen="0.0.0.0", port=int(e.get("PORT") or 8080), url_path="telegram",
                        webhook_url=f"{base}/telegram")
    else:
        app.run_polling()
