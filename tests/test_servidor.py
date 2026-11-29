"""Tests del servidor FastAPI con TestClient (sin red)."""
from datetime import date, datetime, timedelta
from threading import Event
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from almacen.repositorio import crear_repositorio
from servidor import tareas
from servidor.app import crear_app


class Herr:
    def __init__(self, cobros):
        self.cobros = cobros

    def ejecutar(self, nombre, args=None):
        return {"ok": True, "cobros": self.cobros}


def _repo(tmp_path):
    return crear_repositorio(f"sqlite:///{tmp_path / 't.db'}", "a" * 43 + "=")


def test_salud(tmp_path):
    assert TestClient(crear_app(_repo(tmp_path))).get("/salud").json() == {"ok": True}


def test_webhook_secreto_y_proceso(tmp_path):
    recibidos = []
    c = TestClient(crear_app(_repo(tmp_path), procesar_update=recibidos.append, secreto_webhook="s"))
    assert c.post("/telegram/webhook", json={"a": 1}).status_code == 403
    r = c.post("/telegram/webhook", json={"a": 1}, headers={"X-Telegram-Bot-Api-Secret-Token": "s"})
    assert r.status_code == 200 and recibidos == [{"a": 1}]


def test_webhook_sin_bot(tmp_path):
    assert TestClient(crear_app(_repo(tmp_path))).post("/telegram/webhook", json={}).status_code == 503


def test_oauth_flujo_completo(tmp_path):
    repo = _repo(tmp_path)
    u = repo.obtener_o_crear_usuario("42", "Ana")
    enviados = []
    app = crear_app(repo, url_autorizacion=lambda s: f"https://auth.ejemplo/x?state={s}",
                    intercambiar_codigo=lambda code: "tok-" + code, enviar=lambda c, t: enviados.append((c, t)))
    c = TestClient(app)
    r = c.get("/oauth/belo/inicio?chat_id=42", follow_redirects=False)
    assert r.status_code == 302
    state = r.headers["location"].split("state=")[1]
    assert c.get(f"/oauth/belo/callback?state={state}&code=abc").status_code == 200
    assert repo.leer_token(u.id) == "tok-abc" and enviados[0][0] == "42"
    assert c.get(f"/oauth/belo/callback?state={state}&code=abc").status_code == 400  # state de un solo uso


def test_oauth_callback_delega_al_cliente_mcp(tmp_path):
    repo = _repo(tmp_path)
    repo.obtener_o_crear_usuario("42", "Ana")
    completadas = []

    async def iniciar(uid, state):
        assert uid > 0
        return f"https://auth.ejemplo/authorize?state={state}"

    async def completar(state, code, error, issuer):
        completadas.append((state, code, error, issuer))
        return ["belo_get_balances"]

    c = TestClient(crear_app(repo, iniciar_oauth=iniciar, completar_oauth=completar))
    inicio = c.get("/oauth/belo/inicio?chat_id=42", follow_redirects=False)
    assert inicio.status_code == 302
    state = inicio.headers["location"].split("state=")[1]
    respuesta = c.get(f"/oauth/belo/callback?state={state}&code=abc")
    assert respuesta.status_code == 200
    assert completadas == [(state, "abc", "", "")]


def test_oauth_errores(tmp_path):
    repo = _repo(tmp_path)
    assert TestClient(crear_app(repo)).get("/oauth/belo/inicio?chat_id=1").status_code == 503
    c = TestClient(crear_app(repo, url_autorizacion=lambda s: "x"))
    assert c.get("/oauth/belo/inicio?chat_id=1").status_code == 404
    assert c.get("/oauth/belo/callback?state=no&code=x").status_code == 400


def test_oauth_estado_vencido(tmp_path):
    repo = _repo(tmp_path)
    repo.obtener_o_crear_usuario("1")
    t = [0.0]
    c = TestClient(crear_app(repo, url_autorizacion=lambda s: f"https://a/?state={s}",
                             intercambiar_codigo=lambda x: "t", reloj=lambda: t[0]))
    state = c.get("/oauth/belo/inicio?chat_id=1", follow_redirects=False).headers["location"].split("state=")[1]
    t[0] = 10_000
    assert c.get(f"/oauth/belo/callback?state={state}&code=x").status_code == 400


def test_avisos_sin_repetir_y_respeta_apagado(tmp_path):
    repo = _repo(tmp_path)
    repo.obtener_o_crear_usuario("7")
    herr = Herr([{"cobro_id": "1", "cliente": "Acme", "estado": "vencido", "pendiente": "100",
                  "esperado": "100", "recibido": "0"}])
    out = []
    assert tareas.enviar_avisos(repo, lambda uid: herr, lambda c, t: out.append(c), lambda uid: False) == 0
    assert tareas.enviar_avisos(repo, lambda uid: herr, lambda c, t: out.append(c)) == 1
    assert tareas.enviar_avisos(repo, lambda uid: herr, lambda c, t: out.append(c)) == 0
    assert out == ["7"]


def test_conciliar_marca_cobrados(tmp_path):
    repo = _repo(tmp_path)
    u = repo.obtener_o_crear_usuario("8")
    cid = repo.crear_cobro(u.id, "Acme", "10", "USDC", date(2026, 1, 1))
    herr = Herr([{"cobro_id": str(cid), "estado": "total"}])
    assert tareas.conciliar_cobros(repo, lambda uid: herr) == {u.id: 1}


def test_tareas_programadas_expuestas(tmp_path):
    app = crear_app(_repo(tmp_path))
    assert callable(app.state.tarea_avisos) and callable(app.state.tarea_conciliacion)


def test_scheduler_registra_jobs_diarios_y_ejecuta_jobs(tmp_path):
    repo = _repo(tmp_path)
    usuario = repo.obtener_o_crear_usuario("9")
    total = repo.crear_cobro(usuario.id, "Acme", "10", "USDC", date(2026, 1, 1))
    vencido = repo.crear_cobro(usuario.id, "Beta", "20", "USDC", date(2026, 1, 2))
    herramienta_llamada, aviso_enviado = Event(), Event()

    class Herramientas:
        def ejecutar(self, _nombre, _args=None):
            herramienta_llamada.set()
            return {"ok": True, "cobros": [
                {"cobro_id": str(total), "estado": "total"},
                {"cobro_id": str(vencido), "estado": "vencido", "cliente": "Beta",
                 "pendiente": "20", "esperado": "20", "recibido": "0"},
            ]}

    app = crear_app(
        repo,
        crear_herramientas=lambda _uid: Herramientas(),
        enviar=lambda _chat, _texto: aviso_enviado.set(),
        programar=True,
        hora_avisos=9,
    )
    scheduler = app.state.scheduler
    assert scheduler.get_job("conciliacion").trigger.timezone.key == "America/Bogota"
    assert scheduler.get_job("avisos").trigger.timezone.key == "America/Bogota"
    proxima = datetime.now(ZoneInfo("America/Bogota")) + timedelta(milliseconds=200)
    scheduler.modify_job("conciliacion", next_run_time=proxima)
    scheduler.modify_job("avisos", next_run_time=proxima)
    with TestClient(app):
        assert herramienta_llamada.wait(3)
        assert aviso_enviado.wait(3)
    assert repo.listar_cobros(usuario.id, "cobrado")[0].id == total
    assert not scheduler.running


def _app_tareas(tmp_path, secreto="t"):
    repo = _repo(tmp_path)
    u = repo.obtener_o_crear_usuario("11")
    cid = repo.crear_cobro(u.id, "Acme", "10", "USDC", date(2026, 1, 1))
    herr = Herr([{"cobro_id": str(cid), "estado": "total", "cliente": "Acme", "pendiente": "0",
                  "esperado": "10", "recibido": "10"}])
    return TestClient(crear_app(repo, crear_herramientas=lambda uid: herr, enviar=lambda c, t: None,
                                tareas_secreto=secreto))


def test_tareas_secreto_y_conteos(tmp_path):
    c = _app_tareas(tmp_path)
    assert c.post("/tareas/conciliar").status_code == 403
    assert c.post("/tareas/avisos", headers={"X-Tareas-Secreto": "x"}).status_code == 403
    r = c.post("/tareas/conciliar", headers={"X-Tareas-Secreto": "t"})
    assert r.status_code == 200 and r.json() == {"ok": True, "usuarios": 1, "cobros_marcados": 1}
    r = c.post("/tareas/avisos", headers={"X-Tareas-Secreto": "t"})
    assert r.status_code == 200 and r.json()["ok"] and "avisos_enviados" in r.json()


def test_tareas_sin_secreto_configurado(tmp_path):
    c = TestClient(crear_app(_repo(tmp_path)))
    assert c.post("/tareas/conciliar", headers={"X-Tareas-Secreto": "t"}).status_code == 503
