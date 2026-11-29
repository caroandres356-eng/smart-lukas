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

MODOS_BANCO = {"fakes", "simulado", "mcp"}
PROVEEDORES_LLM = {"gemini", "groq", "deepseek", "anthropic", "ninguno"}


def validar_env(env: dict) -> tuple[list[str], list[str]]:
    """Devuelve ``(errores, avisos)``. Solo nombres de variables, jamás sus valores."""
    errores: list[str] = []
    avisos: list[str] = []

    def g(k: str) -> str:
        return (env.get(k) or "").strip()

    modo = (g("BANCO_MODO") or "simulado").lower()
    if modo == "api":
        errores.append("BANCO_MODO=api no se usa en Smart Lukas; conecta exclusivamente por MCP con BANCO_MODO=mcp.")
    elif modo not in MODOS_BANCO:
        errores.append(f"BANCO_MODO no es válido (usa: {', '.join(sorted(MODOS_BANCO))}).")
    if modo == "mcp":
        if not g("CIFRADO_LLAVE"):
            errores.append("Falta CIFRADO_LLAVE (necesaria para guardar tokens de Belo cifrados).")
        if not g("PUBLIC_BASE_URL"):
            errores.append("Falta PUBLIC_BASE_URL (necesaria para el callback OAuth de Belo).")
        if g("BELO_OAUTH_CLIENT_ID"):
            avisos.append(
                "BELO_OAUTH_CLIENT_ID definido: úsalo solo si ese cliente fue registrado con este "
                "mismo redirect (<PUBLIC_BASE_URL>/oauth/belo/callback); el de VS Code no sirve. "
                "Déjalo vacío para registro automático (DCR) en el primer /conectar.")
        else:
            avisos.append(
                "BELO_OAUTH_CLIENT_ID vacío: Smart Lukas registrará su cliente OAuth público ante "
                "Belo en el primer /conectar (DCR) y lo guardará en banco/datos/oauth_cliente.json.")
    llm = (g("LLM_PROVEEDOR") or "ninguno").lower()
    if llm not in PROVEEDORES_LLM:
        errores.append(f"LLM_PROVEEDOR no es válido (usa: {', '.join(sorted(PROVEEDORES_LLM))}).")
    elif llm != "ninguno" and not g("LLM_API_KEY"):
        errores.append("Falta LLM_API_KEY (LLM_PROVEEDOR pide una llave).")
    if llm != "ninguno" and modo in ("api", "mcp"):
        if (g("LLM_DATOS_REALES") or "").strip().lower() in ("true", "1", "si", "sí"):
            avisos.append(
                "LLM_DATOS_REALES=true: saldos y movimientos reales de Belo llegan al proveedor de IA. "
                "Con un plan gratuito pueden usarse para entrenar; para usuarios reales usa un plan que no entrene.")
        else:
            errores.append(
                "LLM_PROVEEDOR con BANCO_MODO=api|mcp requiere LLM_DATOS_REALES=true (autoriza enviar datos "
                "reales de Belo al modelo). Si no, pon LLM_PROVEEDOR=ninguno o BANCO_MODO=simulado.")
    if llm == "anthropic" and not g("LLM_MODELO"):
        errores.append("Falta LLM_MODELO (Anthropic requiere el identificador de un modelo habilitado).")

    telegram_modo = (g("TELEGRAM_MODO") or "polling").lower()
    if telegram_modo not in ("polling", "webhook"):
        errores.append("TELEGRAM_MODO debe ser polling o webhook.")
    if telegram_modo == "webhook":
        if not g("TELEGRAM_WEBHOOK_SECRETO"):
            errores.append("Falta TELEGRAM_WEBHOOK_SECRETO (obligatorio con TELEGRAM_MODO=webhook).")
        if not g("PUBLIC_BASE_URL"):
            errores.append("Falta PUBLIC_BASE_URL (el webhook se registra en <PUBLIC_BASE_URL>/telegram/webhook).")

    if not g("WEB_PUBLIC_URL"):
        avisos.append("WEB_PUBLIC_URL vacío: /web no podrá enviar el link a la web.")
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

    from agente.llm import crear_cliente_seguro as crear_cliente
    from almacen.repositorio import Repositorio
    from canales.telegram_bot import BotLukas, crear_aplicacion, ejecutar
    from servidor.app import crear_app
    from servidor.conectar import armar_conexion_belo

    repo = Repositorio(env.get("DATABASE_URL") or None, env.get("CIFRADO_LLAVE") or None)
    conexion = armar_conexion_belo(env, repo)
    public_base_url = conexion.public_base_url
    flujo_oauth = conexion if conexion.oauth_activo else None

    def url_conectar(usuario_id: int) -> str | None:
        if flujo_oauth is None:
            return None
        usuario = next((u for u in repo.listar_usuarios() if u.id == usuario_id), None)
        if usuario is None:
            return None
        return f"{public_base_url}/oauth/belo/inicio?{urlencode({'chat_id': usuario.chat_id})}"

    from canales.enviador import crear_enviador
    from servidor.tareas import avisos_activos

    token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    enviar = crear_enviador(token) if token else None  # avisos diarios y "cuenta conectada ✅"
    from servidor.webhook import cablear_desde_entorno
    extra = cablear_desde_entorno(env, repo, conexion, crear_cliente(env))
    app = crear_app(repo, crear_herramientas=conexion.crear_herramientas,
                    secreto_webhook=env.get("TELEGRAM_WEBHOOK_SECRETO") or None,
                    iniciar_oauth=conexion.iniciar_oauth, completar_oauth=conexion.completar_oauth,
                    enviar=enviar, avisos_activos=lambda uid: avisos_activos(repo, uid),
                    programar=True, hora_avisos=int(env.get("HORA_AVISOS") or 9), **extra)
    puerto = int(env.get("PORT") or 8080)
    servidor = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=puerto, log_level="info"))
    hilo = threading.Thread(target=servidor.run, daemon=True)
    hilo.start()
    print(f"Servidor en el puerto {puerto} (avisos diarios y OAuth activos).")

    if extra:  # modo webhook: Telegram llama a /telegram/webhook; no hay polling.
        print("Modo webhook: el bot recibe updates por FastAPI. Ctrl+C para salir.")
        try:
            hilo.join()
        except KeyboardInterrupt:
            servidor.should_exit = True
        return 0

    if not token:
        print("Sin token de Telegram: solo corre el servidor. Ctrl+C para salir.")
        try:
            hilo.join()
        except KeyboardInterrupt:
            servidor.should_exit = True
        return 0

    bot = BotLukas(
        repo, conexion.crear_herramientas, crear_cliente(env),
        url_conectar=url_conectar if flujo_oauth is not None else None,
        url_web=env.get("WEB_PUBLIC_URL") or "", url_base=conexion.public_base_url,
        oauth_manual=conexion.oauth_manual,
    )
    ejecutar(crear_aplicacion(token, bot), env)
    servidor.should_exit = True
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
