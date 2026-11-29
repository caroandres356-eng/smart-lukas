"""Tests de canales/telegram_bot.py con objetos falsos de Telegram (sin red)."""
import asyncio
from types import SimpleNamespace

import pytest

from agente.llm import ClienteNinguno
from canales.telegram_bot import (
    BotLukas, crear_aplicacion, ejecutar, formatear, teclado_aprobacion, teclado_menu,
)
from tests.test_herramientas import crear


class Msg:
    def __init__(self, text=""):
        self.text, self.respuestas, self.docs, self.markups = text, [], [], []

    async def reply_text(self, t, **kw):
        self.respuestas.append(t)
        self.markups.append(kw.get("reply_markup"))

    async def reply_document(self, document, filename=None, **kw):
        self.docs.append((filename, document.read(4)))


class Query:
    def __init__(self, data):
        self.data, self.avisos, self.editado = data, [], None

    async def answer(self, t=""):
        self.avisos.append(t)

    async def edit_message_text(self, t, **kw):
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
    assert u.message.markups[0].resize_keyboard
    assert "/conectar" in [b.text for row in u.message.markups[0].keyboard for b in row]
    u2 = upd()
    correr(bot.conectar(u2, ctx()))
    # Sin url_conectar configurada, el mensaje indica que no está configurada
    assert "no está configurada" in u2.message.respuestas[0].lower() or "aún no" in u2.message.respuestas[0].lower()
    # Link real de producción: lleva "_" (chat_id), que rompe el Markdown si va en el texto.
    url = "https://api.test/oauth/belo/inicio?chat_id=123"
    bot.url_conectar = lambda uid: url
    u3 = upd()
    correr(bot.conectar(u3, ctx()))
    assert url not in u3.message.respuestas[0]  # el link va en el botón, no en el texto Markdown
    boton = u3.message.markups[0].inline_keyboard[0][0]
    assert boton.url == url and "Conectar" in boton.text


class MsgEstricto(Msg):
    """Como Telegram real: rechaza Markdown con un "_" sin cerrar."""

    async def reply_text(self, t, **kw):
        if kw.get("parse_mode") and t.count("_") % 2:
            raise Exception("Can't parse entities: can't find end of the entity starting at byte offset 243")
        await super().reply_text(t, **kw)


def test_responder_reenvia_sin_formato_si_markdown_invalido():
    from canales.telegram_bot import responder
    m = MsgEstricto()
    correr(responder(m, "Cliente *acme_sa* te debe 100", parse_mode="Markdown"))
    assert m.respuestas == ["Cliente *acme_sa* te debe 100"]  # llegó, sin formato
    m2 = MsgEstricto()
    with pytest.raises(Exception, match="otro error"):
        async def falla(t, **kw):
            raise Exception("otro error")
        m2.reply_text = falla
        correr(responder(m2, "hola", parse_mode="Markdown"))  # otros errores no se ocultan


def test_conectar_no_se_queda_callado_con_telegram_estricto(tmp_path):
    bot, _, _ = montar(tmp_path)
    bot.url_conectar = lambda uid: "https://api.test/oauth/belo/inicio?chat_id=123"
    u = upd()
    u.message = MsgEstricto()
    correr(bot.conectar(u, ctx()))
    assert len(u.message.respuestas) == 1 and u.message.markups[0] is not None


@pytest.mark.parametrize("cmd", ["saldo", "libre", "cobros", "metas", "reglas"])
def test_comandos_de_lectura(tmp_path, cmd):
    bot, _, _ = montar(tmp_path)
    u = upd()
    correr(bot.lectura(u, ctx(), cmd))
    # Respuesta existe y contiene indicador de datos simulados
    assert u.message.respuestas, f"No hubo respuesta para /{cmd}"
    resp = u.message.respuestas[0]
    assert "🧪" in resp, f"/{cmd} no marcó datos simulados: {resp!r}"
    assert "{" not in resp, f"/{cmd} expuso JSON: {resp!r}"


def test_reporte_envia_archivo(tmp_path):
    bot, _, _ = montar(tmp_path)
    u = upd()
    correr(bot.reporte(u, ctx("2026-11", "excel")))
    assert any("🧪" in r for r in u.message.respuestas)
    assert u.message.docs and u.message.docs[0][0].endswith(".xlsx") and u.message.docs[0][1] == b"PK\x03\x04"
    u2 = upd()
    correr(bot.reporte(u2, ctx("2026-11")))
    assert "Uso" in u2.message.respuestas[0] or "uso" in u2.message.respuestas[0].lower()
    assert not u2.message.docs


def test_avisos_on_off(tmp_path):
    bot, _, usr = montar(tmp_path)
    assert bot.avisos_activos(usr.id)
    correr(bot.avisos(upd(), ctx("off")))
    assert not bot.avisos_activos(usr.id)
    correr(bot.avisos(upd(), ctx("on")))
    assert bot.avisos_activos(usr.id)
    u = upd()
    correr(bot.avisos(u, ctx("quizas")))
    # Cuando el arg no es on/off, debe mencionar cómo usarse
    assert "/avisos" in u.message.respuestas[0]


def test_texto_libre_va_al_agente_y_voz_no_soportada(tmp_path):
    bot, _, _ = montar(tmp_path)
    u = upd("/saldo")
    correr(bot.texto(u, ctx()))
    assert "🧪" in u.message.respuestas[0]
    assert "{" not in u.message.respuestas[0]
    u2 = upd()
    correr(bot.voz(u2, ctx()))
    assert "voz" in u2.message.respuestas[0]


def test_botones_registran_sin_mover_dinero(tmp_path):
    bot, repo, usr = montar(tmp_path)
    q = Query("aprobar:abc")
    correr(bot.boton(upd(query=q), ctx()))
    assert q.editado is not None
    # Debe indicar que se registró localmente y no se aprueba en Belo
    assert "Belo" in q.editado or "registrada" in q.editado.lower()
    assert any(b.evento == "aprobacion:aprobar" for b in repo.listar_bitacora(usr.id))
    q2 = Query("rechazar:abc")
    correr(bot.boton(upd(query=q2), ctx()))
    assert "Rechazado" in q2.editado or "rechazado" in q2.editado.lower()
    q3 = Query("hackear:x")
    correr(bot.boton(upd(query=q3), ctx()))
    assert q3.editado is None


def test_formatear_y_teclado():
    # formatear capitaliza el nombre del campo y agrega bullet
    resultado = formatear({"ok": True, "a_b": "1"})
    assert "A b" in resultado and "1" in resultado
    kb = teclado_aprobacion("r1")
    assert [b.callback_data for b in kb.inline_keyboard[0]] == ["aprobar:r1", "rechazar:r1"]
    botones = {b.text for fila in teclado_menu().keyboard for b in fila}
    assert botones == {"/saldo", "/libre", "/cobros", "/metas", "/reglas", "/conectar", "/reporte", "/avisos"}


def test_aplicacion_y_modos(tmp_path):
    bot, _, _ = montar(tmp_path)
    assert crear_aplicacion("123:ABC", bot).handlers
    with pytest.raises(ValueError, match="usa polling aquí"):
        ejecutar(SimpleNamespace(), {"TELEGRAM_MODO": "webhook"})

    class AppFalsa:
        def run_polling(self):
            self.modo = "polling"

    a = AppFalsa()
    ejecutar(a, {})
    assert a.modo == "polling"


def test_cobrar_muestra_direccion_y_aviso(tmp_path):
    bot, _, _ = montar(tmp_path)
    u = upd()
    correr(bot.cobrar(u, ctx()))
    assert "/cobrar USDT" in u.message.respuestas[0]
    h = bot.crear_herramientas(1)
    h.ctx.direcciones = lambda a: {"addresses": [{"currency": "USDT", "network": "TRON", "address": "TXYZ"}]}
    u2 = upd()
    correr(bot.cobrar(u2, ctx("USDT")))
    r = u2.message.respuestas[0]
    assert "TXYZ" in r and "TRON" in r and "red" in r.lower() and "⚠️" in r
    u3 = upd()
    correr(bot.cobrar(u3, ctx("USDT", "SOL")))
    assert "❌" in u3.message.respuestas[0]


def test_boton_aprobar_operacion_preparada_y_rechazar(tmp_path):
    from datetime import date
    from core.modelos import Operacion
    from servidor.aprobacion import guardar_operacion
    bot, repo, usr = montar(tmp_path)
    op = Operacion(tipo="conversion", desde="USDC", hacia="USDT", monto="10", categoria="conversion", fecha_programada=date(2026, 1, 1))
    op2 = Operacion(tipo="conversion", desde="USDC", hacia="USDT", monto="5", categoria="conversion", fecha_programada=date(2026, 1, 1))
    guardar_operacion(repo, usr.id, op)
    guardar_operacion(repo, usr.id, op2)
    q = Query(f"aprobar:{op.id}")
    correr(bot.boton(upd(query=q), ctx()))
    assert q.editado and "no puede ejecutar" in q.editado  # el banco falso no tiene preview
    assert any(b.evento == "aprobacion:operacion" for b in repo.listar_bitacora(usr.id))
    q2 = Query(f"rechazar:{op2.id}")
    correr(bot.boton(upd(query=q2), ctx()))
    assert "Rechazado" in q2.editado
    assert any(b.evento == "rechazo:operacion" for b in repo.listar_bitacora(usr.id))


# ---- conexión con Belo en modo manual (redirect loopback que Belo sí acepta)

def test_extraer_retorno_oauth():
    from canales.telegram_bot import extraer_retorno_oauth
    q = extraer_retorno_oauth("listo: http://127.0.0.1:8765/callback?code=abc_1&state=xyz&iss=https%3A%2F%2Fb")
    assert q == {"code": "abc_1", "state": "xyz", "iss": "https://b"}
    assert extraer_retorno_oauth("http://localhost/cb?error=access_denied&state=s")["error"] == "access_denied"
    assert extraer_retorno_oauth("https://evil.test/cb?code=a&state=b") is None  # solo loopback
    assert extraer_retorno_oauth("http://127.0.0.1:8765/callback?code=a") is None  # sin state
    assert extraer_retorno_oauth("hola, ¿cuánto tengo libre?") is None


def test_conectar_manual_explica_pegar_la_direccion(tmp_path):
    bot, _, _ = montar(tmp_path)
    bot.url_conectar = lambda uid: "https://api.test/oauth/belo/inicio?chat_id=1"
    bot.oauth_manual = True
    u = upd()
    correr(bot.conectar(u, ctx()))
    assert "127.0.0.1" in u.message.respuestas[0] and "pégala aquí" in u.message.respuestas[0]


class _Resp:
    def __init__(self, status):
        self.status_code = status


def _http_falso(monkeypatch, status, llamadas):
    import httpx

    class Cliente:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, params=None):
            llamadas.append((url, params))
            return _Resp(status)

    monkeypatch.setattr(httpx, "AsyncClient", Cliente)


def test_direccion_pegada_completa_la_conexion(tmp_path, monkeypatch):
    bot, _, _ = montar(tmp_path)
    bot.url_base = "https://api.test"
    llamadas = []
    _http_falso(monkeypatch, 200, llamadas)
    u = upd("http://127.0.0.1:8765/callback?code=COD&state=EST&iss=https%3A%2F%2Fbifrost")
    correr(bot.texto(u, SimpleNamespace(bot=None)))
    assert llamadas == [("https://api.test/oauth/belo/callback",
                         {"code": "COD", "state": "EST", "iss": "https://bifrost"})]
    assert u.message.respuestas == []  # el callback del servidor manda "cuenta conectada ✅"


def test_direccion_pegada_vencida_avisa(tmp_path, monkeypatch):
    bot, _, _ = montar(tmp_path)
    bot.url_base = "https://api.test"
    _http_falso(monkeypatch, 400, [])
    u = upd("http://127.0.0.1:8765/callback?code=COD&state=VIEJO")
    correr(bot.texto(u, SimpleNamespace(bot=None)))
    assert "/conectar" in u.message.respuestas[0]


def test_extraer_retorno_tolera_copias_del_celular():
    from canales.telegram_bot import extraer_retorno_oauth
    esperado = {"code": "C1", "state": "S1"}
    assert extraer_retorno_oauth("127.0.0.1:8765/callback?code=C1&state=S1") == esperado  # sin http://
    assert extraer_retorno_oauth("code=C1&state=S1") == esperado  # solo la consulta
    assert extraer_retorno_oauth("aquí va: callback?code=C1&state=S1 gracias") == esperado
    assert extraer_retorno_oauth("state=S1") is None  # sin código
    assert extraer_retorno_oauth("mi presupuesto es 2000") is None
