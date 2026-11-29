"""Tests del conector local de OAuth (sin red: urlopen falso)."""
import io
import urllib.error

from scripts.conectar_local import crear_manejador, main, reenviar


class _Resp:
    def __init__(self, status):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_reenvia_solo_parametros_oauth():
    vistas = []

    def abrir(url, timeout):
        vistas.append(url)
        return _Resp(200)

    ok, _ = reenviar("https://api.test/", "code=C_1&state=S&iss=https%3A%2F%2Fb&otro=x", abrir)
    assert ok
    from urllib.parse import parse_qs, urlparse
    u = urlparse(vistas[0])
    assert f"{u.scheme}://{u.netloc}{u.path}" == "https://api.test/oauth/belo/callback"
    assert parse_qs(u.query) == {"state": ["S"], "code": ["C_1"], "iss": ["https://b"]}  # sin "otro"


def test_sin_codigo_no_llama_al_servidor():
    def abrir(url, timeout):
        raise AssertionError("no debía llamar")

    assert reenviar("https://api.test", "state=S", abrir)[0] is False
    assert reenviar("https://api.test", "", abrir)[0] is False


def test_error_del_servidor_se_explica():
    def abrir(url, timeout):
        raise urllib.error.HTTPError(url, 400, "Bad", {}, io.BytesIO(b"Enlace vencido"))

    ok, detalle = reenviar("https://api.test", "code=C&state=S", abrir)
    assert not ok and "400" in detalle and "vencido" in detalle


def test_main_exige_url_https():
    assert main([]) == 1
    assert main(["http://inseguro.test"]) == 1


def test_manejador_responde_pagina(monkeypatch):
    Manejador = crear_manejador("https://api.test", lambda url, timeout: _Resp(200))
    h = Manejador.__new__(Manejador)
    h.path = "/callback?code=C&state=S"
    h.wfile = io.BytesIO()
    enviados = []
    h.send_response = lambda c: enviados.append(c)
    h.send_header = lambda *a: None
    h.end_headers = lambda: None
    h.do_GET()
    assert enviados == [200] and "conectada" in h.wfile.getvalue().decode()
