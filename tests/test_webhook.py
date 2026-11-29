"""Webhook de Telegram sobre FastAPI (sin red: aplicación y bot falsos)."""
from types import SimpleNamespace

from fastapi.testclient import TestClient

from almacen.repositorio import Repositorio
from servidor.app import crear_app
from servidor.webhook import armar_webhook, cablear_desde_entorno

CAB = {"X-Telegram-Bot-Api-Secret-Token": "sec"}


def _repo(tmp_path):
    return Repositorio(f"sqlite:///{tmp_path / 'w.db'}", None)


def test_registra_procesa_y_cierra(tmp_path):
    llamadas = []

    class Bot:
        async def set_webhook(self, url, secret_token):
            llamadas.append(("set", url, secret_token))

    class Aplicacion:
        bot = Bot()

        async def initialize(self):
            llamadas.append("init")

        async def process_update(self, u):
            llamadas.append(("upd", u))

        async def shutdown(self):
            llamadas.append("fin")

    proc, arrancar, cerrar = armar_webhook(Aplicacion(), "https://x.test/", "sec", lambda d, b: d)
    app = crear_app(_repo(tmp_path), procesar_update=proc, secreto_webhook="sec",
                    al_arrancar=arrancar, al_cerrar=cerrar)
    with TestClient(app) as c:
        assert c.post("/telegram/webhook", json={"u": 1}).status_code == 403
        assert c.post("/telegram/webhook", json={"u": 1}, headers=CAB).status_code == 200
    assert llamadas == ["init", ("set", "https://x.test/telegram/webhook", "sec"), ("upd", {"u": 1}), "fin"]


def test_sin_bot_503(tmp_path):
    with TestClient(crear_app(_repo(tmp_path), secreto_webhook="sec")) as c:
        assert c.post("/telegram/webhook", json={}, headers=CAB).status_code == 503


def test_fallo_al_registrar_no_tumba(tmp_path):
    class Bot:
        async def set_webhook(self, **k):
            raise RuntimeError("red")

    class Aplicacion:
        bot = Bot()

        async def initialize(self):
            pass

        async def shutdown(self):
            pass

    _, arrancar, cerrar = armar_webhook(Aplicacion(), "https://x.test", "s", lambda d, b: d)
    with TestClient(crear_app(_repo(tmp_path), al_arrancar=arrancar, al_cerrar=cerrar)) as c:
        assert c.get("/salud").status_code == 200


def test_cablear_desde_entorno(tmp_path):
    conexion = SimpleNamespace(oauth_activo=False, public_base_url="https://x.test",
                               crear_herramientas=lambda uid: None)
    repo = _repo(tmp_path)
    assert cablear_desde_entorno({"TELEGRAM_MODO": "polling", "TELEGRAM_BOT_TOKEN": "1:A"}, repo, conexion, None) == {}
    assert cablear_desde_entorno({"TELEGRAM_MODO": "webhook"}, repo, conexion, None) == {}
    # Sin secreto el webhook quedaría abierto a updates falsos: no se cablea el bot.
    assert cablear_desde_entorno({"TELEGRAM_MODO": "webhook", "TELEGRAM_BOT_TOKEN": "1:A"},
                                 repo, conexion, None) == {}
    extra = cablear_desde_entorno({"TELEGRAM_MODO": "webhook", "TELEGRAM_BOT_TOKEN": "1:A",
                                   "TELEGRAM_WEBHOOK_SECRETO": "s"}, repo, conexion, None)
    assert set(extra) == {"procesar_update", "al_arrancar", "al_cerrar"}
