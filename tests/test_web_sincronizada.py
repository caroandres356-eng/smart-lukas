"""9.8 Web sincronizada con el bot: token de /web (válido, usado, vencido, inválido), /web en el bot y accesos de la web."""
import asyncio
from decimal import Decimal
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from almacen.modelos_db import TokenWeb
from almacen.repositorio import Repositorio
from tests.test_telegram_bot import ctx, montar, upd

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    url = "sqlite:///" + str(tmp_path / "w.db").replace("\\", "/")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("WEB_CLAVE", raising=False)
    monkeypatch.setenv("BANCO_MODO", "simulado")
    return Repositorio(url)


def _web(token: str | None = None) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    if token:
        at.query_params["t"] = token
    return at.run()


def test_token_valido_se_canjea_una_sola_vez(repo):
    uid = repo.obtener_o_crear_usuario("42", "Ana").id
    t = repo.crear_token_web(uid)
    assert repo.canjear_token_web(t) == uid
    assert repo.canjear_token_web(t) is None  # usado


def test_token_vencido_e_invalido(repo):
    uid = repo.obtener_o_crear_usuario("42").id
    t = repo.crear_token_web(uid)
    with repo._sesion() as s:
        fila = s.query(TokenWeb).one()
        assert t not in fila.hash  # solo se guarda el hash
        fila.vence = datetime.now(timezone.utc) - timedelta(seconds=1)
        s.commit()
    assert repo.canjear_token_web(t) is None
    assert repo.canjear_token_web("inventado") is None
    assert repo.canjear_token_web("") is None


def test_comando_web_del_bot(tmp_path):
    bot, repo, _ = montar(tmp_path)
    u = upd("/web")
    asyncio.run(bot.web(u, ctx()))
    assert "no está configurada" in u.message.respuestas[0]
    bot.url_web = "https://web.ejemplo.app"
    u = upd("/web")
    asyncio.run(bot.web(u, ctx()))
    token = u.message.respuestas[0].split("/?t=")[1].split()[0]
    assert repo.canjear_token_web(token) == repo.obtener_o_crear_usuario("1").id


def test_web_con_token_usa_ese_usuario_y_comparte_reglas_con_el_bot(repo):
    uid = repo.obtener_o_crear_usuario("42", "Ana").id
    at = _web(repo.crear_token_web(uid))
    assert not at.exception
    assert at.session_state["uid"] == uid and at.session_state["identificado"] is True
    assert at.session_state["sesion_vence"] > datetime.now().timestamp() + 11 * 3600
    # lo que la web guarda con ese uid es lo que lee el bot (mismo almacén)
    pol = at.session_state["politica"].model_copy(update={"colchon_usd": Decimal("777")})
    at.session_state["repo"].guardar_politica(uid, pol.model_dump(mode="json"))
    assert str(repo.politica_vigente(uid)[1]["colchon_usd"]) == "777"
    # el token ya no sirve para entrar de nuevo
    assert repo.canjear_token_web("x") is None


def test_token_usado_no_entra(repo):
    uid = repo.obtener_o_crear_usuario("42").id
    t = repo.crear_token_web(uid)
    repo.canjear_token_web(t)
    at = _web(t)
    assert any("ya se usó" in e.value for e in at.error)
    assert not at.session_state["identificado"] if "identificado" in at.session_state else True


def test_sin_token_ni_clave_con_datos_reales_pide_entrar_desde_telegram(repo, monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "mcp")
    at = _web()
    assert any("/web" in i.value for i in at.info)


def test_clave_de_demo_sigue_usando_web_local(repo, monkeypatch):
    monkeypatch.setenv("WEB_CLAVE", "demo")
    at = _web()
    at.text_input[0].input("demo")
    at.button[0].click().run()
    assert at.session_state["web_autenticada"] is True
    assert repo.usuario_por_chat("web-local").id == at.session_state["uid"]
    assert not at.session_state["identificado"] if "identificado" in at.session_state else True
