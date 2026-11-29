"""Conector local: completa /conectar sin copiar y pegar la dirección de retorno de Belo.

Belo solo acepta redirects http de loopback (o https de hosts que ellos permiten). Con
``BELO_REDIRECT_URI=http://127.0.0.1:8765/callback`` en el servidor, Belo devuelve el navegador a
este programa, que reenvía ``state``/``code`` al callback del servidor y muestra el resultado.

Uso (en el mismo computador donde abres el enlace de /conectar):
    python scripts/conectar_local.py https://<url-de-smart-lukas-api>
Luego en Telegram: /conectar -> botón -> autorizar en Belo. Ctrl+C para cerrar.

Solo usa la biblioteca estándar. No guarda nada: el código de un solo uso viaja directo al servidor.
"""
from __future__ import annotations

import html
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

PUERTO = 8765
RUTA = "/callback"
PARAMETROS = ("state", "code", "error", "iss")

_PAGINA = """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Smart Lukas</title>
<style>body{{font-family:system-ui,sans-serif;background:#f4f7f6;display:flex;align-items:center;
justify-content:center;min-height:100vh;margin:0}}.c{{background:#fff;padding:32px 40px;border-radius:12px;
box-shadow:0 2px 12px rgba(0,0,0,.08);max-width:420px;text-align:center}}h1{{font-size:22px;color:{color}}}
p{{color:#444;line-height:1.5}}</style></head><body><div class="c"><h1>{titulo}</h1><p>{texto}</p></div></body></html>"""


def reenviar(api: str, consulta: str, abrir=urllib.request.urlopen) -> tuple[bool, str]:
    """Reenvía los parámetros del retorno de Belo al callback del servidor. Devuelve (ok, detalle)."""
    q = {k: v[0] for k, v in urllib.parse.parse_qs(consulta).items() if k in PARAMETROS and v}
    if "state" not in q or not ({"code", "error"} & q.keys()):
        return False, "La dirección no trae el código de Belo."
    url = f"{api.rstrip('/')}/oauth/belo/callback?{urllib.parse.urlencode(q)}"
    try:
        with abrir(url, timeout=30) as r:
            return r.status == 200, ""
    except urllib.error.HTTPError as e:
        try:
            detalle = e.read().decode("utf-8", "replace")[:200]
        except Exception:  # noqa: BLE001
            detalle = ""
        return False, f"El servidor respondió {e.code}. {detalle}"
    except (urllib.error.URLError, TimeoutError) as e:
        return False, f"No se pudo contactar al servidor ({type(e).__name__})."


def crear_manejador(api: str, abrir=urllib.request.urlopen):
    class Manejador(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 (API de http.server)
            ruta, _, consulta = self.path.partition("?")
            if ruta != RUTA:
                self.send_response(404)
                self.end_headers()
                return
            ok, detalle = reenviar(api, consulta, abrir)
            if ok:
                cuerpo = _PAGINA.format(color="#1F6F5C", titulo="Cuenta de Belo conectada",
                                        texto="Ya puedes cerrar esta pestaña y volver a Telegram.")
                print("Conexión completada. Revisa Telegram.")
            else:
                cuerpo = _PAGINA.format(color="#B54708", titulo="No se pudo conectar",
                                        texto=html.escape(detalle) + "<br>Pide un enlace nuevo con /conectar.")
                print(f"No se pudo completar: {detalle}")
            datos = cuerpo.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)

        def log_message(self, *args):  # silencia el log por petición (la URL lleva el código)
            pass

    return Manejador


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or not argv[0].startswith("https://"):
        print("Uso: python scripts/conectar_local.py https://<url-de-smart-lukas-api>")
        return 1
    servidor = HTTPServer(("127.0.0.1", PUERTO), crear_manejador(argv[0]))
    print(f"Conector listo en http://127.0.0.1:{PUERTO}{RUTA}")
    print("Ahora en Telegram: /conectar -> botón -> autoriza en Belo. Ctrl+C para cerrar.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
