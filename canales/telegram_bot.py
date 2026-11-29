"""Bot de Telegram de Smart Lukas: comandos, texto libre → agente, botones y envío de reportes.

Los handlers son funciones async que solo usan ``update.effective_chat``, ``update.message`` y
``context.args``; así se prueban con objetos falsos. Nada aquí mueve dinero: los botones de aprobación
solo dejan registro en la bitácora (el pago real lo aprueba la persona en Belo).
"""
from __future__ import annotations

import logging
import os
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from agente.agente import Agente
from agente.herramientas import Herramientas

_LOG = logging.getLogger(__name__)

COMANDOS_LECTURA = {"saldo": "ver_panorama", "libre": "ver_saldo_seguro", "cobros": "ver_cobros",
                    "metas": "ver_metas", "reglas": "ver_reglas"}

AYUDA = (
    "👋 *Hola, soy Smart Lukas*, tu copiloto de caja.\n\n"
    "📌 *Comandos disponibles:*\n"
    "• /saldo — Panorama completo de tus finanzas\n"
    "• /libre — Cuánto puedes usar sin riesgo\n"
    "• /cobros — Cobros esperados y estado\n"
    "• /metas — Metas de ahorro\n"
    "• /reglas — Reglas y límites activos\n"
    "• /cobrar <activo> — Dirección para recibir un pago\n"
    "• /reporte <mes> excel|word — Genera un reporte\n"
    "• /avisos on|off — Activa o desactiva avisos diarios\n"
    "• /conectar — Vincula tu cuenta de Belo\n\n"
    "💬 También puedes escribirme en texto libre y te respondo."
)

AYUDA_BELO_NO_CONECTADO = (
    "🔗 *Tu cuenta de Belo no está conectada todavía.*\n\n"
    "Usa /conectar para vincularla. Solo se requiere lectura; nunca se moverá dinero desde aquí."
)


def _fmt_monto(valor: Any, moneda: str = "") -> str:
    """Formatea un monto decimal con separadores de miles y símbolo."""
    try:
        d = Decimal(str(valor))
        # Choose format based on magnitude
        if d == 0:
            return f"0 {moneda}".strip()
        abs_d = abs(d)
        if abs_d >= 1:
            formatted = f"{d:,.2f}"
        else:
            formatted = f"{d:.6f}".rstrip("0").rstrip(".")
        return f"{formatted} {moneda}".strip() if moneda else formatted
    except Exception:
        return f"{valor} {moneda}".strip()


def formatear(datos: Any, nivel: int = 0) -> str:
    """Convierte el JSON de una herramienta en texto simple (los montos ya vienen como texto)."""
    pad = "  " * nivel
    if isinstance(datos, dict):
        lineas = []
        for k, v in datos.items():
            if k == "ok":
                continue
            nombre = k.replace("_", " ").capitalize()
            if isinstance(v, (dict, list)):
                lineas.append(f"{pad}*{nombre}:*\n{formatear(v, nivel + 1)}")
            else:
                lineas.append(f"{pad}• {nombre}: {v}")
        return "\n".join(lineas)
    if isinstance(datos, list):
        return "\n".join(f"{pad}▪ " + formatear(x, nivel + 1).lstrip() for x in datos) or f"{pad}_(vacío)_"
    return f"{pad}{datos}"


def _resumir_saldo(saldo: dict) -> str:
    """Formatea un saldo_seguro con emojis y estructura clara."""
    if not saldo.get("determinable"):
        msg = saldo.get("mensaje", "No se pudo determinar el saldo seguro.")
        return f"⚠️ {msg}"

    obs = saldo.get("saldo_observado_usd", "0")
    libre = saldo.get("libre_usd", "0")
    colchon = saldo.get("colchon_usd", "0")
    comprometido = saldo.get("comprometido_usd", "0")
    cobros_est = Decimal(str(saldo.get("cobros_estimados_usd", "0")))

    texto = (
        f"💰 *Saldo en Belo:* {_fmt_monto(obs, 'USD')}\n"
        f"🔒 Compromisos: {_fmt_monto(comprometido, 'USD')}\n"
        f"🛡️ Colchón: {_fmt_monto(colchon, 'USD')}\n"
        f"✅ *Libre y seguro: {_fmt_monto(libre, 'USD')}*"
    )
    if cobros_est > 0:
        texto += f"\n📬 Cobros estimados: {_fmt_monto(cobros_est, 'USD')} _(aún no disponibles)_"
    if saldo.get("cobertura_ok") is False:
        texto += "\n⚠️ _Los compromisos podrían dejar el saldo bajo el colchón._"
    return texto


def _resumir_cobros(cobros: list) -> str:
    """Formatea la lista de cobros esperados."""
    if not cobros:
        return "📭 No hay cobros esperados registrados."
    iconos = {"recibido": "✅", "parcial": "🟡", "vencido": "🔴", "esperado": "🕐"}
    lineas = []
    for c in cobros:
        icono = iconos.get(c.get("estado", ""), "•")
        cliente = c.get("cliente", "?")
        estado = c.get("estado", "?")
        pendiente = c.get("pendiente", "")
        lineas.append(f"{icono} *{cliente}* — {estado}" + (f" | Pendiente: {pendiente}" if pendiente else ""))
    return "📋 *Cobros esperados:*\n" + "\n".join(lineas) + "\n\n_Estos son estimados, no dinero disponible._"


def extraer_retorno_oauth(texto: str) -> dict | None:
    """Parámetros de la dirección de retorno de Belo pegada en el chat, o None si no lo es.

    Acepta la dirección de loopback (``127.0.0.1``/``localhost``) con o sin ``http://`` (en el celular a
    veces se copia sin el esquema) o solo la parte ``code=…&state=…``. Siempre exige ``state`` y
    ``code``/``error``; el servidor además valida que el ``state`` sea un /conectar vigente de esa persona.
    """
    import re
    from urllib.parse import parse_qs

    t = (texto or "").strip()
    m = re.search(r"(?:https?://)?(?:127\.0\.0\.1|localhost)(?::\d+)?/\S*", t)
    if m:
        consulta = m.group(0).partition("?")[2]
    elif re.search(r"https?://", t):
        return None  # una dirección de otro sitio no es el retorno de Belo
    else:
        # Solo la parte de la consulta, p. ej. "code=…&state=…" (o "callback?code=…&state=…").
        trozo = next((p for p in t.split() if "state=" in p), "")
        if not trozo:
            return None
        consulta = trozo.split("?", 1)[-1]
    q = {k: v[0] for k, v in parse_qs(consulta).items() if v}
    if "state" not in q or not ({"code", "error"} & q.keys()):
        return None
    return q


def _formato_invalido(e: Exception) -> bool:
    """True si Telegram rechazó el texto por Markdown mal formado (p. ej. un ``_`` suelto en un link o nombre)."""
    return "can't parse entities" in str(e).lower()


async def responder(mensaje, texto: str, **kw):
    """``reply_text`` tolerante: si el Markdown no es válido, reenvía el mismo texto sin formato.

    Evita que el bot se quede callado cuando un dato (link, nombre de cliente) trae ``_`` o ``*``.
    """
    try:
        return await mensaje.reply_text(texto, **kw)
    except Exception as e:  # noqa: BLE001 - telegram.error.BadRequest
        if kw.get("parse_mode") and _formato_invalido(e):
            kw.pop("parse_mode")
            return await mensaje.reply_text(texto, **kw)
        raise


async def editar(consulta, texto: str, **kw):
    """``edit_message_text`` con la misma tolerancia a Markdown inválido que ``responder``."""
    try:
        return await consulta.edit_message_text(texto, **kw)
    except Exception as e:  # noqa: BLE001
        if kw.get("parse_mode") and _formato_invalido(e):
            kw.pop("parse_mode")
            return await consulta.edit_message_text(texto, **kw)
        raise


def teclado_enlace(texto: str, url: str):
    """Botón que abre un link (evita poner URLs con ``_`` dentro de texto Markdown)."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton(texto, url=url)]])


def teclado_aprobacion(ref: str):
    """Registra una decisión local; no aprueba pagos en Belo ni ejecuta operaciones."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton("Registrar ✅", callback_data=f"aprobar:{ref}"),
                                  InlineKeyboardButton("Rechazar ❌", callback_data=f"rechazar:{ref}")]])


def teclado_cambio(id_: str):
    """Confirmar/Cancelar un cambio de reglas propuesto; solo el botón (código) lo aplica."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton("Confirmar ✅", callback_data=f"confirmar:{id_}"),
                                  InlineKeyboardButton("Cancelar ❌", callback_data=f"cancelar:{id_}")]])


def teclado_menu():
    """Atajos visibles a los comandos disponibles; no incluye acciones de escritura en Belo."""
    from telegram import KeyboardButton, ReplyKeyboardMarkup
    filas = [["/saldo", "/libre"], ["/cobros", "/metas"], ["/reglas", "/conectar"],
             ["/reporte", "/avisos"]]
    return ReplyKeyboardMarkup(
        [[KeyboardButton(texto) for texto in fila] for fila in filas],
        resize_keyboard=True,
        input_field_placeholder="Escribe o elige un comando",
    )


class BotLukas:
    """Handlers del bot. ``crear_herramientas(usuario_id)`` e ``llm`` se inyectan (sin adaptadores concretos)."""

    def __init__(self, repo, crear_herramientas: Callable[[int], Herramientas], llm,
                 url_conectar: Callable[[int], str | None] | None = None, url_web: str = "",
                 url_base: str = "", oauth_manual: bool = False) -> None:
        self.repo, self.crear_herramientas, self.llm = repo, crear_herramientas, llm
        self.url_conectar = url_conectar
        self.url_web = (url_web or "").rstrip("/")
        self.url_base = (url_base or "").rstrip("/")  # URL pública del servidor (callback OAuth)
        self.oauth_manual = oauth_manual  # Belo devuelve a 127.0.0.1: la persona pega esa dirección aquí

    def _usuario(self, update) -> int:
        chat = update.effective_chat
        return self.repo.obtener_o_crear_usuario(str(chat.id), getattr(chat, "first_name", "") or "").id

    # ---- comandos
    async def start(self, update, context) -> None:
        self._usuario(update)
        await responder(update.message, 
            AYUDA,
            reply_markup=teclado_menu(),
            parse_mode="Markdown",
        )

    async def conectar(self, update, context) -> None:
        uid = self._usuario(update)
        url = self.url_conectar(uid) if self.url_conectar else None
        if not url:
            await responder(update.message,
                            "⚙️ La conexión con Belo aún no está configurada en este servidor.\n"
                            "Cuando se configure, aquí te llegará el enlace para vincular tu cuenta.")
            return
        pasos = ("Toca el botón, entra a Belo con tu usuario y autoriza el acceso.\n\n")
        if self.oauth_manual:
            pasos = ("1️⃣ Toca el botón, entra a Belo con tu usuario y autoriza el acceso.\n"
                     "2️⃣ Al final se abrirá una página que *no carga* (dirección con 127.0.0.1). Es normal.\n"
                     "3️⃣ Copia esa dirección y pégala aquí en el chat:\n"
                     "   • En el navegador de Telegram: menú ⋮ (arriba) → *Copiar enlace*.\n"
                     "   • En Chrome o Safari: toca la barra de direcciones → *Copiar*.\n\n")
        # El link va en un botón: dentro de texto Markdown, el "_" de chat_id rompe el formato.
        await responder(
            update.message,
            "🔗 *Conecta tu cuenta de Belo*\n\n" + pasos +
            "⏱ El enlace vence en 10 minutos. Usa /conectar para pedir uno nuevo.\n"
            "🛡 Solo se solicita acceso de *solo lectura*. No se moverá dinero.",
            parse_mode="Markdown",
            reply_markup=teclado_enlace("🔗 Conectar mi Belo", url),
        )

    async def web(self, update, context) -> None:
        """/web: link de un solo uso (10 min) para abrir la web con TU cuenta."""
        uid = self._usuario(update)
        if not self.url_web:
            await responder(update.message, "⚙️ La web aún no está configurada en este servidor (falta WEB_PUBLIC_URL).")
            return
        token = self.repo.crear_token_web(uid, 10)
        url = f"{self.url_web}/?t={token}"
        await responder(
            update.message,
            f"🖥 Abre tu panel en la web:\n{url}\n\n"
            "⏱ El enlace sirve una sola vez y vence en 10 minutos. No lo compartas.",
            disable_web_page_preview=True,
            reply_markup=teclado_enlace("🖥 Abrir mi panel", url),
        )

    async def lectura(self, update, context, comando: str) -> None:
        uid = self._usuario(update)
        # Indicador de "escribiendo..."
        try:
            await context.bot.send_chat_action(
                chat_id=update.effective_chat.id, action="typing"
            )
        except AttributeError:
            pass
        try:
            herramientas = self.crear_herramientas(uid)
            nombre_tool = COMANDOS_LECTURA[comando]
            res = herramientas.ejecutar(nombre_tool, {})
        except Exception as exc:
            _LOG.warning("Error creando herramientas para usuario %s: %s", uid, exc)
            await responder(update.message, 
                "⚠️ No pude consultar tu cuenta de Belo.\n\n"
                "Si ya la conectaste, intenta de nuevo en un momento.\n"
                "Si no la has conectado, usa /conectar primero.",
                parse_mode="Markdown",
            )
            return

        if not res.get("ok"):
            error = res.get("error", "Error desconocido")
            if "oauth" in error.lower() or "token" in error.lower() or "autoriza" in error.lower():
                await responder(update.message, AYUDA_BELO_NO_CONECTADO, parse_mode="Markdown")
            else:
                await responder(update.message, f"❌ {error}", parse_mode="Markdown")
            return

        # Formateo rico según el tipo de comando
        if comando == "saldo":
            saldo = res.get("saldo_seguro")
            cobros = res.get("cobros", [])
            compromisos = res.get("compromisos", [])
            metas = res.get("metas", [])
            partes = []

            if isinstance(saldo, dict):
                partes.append(_resumir_saldo(saldo))
            if cobros:
                partes.append(_resumir_cobros(cobros))
            if compromisos:
                partes.append(f"📅 *Compromisos activos:* {len(compromisos)}")
            if metas:
                partes.append(f"🎯 *Metas activas:* {len(metas)}")

            texto = "\n\n".join(partes) if partes else "No hay datos disponibles."

        elif comando == "cobros":
            cobros = res.get("cobros", [])
            texto = _resumir_cobros(cobros)

        elif comando == "libre":
            saldo = res.get("saldo_seguro")
            texto = _resumir_saldo(saldo) if isinstance(saldo, dict) else Agente._resumir_resultado(res)

        elif comando == "metas":
            metas = res.get("metas", [])
            if not metas:
                texto = "🎯 No tienes metas registradas.\n\nPuede escribirme _\"crear meta ahorro $500 USDC\"_ para crear una."
            else:
                lineas = []
                for m in metas:
                    meta = m.get("meta", {})
                    ev = m.get("evaluacion", {})
                    icono = "✅" if ev.get("posible") else "⚠️"
                    lineas.append(
                        f"{icono} *{meta.get('nombre', '?')}*: "
                        f"{_fmt_monto(meta.get('objetivo', '0'), meta.get('activo', 'USDC'))} — "
                        f"{ev.get('motivo', '')}"
                    )
                texto = "🎯 *Metas de ahorro:*\n" + "\n".join(lineas)

        elif comando == "reglas":
            reglas = res.get("reglas", {})
            if isinstance(reglas, dict):
                texto = (
                    f"📜 *Reglas activas:*\n"
                    f"• Colchón mínimo: {_fmt_monto(reglas.get('colchon_usd', '?'), 'USD')}\n"
                    f"• Límite por operación: {_fmt_monto(reglas.get('auto_max_usd_por_operacion', '?'), 'USD')}\n"
                    f"• Límite diario: {_fmt_monto(reglas.get('auto_max_usd_por_dia', '?'), 'USD')}\n"
                    f"• Impuestos: {reglas.get('impuestos_pct', '?')}%"
                )
            else:
                texto = Agente._resumir_resultado(res)
        else:
            texto = Agente._resumir_resultado(res)

        if self._es_simulado(herramientas):
            texto = f"🧪 _Datos simulados (modo prueba)_\n\n{texto}"

        await responder(update.message, texto, parse_mode="Markdown")

    async def cobrar(self, update, context) -> None:
        """/cobrar <activo> [red]: dirección de depósito (solo lectura) con aviso de verificar la red."""
        args = list(getattr(context, "args", None) or [])
        if not args:
            await responder(update.message, "Dime qué activo quieres recibir, por ejemplo: /cobrar USDT")
            return
        try:
            herramientas = self.crear_herramientas(self._usuario(update))
            peticion = {"activo": args[0]}
            if len(args) > 1:
                peticion["red"] = args[1]
            res = herramientas.ejecutar("ver_direccion_deposito", peticion)
        except Exception as exc:
            _LOG.warning("Error en /cobrar: %s", exc)
            await responder(update.message, "⚠️ No pude consultar tu cuenta de Belo. Intenta de nuevo en un momento.")
            return
        if not res.get("ok"):
            await responder(update.message, f"❌ {res.get('error', 'Error desconocido')}")
            return
        lineas = [f"• Red *{d['red']}*: `{d['direccion']}`" for d in res["direcciones"]]
        texto = "\n".join([f"📥 *Para recibir {res['activo']}:*", *lineas, "", f"⚠️ {res['aviso']}"])
        if self._es_simulado(herramientas):
            texto = f"🧪 _Datos simulados (modo prueba)_\n\n{texto}"
        await responder(update.message, texto, parse_mode="Markdown")

    async def reporte(self, update, context) -> None:
        uid = self._usuario(update)
        args = [a.lower() for a in (context.args or [])]
        formato = next((a for a in args if a in ("excel", "word")), None)
        if not formato:
            await responder(update.message, 
                "📊 *Uso:* /reporte <mes> excel|word\n_Ejemplo: /reporte 2026-11 excel_",
                parse_mode="Markdown",
            )
            return
        try:
            await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="upload_document")
        except AttributeError:
            pass
        periodo = next((a for a in args if a != formato), "")
        try:
            herramientas = self.crear_herramientas(uid)
            res = herramientas.ejecutar("generar_reporte", {"formato": formato, "periodo": periodo})
        except Exception as exc:
            _LOG.warning("Error generando reporte para usuario %s: %s", uid, exc)
            await responder(update.message, "❌ No pude generar el reporte. Intenta de nuevo.", parse_mode="Markdown")
            return
        if not res.get("ok"):
            await responder(update.message, f"❌ {res.get('error', 'Error al generar el reporte.')}", parse_mode="Markdown")
            return
        ruta = Path(res["ruta"])
        if self._es_simulado(herramientas):
            await responder(update.message, "🧪 _Reporte con datos simulados._", parse_mode="Markdown")
        with ruta.open("rb") as f:
            await update.message.reply_document(document=f, filename=ruta.name,
                                                caption=f"📊 Reporte {periodo or 'actual'}")

    async def avisos(self, update, context) -> None:
        uid = self._usuario(update)
        arg = ((context.args or [""])[0]).lower()
        if arg not in ("on", "off"):
            estado = "activados 🔔" if self.avisos_activos(uid) else "desactivados 🔕"
            await responder(update.message, 
                f"🔔 *Avisos diarios:* {estado}\n\nUsa /avisos on o /avisos off para cambiarlos.",
                parse_mode="Markdown",
            )
            return
        self.repo.registrar(f"avisos:{arg}", {}, uid)
        if arg == "on":
            await responder(update.message, "🔔 *Avisos activados.* Te avisaré cada mañana con tu panorama.", parse_mode="Markdown")
        else:
            await responder(update.message, "🔕 *Avisos desactivados.* Puedes reactivarlos con /avisos on.", parse_mode="Markdown")

    def avisos_activos(self, usuario_id: int) -> bool:
        """Activos por defecto; manda el último /avisos on|off de la persona (misma regla que el servidor)."""
        from servidor.tareas import avisos_activos

        return avisos_activos(self.repo, usuario_id)

    # ---- texto, voz y botones
    async def completar_conexion_pegada(self, update, texto: str) -> bool:
        """Si ``texto`` es la dirección de retorno de Belo (127.0.0.1/…?code=…&state=…), completa la conexión.

        Reenvía ``state``/``code`` al callback del propio servidor, que valida el state, intercambia el
        código (PKCE) y avisa "cuenta conectada". Devuelve True si el mensaje era una dirección de retorno.
        """
        url = extraer_retorno_oauth(texto)
        if url is None:
            return False
        if not self.url_base:
            await responder(update.message, "⚙️ La conexión con Belo no está configurada en este servidor.")
            return True
        import httpx

        params = {k: v for k, v in url.items() if k in ("state", "code", "error", "iss")}
        try:
            async with httpx.AsyncClient(timeout=30) as http:
                r = await http.get(f"{self.url_base}/oauth/belo/callback", params=params)
        except httpx.HTTPError as exc:
            _LOG.warning("No se pudo completar la conexión pegada: %s", type(exc).__name__)
            r = None
        if r is not None and r.status_code == 200:
            return True  # el callback ya envió "Listo, tu cuenta de Belo quedó conectada ✅"
        await responder(update.message,
                        "⚠️ No pude completar la conexión con esa dirección. Puede haber vencido: "
                        "pide un enlace nuevo con /conectar y pega la dirección apenas termines en Belo.")
        return True

    async def texto(self, update, context) -> None:
        uid = self._usuario(update)
        if await self.completar_conexion_pegada(update, update.message.text or ""):
            return
        try:
            await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
        except AttributeError:
            pass
        try:
            herramientas = self.crear_herramientas(uid)
            agente = Agente(self.llm, herramientas)
            respuesta = agente.responder(update.message.text)
        except Exception as exc:
            _LOG.warning("Error en texto libre para usuario %s: %s", uid, exc)
            await responder(update.message, 
                "⚠️ No pude procesar tu mensaje ahora mismo.\n"
                "Prueba con un comando: /saldo, /cobros o /metas.",
                parse_mode="Markdown",
            )
            return
        texto_final = self._etiquetar_fuente(respuesta, herramientas)
        await responder(update.message, texto_final, parse_mode="Markdown")
        pendientes = getattr(herramientas, "propuestas_nuevas", [])
        for p in list(pendientes):
            await responder(update.message, 
                f"✏️ ¿Confirmas este cambio?\n{p['resumen']}\n_Vence en {p['vence_en_min']} minutos._",
                parse_mode="Markdown", reply_markup=teclado_cambio(p["id"]))
        pendientes.clear()
        ops = getattr(herramientas, "operaciones_nuevas", [])
        for o in list(ops):
            await responder(update.message, 
                f"🧾 Operación preparada:\n{o['resumen']}\n_Solo se ejecuta si la apruebas acá._",
                parse_mode="Markdown", reply_markup=teclado_aprobacion(o["id"]))
        ops.clear()

    @staticmethod
    def _es_simulado(herramientas: Herramientas) -> bool:
        return getattr(herramientas.ctx, "fuente_datos", "simulado") == "simulado"

    @classmethod
    def _etiquetar_fuente(cls, texto: str, herramientas: Herramientas) -> str:
        return f"🧪 _Datos simulados._\n{texto}" if cls._es_simulado(herramientas) else texto

    async def voz(self, update, context) -> None:
        await responder(update.message, 
            "🎙️ Todavía no entiendo notas de voz.\n"
            "Escríbeme el mensaje y te respondo enseguida.",
            parse_mode="Markdown",
        )

    async def boton(self, update, context) -> None:
        q = update.callback_query
        accion, _, ref = (q.data or "").partition(":")
        if accion in ("confirmar", "cancelar") and ref:
            from motor import cambios_pendientes
            ok, msg = cambios_pendientes.resolver(self.repo, self._usuario(update), ref, accion)
            await q.answer("Listo" if ok else "No se aplicó")
            await editar(q, msg)
            return
        if accion not in ("aprobar", "rechazar") or not ref:
            await q.answer("Acción no válida.")
            return
        uid = self._usuario(update)
        from servidor import aprobacion
        if accion == "rechazar" and aprobacion.rechazar_operacion(self.repo, uid, ref):
            await q.answer("Listo")
            await editar(q, "❌ Rechazado. No se movió dinero.")
            return
        if accion == "aprobar":
            try:
                banco = self.crear_herramientas(uid).ctx.banco
                msg = aprobacion.aprobar_operacion(self.repo, uid, ref, banco)
            except Exception as exc:  # no dejar el botón colgado
                _LOG.warning("Error al ejecutar aprobación de %s: %s", uid, exc)
                msg = "⚠️ No pude ejecutarla ahora. Revisa Belo antes de reintentar."
            if msg is not None:
                await q.answer("Listo")
                await editar(q, msg)
                return
        self.repo.registrar(f"aprobacion:{accion}", {"ref": ref}, uid)
        await q.answer("Listo")
        if accion == "aprobar":
            await editar(q, 
                "✅ *Decisión registrada localmente.*\n"
                "_Esto no aprueba pagos en Belo ni ejecuta operaciones._",
                parse_mode="Markdown",
            )
        else:
            await editar(q, 
                "❌ *Rechazado localmente.* No se hizo nada.",
                parse_mode="Markdown",
            )


def crear_aplicacion(token: str, bot: BotLukas):
    """Arma la ``Application`` de python-telegram-bot con todos los handlers."""
    from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", bot.start))
    app.add_handler(CommandHandler("conectar", bot.conectar))
    app.add_handler(CommandHandler("web", bot.web))
    for cmd in COMANDOS_LECTURA:
        app.add_handler(CommandHandler(cmd, lambda u, c, _c=cmd: bot.lectura(u, c, _c)))
    app.add_handler(CommandHandler("cobrar", bot.cobrar))
    app.add_handler(CommandHandler("reporte", bot.reporte))
    app.add_handler(CommandHandler("avisos", bot.avisos))
    app.add_handler(CallbackQueryHandler(bot.boton))
    app.add_handler(MessageHandler(filters.VOICE, bot.voz))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.texto))
    return app


def ejecutar(app, env: dict | None = None) -> None:
    """Arranca en polling junto al servidor FastAPI."""
    e = os.environ if env is None else env
    if (e.get("TELEGRAM_MODO") or "polling").lower() == "webhook":
        raise ValueError(
            "TELEGRAM_MODO=webhook se atiende desde FastAPI (servidor/webhook.py); usa polling aquí."
        )
    app.run_polling()
