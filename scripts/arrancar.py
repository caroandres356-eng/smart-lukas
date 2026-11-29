"""Arranque con un solo comando: valida el ``.env`` y levanta servidor (avisos + OAuth) y bot (polling).

Uso: ``python scripts/arrancar.py`` (``--validar`` solo revisa el ``.env``). Nunca imprime valores, solo nombres.
Con ``.env`` vacío todo corre en simulado y el bot simplemente no arranca (falta el token).
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path
from urllib.parse import urlencode

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

MODOS_BANCO = {"fakes", "simulado", "api", "mcp"}
PROVEEDORES_LLM = {"gemini", "groq", "deepseek", "anthropic", "ninguno"}


def validar_env(env: dict) -> tuple[list[str], list[str]]:
    """Devuelve ``(errores, avisos)``. Solo nombres de variables, jamás sus valores."""
    errores: list[str] = []
    avisos: list[str] = []

    def g(k: str) -> str:
        return (env.get(k) or "").strip()

    modo = (g("BANCO_MODO") or "simulado").lower()
    if modo not in MODOS_BANCO:
        errores.append(f"BANCO_MODO no es válido (usa: {', '.join(sorted(MODOS_BANCO))}).")
    if modo == "mcp":
        if not g("BELO_OAUTH_CLIENT_ID"):
            errores.append("Falta BELO_OAUTH_CLIENT_ID (necesario con BANCO_MODO=mcp).")
        if not g("CIFRADO_LLAVE"):
            errores.append("Falta CIFRADO_LLAVE (necesaria para guardar tokens de Belo cifrados).")
        if not g("PUBLIC_BASE_URL"):
            errores.append("Falta PUBLIC_BASE_URL (necesaria para el callback OAuth de Belo).")
    if modo == "api" and not (g("BELO_API_URL") and g("BELO_API_KEY")):
        errores.append("Faltan BELO_API_URL y/o BELO_API_KEY (necesarios con BANCO_MODO=api).")

    llm = (g("LLM_PROVEEDOR") or "ninguno").lower()
    if llm not in PROVEEDORES_LLM:
        errores.append(f"LLM_PROVEEDOR no es válido (usa: {', '.join(sorted(PROVEEDORES_LLM))}).")
    elif llm != "ninguno" and not g("LLM_API_KEY"):
        errores.append("Falta LLM_API_KEY (LLM_PROVEEDOR pide una llave).")
    if llm == "anthropic" and not g("LLM_MODELO"):
        errores.append("Falta LLM_MODELO (Anthropic requiere el identificador de un modelo habilitado).")

    if (g("TELEGRAM_MODO") or "polling").lower() == "webhook" and not g("PUBLIC_BASE_URL"):
        errores.append("Falta PUBLIC_BASE_URL (necesaria con TELEGRAM_MODO=webhook).")

    if not g("TELEGRAM_BOT_TOKEN"):
        avisos.append("TELEGRAM_BOT_TOKEN vacío: el bot no arranca (solo servidor).")
    if not g("CIFRADO_LLAVE") and modo != "mcp":
        avisos.append("CIFRADO_LLAVE vacía: los tokens de Belo no se podrán guardar cifrados.")
    if llm == "ninguno":
        avisos.append("LLM_PROVEEDOR=ninguno: el bot responde solo con comandos, sin lenguaje libre.")
    if modo in {"fakes", "simulado"}:
        avisos.append(f"BANCO_MODO={modo}: datos simulados, no se mueve dinero real.")
    return errores, avisos


def cargar_dotenv(ruta: Path) -> dict:
    """Lee un ``.env`` simple (CLAVE=valor). Si no existe devuelve un diccionario vacío."""
    datos: dict[str, str] = {}
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                datos[k.strip()] = v.strip().strip('"').strip("'")
    return datos


def main(argv: list[str] | None = None) -> int:
    import os
    argv = sys.argv[1:] if argv is None else argv
    for k, v in cargar_dotenv(RAIZ / ".env").items():
        os.environ.setdefault(k, v)
    env = dict(os.environ)
    errores, avisos = validar_env(env)
    for a in avisos:
        print(f"AVISO: {a}")
    for e in errores:
        print(f"ERROR: {e}")
    if errores:
        print("Corrige el .env (ver docs/como-conectar.md) y vuelve a intentar.")
        return 1
    if "--validar" in argv:
        print("OK: el .env es válido.")
        return 0

    import uvicorn

    from agente.herramientas import Contexto, Herramientas
    from agente.llm import crear_cliente
    from almacen.repositorio import Repositorio
    from banco.fabrica import obtener_banco, obtener_banco_mcp_usuario
    from banco.mcp_cliente import FlujoOAuthMcp
    from canales.telegram_bot import BotLukas, crear_aplicacion, ejecutar
    from servidor.app import crear_app

    repo = Repositorio(env.get("DATABASE_URL") or None, env.get("CIFRADO_LLAVE") or None)
    modo_banco = (env.get("BANCO_MODO") or "simulado").strip().lower()
    public_base_url = (env.get("PUBLIC_BASE_URL") or "").rstrip("/")
    flujo_oauth = None
    iniciar_oauth = completar_oauth = None
    redirect_uri = ""
    if modo_banco == "mcp":
        redirect_uri = public_base_url + "/oauth/belo/callback"
        flujo_oauth = FlujoOAuthMcp(
            repo, env.get("BELO_MCP_URL") or "https://b2b.belo.app/mcp",
            env["BELO_OAUTH_CLIENT_ID"].strip(),
        )

        async def iniciar_oauth(usuario_id: int, state: str) -> str:
            return await flujo_oauth.iniciar(usuario_id, state, redirect_uri)

        async def completar_oauth(state: str, code: str, error: str, issuer: str) -> list[str]:
            return await flujo_oauth.completar(state, code, error, issuer)

        banco = None
    else:
        banco = obtener_banco()

    def crear_herramientas(uid: int) -> Herramientas:
        banco_usuario = (
            obtener_banco_mcp_usuario(
                repo, uid, client_id=env["BELO_OAUTH_CLIENT_ID"].strip(), redirect_uri=redirect_uri
            )
            if modo_banco == "mcp"
            else banco
        )
        return Herramientas(Contexto(
            repo=repo, usuario_id=uid, banco=banco_usuario,
            fuente_datos="belo" if modo_banco == "mcp" else "simulado",
        ))

    def url_conectar(usuario_id: int) -> str | None:
        if flujo_oauth is None:
            return None
        usuario = next((u for u in repo.listar_usuarios() if u.id == usuario_id), None)
        if usuario is None:
            return None
        return f"{public_base_url}/oauth/belo/inicio?{urlencode({'chat_id': usuario.chat_id})}"

    app = crear_app(repo, crear_herramientas=crear_herramientas,
                    secreto_webhook=env.get("TELEGRAM_WEBHOOK_SECRETO") or None,
                    iniciar_oauth=iniciar_oauth, completar_oauth=completar_oauth,
                    programar=True, hora_avisos=int(env.get("HORA_AVISOS") or 9))
    puerto = int(env.get("PORT") or 8080)
    servidor = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=puerto, log_level="info"))
    hilo = threading.Thread(target=servidor.run, daemon=True)
    hilo.start()
    print(f"Servidor en el puerto {puerto} (avisos diarios y OAuth activos).")

    token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not token:
        print("Sin token de Telegram: solo corre el servidor. Ctrl+C para salir.")
        try:
            hilo.join()
        except KeyboardInterrupt:
            servidor.should_exit = True
        return 0

    bot = BotLukas(
        repo, crear_herramientas, crear_cliente(env),
        url_conectar=url_conectar if flujo_oauth is not None else None,
    )
    ejecutar(crear_aplicacion(token, bot), env)
    servidor.should_exit = True
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
