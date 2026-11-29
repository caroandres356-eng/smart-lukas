"""Tests del envío de mensajes de Telegram desde el servidor (sin red: httpx.MockTransport)."""
import json
import logging

import httpx
import pytest

from almacen.repositorio import crear_repositorio
from canales.enviador import crear_enviador, es_chat_telegram
from servidor import tareas
from servidor.principal import crear_desde_entorno

TOKEN = "123456:TOKEN-DE-PRUEBA"


def _cliente(respuesta, capturas):
    def manejar(req: httpx.Request):
        capturas.append(req)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta
    return httpx.Client(transport=httpx.MockTransport(manejar))


def _repo(tmp_path):
    return crear_repositorio(f"sqlite:///{tmp_path / 't.db'}", "a" * 43 + "=")


@pytest.mark.parametrize("chat,esperado", [("123", True), ("-100200", True), (" 42 ", True),
                                           ("web-local", False), ("", False), ("12a", False)])
def test_es_chat_telegram(chat, esperado):
    assert es_chat_telegram(chat) is esperado


def test_envia_mensaje_ok(tmp_path):
    capt = []
    enviar = crear_enviador(TOKEN, cliente=_cliente(httpx.Response(200, json={"ok": True}), capt))
    assert enviar("987", "hola") is True
    req = capt[0]
    assert req.url.path == f"/bot{TOKEN}/sendMessage"
    assert json.loads(req.content) == {"chat_id": 987, "text": "hola"}


def test_omite_perfil_local_sin_llamar_a_telegram():
    capt = []
    enviar = crear_enviador(TOKEN, cliente=_cliente(httpx.Response(200, json={"ok": True}), capt))
    assert enviar("web-local", "hola") is False
    assert capt == []


def test_rechazo_de_telegram_devuelve_false_sin_filtrar_token(caplog):
    capt = []
    resp = httpx.Response(400, json={"ok": False, "description": "Bad Request: chat not found"})
    enviar = crear_enviador(TOKEN, cliente=_cliente(resp, capt))
    with caplog.at_level(logging.WARNING):
        assert enviar("1", "hola") is False
    assert "chat not found" in caplog.text
    assert TOKEN not in caplog.text


def test_error_de_red_devuelve_false_sin_filtrar_token(caplog):
    enviar = crear_enviador(TOKEN, cliente=_cliente(httpx.ConnectError(f"fallo bot{TOKEN}"), []))
    with caplog.at_level(logging.WARNING):
        assert enviar("1", "hola") is False
    assert TOKEN not in caplog.text


def test_sin_token_falla_al_crear():
    with pytest.raises(ValueError):
        crear_enviador("  ")


def test_avisos_activos_ignora_eventos_que_no_son_on_off(tmp_path):
    repo = _repo(tmp_path)
    uid = repo.obtener_o_crear_usuario("7").id
    assert tareas.avisos_activos(repo, uid) is True
    repo.registrar("avisos:error", {"error": "x"}, uid)
    repo.registrar("avisos:fallo_envio", {}, uid)
    assert tareas.avisos_activos(repo, uid) is True  # un fallo no apaga los avisos
    repo.registrar("avisos:off", {}, uid)
    repo.registrar("avisos:error", {"error": "x"}, uid)
    assert tareas.avisos_activos(repo, uid) is False
    repo.registrar("avisos:on", {}, uid)
    assert tareas.avisos_activos(repo, uid) is True


class _Herr:
    def ejecutar(self, nombre, args=None):
        return {"ok": True, "cobros": [{"cobro_id": "1", "cliente": "Acme", "estado": "vencido",
                                        "pendiente": "100", "esperado": "100", "recibido": "0"}]}


def test_enviar_avisos_salta_perfil_web_y_no_cuenta_fallos(tmp_path):
    repo = _repo(tmp_path)
    repo.obtener_o_crear_usuario("web-local")
    tg = repo.obtener_o_crear_usuario("55").id
    destinos = []

    def enviar_que_falla(chat, texto):
        destinos.append(chat)
        return False

    assert tareas.enviar_avisos(repo, lambda uid: _Herr(), enviar_que_falla) == 0
    assert destinos == ["55"]  # nunca intenta "web-local"
    assert [b.evento for b in repo.listar_bitacora(tg)] == ["avisos:fallo_envio"]
    assert tareas.avisos_activos(repo, tg) is True


def test_principal_cablea_enviador_solo_con_token(tmp_path, monkeypatch):
    llamadas = []
    monkeypatch.setattr("canales.enviador.crear_enviador", lambda t: llamadas.append(t) or (lambda c, x: True))
    base = {"DATABASE_URL": f"sqlite:///{tmp_path / 'p.db'}", "CIFRADO_LLAVE": "a" * 43 + "=",
            "PROGRAMAR_TAREAS": "false", "BANCO_MODO": "simulado"}
    crear_desde_entorno(dict(base))
    assert llamadas == []
    crear_desde_entorno(dict(base, TELEGRAM_BOT_TOKEN=TOKEN))
    assert llamadas == [TOKEN]


def test_principal_no_se_cae_con_ia_y_banco_real_sin_autorizacion(tmp_path):
    """IA + BANCO_MODO=mcp sin LLM_DATOS_REALES: el servidor arranca sin IA en vez de caerse."""
    from fastapi.testclient import TestClient

    env = {"DATABASE_URL": f"sqlite:///{tmp_path / 'p.db'}", "CIFRADO_LLAVE": "a" * 43 + "=",
           "PROGRAMAR_TAREAS": "false", "BANCO_MODO": "mcp", "PUBLIC_BASE_URL": "https://x.test",
           "LLM_PROVEEDOR": "gemini", "LLM_API_KEY": "k", "TELEGRAM_MODO": "webhook",
           "TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_WEBHOOK_SECRETO": "s"}
    app = crear_desde_entorno(env)
    assert TestClient(app).get("/salud").json() == {"ok": True}


def test_conexion_oauth_manual_con_redirect_loopback(tmp_path):
    from servidor.conectar import armar_conexion_belo
    repo = _repo(tmp_path)
    base = {"BANCO_MODO": "mcp", "PUBLIC_BASE_URL": "https://api.test", "CIFRADO_LLAVE": "a" * 43 + "="}
    normal = armar_conexion_belo(dict(base), repo)
    assert normal.redirect_uri == "https://api.test/oauth/belo/callback" and not normal.oauth_manual
    manual = armar_conexion_belo(dict(base, BELO_REDIRECT_URI="http://127.0.0.1:8765/callback"), repo)
    assert manual.redirect_uri == "http://127.0.0.1:8765/callback" and manual.oauth_manual
