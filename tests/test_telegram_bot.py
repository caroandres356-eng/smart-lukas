"""Tests de canales/telegram_bot.py con objetos falsos de Telegram (sin red)."""
import asyncio
from types import SimpleNamespace

import pytest

from agente.llm import ClienteNinguno
from canales.telegram_bot import BotLukas, crear_aplicacion, ejecutar, formatear, teclado_aprobacion
from tests.test_herramientas import crear


class Msg:
    def __init__(self, text=""):
        self.text, self.respuestas, self.docs = text, [], []

    async def reply_text(self, t, **kw):
        self.respuestas.append(t)

    async def reply_document(self, document, filename=None, **kw):
        self.docs.append((filename, document.read(4)))


class Query:
    def __init__(self, data):
        self.data, self.avisos, self.editado = data, [], None

    async def answer(self, t=""):
        self.avisos.append(t)

    async def edit_message_text(self, t):
        self.editado = t


def upd(text="", query=None):
    return SimpleNamespace(effective_chat=SimpleNamespace(id=1, first_name="Ana"), message=Msg(text),
                           callback_query=query)


def ctx(*args):
    return SimpleNamespace(args=list(args))


def montar(tmp_path):
    h, repo, u = crear(tmp_path)
    return BotLukas(repo, lambda uid: h, ClienteNinguno()), repo, u


def correr(c):
    return asyncio.run(c)


def test_start_y_conectar(tmp_path):
    bot, _, _ = montar(tmp_path)
    u = upd()
    correr(bot.start(u, ctx()))
    assert "/saldo" in u.message.respuestas[0]
    u2 = upd()
    correr(bot.conectar(u2, ctx()))
    assert "Aún no" in u2.message.respuestas[0]
    bot.url_conectar = lambda uid: "https://ejemplo.test/oauth"
    u3 = upd()
    correr(bot.conectar(u3, ctx()))
    assert "https://ejemplo.test/oauth" in u3.message.respuestas[0]


@pytest.mark.parametrize("cmd", ["saldo", "libre", "cobros", "metas", "reglas"])
def test_comandos_de_lectura(tmp_path, cmd):
    bot, _, _ = montar(tmp_path)
    u = upd()
    correr(bot.lectura(u, ctx(), cmd))
    assert u.message.respuestas[0].startswith("🧪 Datos simulados.")
    assert "{" not in u.message.respuestas[0]


def test_reporte_envia_archivo(tmp_path):
    bot, _, _ = montar(tmp_path)
    u = upd()
    correr(bot.reporte(u, ctx("2026-11", "excel")))
    assert u.message.respuestas == ["🧪 Datos simulados."]
    assert u.message.docs and u.message.docs[0][0].endswith(".xlsx") and u.message.docs[0][1] == b"PK\x03\x04"
    u2 = upd()
    correr(bot.reporte(u2, ctx("2026-11")))
    assert "Uso" in u2.message.respuestas[0] and not u2.message.docs


def test_avisos_on_off(tmp_path):
    bot, _, usr = montar(tmp_path)
    assert bot.avisos_activos(usr.id)
    correr(bot.avisos(upd(), ctx("off")))
    assert not bot.avisos_activos(usr.id)
    correr(bot.avisos(upd(), ctx("on")))
    assert bot.avisos_activos(usr.id)
    u = upd()
    correr(bot.avisos(u, ctx("quizas")))
    assert "Uso" in u.message.respuestas[0]


def test_texto_libre_va_al_agente_y_voz_no_soportada(tmp_path):
    bot, _, _ = montar(tmp_path)
    u = upd("/saldo")
    correr(bot.texto(u, ctx()))
    assert u.message.respuestas[0].startswith("🧪 Datos simulados.")
    assert "{" not in u.message.respuestas[0]
    u2 = upd()
    correr(bot.voz(u2, ctx()))
    assert "voz" in u2.message.respuestas[0]


def test_botones_registran_sin_mover_dinero(tmp_path):
    bot, repo, usr = montar(tmp_path)
    q = Query("aprobar:abc")
    correr(bot.boton(upd(query=q), ctx()))
    assert "no aprueba pagos en Belo" in q.editado
    assert any(b.evento == "aprobacion:aprobar" for b in repo.listar_bitacora(usr.id))
    q2 = Query("rechazar:abc")
    correr(bot.boton(upd(query=q2), ctx()))
    assert "Rechazado" in q2.editado
    q3 = Query("hackear:x")
    correr(bot.boton(upd(query=q3), ctx()))
    assert q3.editado is None


def test_formatear_y_teclado():
    assert "a b: 1" in formatear({"ok": True, "a_b": "1"})
    kb = teclado_aprobacion("r1")
    assert [b.callback_data for b in kb.inline_keyboard[0]] == ["aprobar:r1", "rechazar:r1"]


def test_aplicacion_y_modos(tmp_path):
    bot, _, _ = montar(tmp_path)
    assert crear_aplicacion("123:ABC", bot).handlers
    with pytest.raises(ValueError):
        ejecutar(SimpleNamespace(), {"TELEGRAM_MODO": "webhook"})

    class AppFalsa:
        def run_polling(self):
            self.modo = "polling"

        def run_webhook(self, **kw):
            self.modo, self.kw = "webhook", kw

    a = AppFalsa()
    ejecutar(a, {})
    assert a.modo == "polling"
    ejecutar(a, {"TELEGRAM_MODO": "webhook", "PUBLIC_BASE_URL": "https://x.test/"})
    assert a.kw["webhook_url"] == "https://x.test/telegram"
