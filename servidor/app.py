"""Aplicación FastAPI: ``/salud``, ``/telegram/webhook``, ``/oauth/belo/inicio|callback`` y tareas diarias.

Todo se inyecta (repositorio, procesador de updates, URL de autorización, intercambio de código, envío), así
se prueba con ``TestClient`` sin red. Los tokens de Belo se guardan cifrados vía el repositorio.
"""
from __future__ import annotations

import contextlib
import inspect
import secrets
import time
from typing import Any, Callable

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from servidor import tareas

TTL_ESTADO_SEG = 600


def crear_app(repo, *, procesar_update: Callable | None = None,
              url_autorizacion: Callable[[str], str] | None = None,
              intercambiar_codigo: Callable[[str], str] | None = None,
              iniciar_oauth: Callable[[int, str], Any] | None = None,
              completar_oauth: Callable[[str, str, str, str], Any] | None = None,
              enviar: Callable[[str, str], object] | None = None,
              crear_herramientas: Callable[[int], object] | None = None,
              avisos_activos: Callable[[int], bool] = lambda uid: True,
              secreto_webhook: str | None = None, programar: bool = False,
              hora_avisos: int = 9, reloj: Callable[[], float] = time.time) -> FastAPI:
    """Arma la app. ``programar=True`` activa APScheduler (conciliación y avisos diarios)."""
    @contextlib.asynccontextmanager
    async def _vida(a: FastAPI):
        sched = getattr(a.state, "scheduler", None)
        if sched:
            sched.start()
        yield
        if sched and sched.running:
            sched.shutdown(wait=False)

    app = FastAPI(title="Smart Lukas", lifespan=_vida)
    estados: dict[str, tuple[int, float]] = {}  # state -> (usuario_id, vence)

    async def _llamar(f, *a):
        r = f(*a)
        return await r if inspect.isawaitable(r) else r

    @app.get("/salud")
    def salud() -> dict[str, Any]:
        return {"ok": True}

    @app.post("/telegram/webhook")
    async def webhook(request: Request, x_telegram_bot_api_secret_token: str | None = Header(default=None)):
        if secreto_webhook and not secrets.compare_digest(x_telegram_bot_api_secret_token or "", secreto_webhook):
            raise HTTPException(403, "Secreto inválido.")
        if procesar_update is None:
            raise HTTPException(503, "El bot no está configurado.")
        await _llamar(procesar_update, await request.json())
        return {"ok": True}

    @app.get("/oauth/belo/inicio")
    async def oauth_inicio(chat_id: str):
        if iniciar_oauth is None and url_autorizacion is None:
            raise HTTPException(503, "La conexión con Belo aún no está configurada.")
        if completar_oauth is not None and iniciar_oauth is None:
            raise HTTPException(503, "El flujo OAuth de Belo está incompleto.")
        usuario = repo.usuario_por_chat(chat_id)
        if usuario is None:
            raise HTTPException(404, "Primero escríbele /start al bot.")
        ahora = reloj()
        for k in [k for k, (_, v) in estados.items() if v < ahora]:
            del estados[k]
        state = secrets.token_urlsafe(24)
        estados[state] = (usuario.id, ahora + TTL_ESTADO_SEG)
        if iniciar_oauth is not None:
            url = await _llamar(iniciar_oauth, usuario.id, state)
        else:
            url = await _llamar(url_autorizacion, state)
        return RedirectResponse(url, status_code=302)

    @app.get("/oauth/belo/callback", response_class=HTMLResponse)
    async def oauth_callback(state: str = "", code: str = "", error: str = "", iss: str = ""):
        dato = estados.pop(state, None)
        if dato is None or dato[1] < reloj():
            raise HTTPException(400, "Enlace inválido o vencido. Pide uno nuevo con /conectar.")
        uid = dato[0]
        if error:
            if completar_oauth is not None:
                await _llamar(completar_oauth, state, "", error, iss)
            raise HTTPException(400, "Belo no autorizó la conexión.")
        if not code:
            raise HTTPException(400, "Enlace inválido o vencido. Pide uno nuevo con /conectar.")
        if completar_oauth is None and intercambiar_codigo is None:
            raise HTTPException(503, "La conexión con Belo aún no está configurada.")
        try:
            if completar_oauth is not None:
                await _llamar(completar_oauth, state, code, "", iss)
                token = None
            else:
                token = await _llamar(intercambiar_codigo, code)
        except Exception as exc:  # La respuesta HTTP no debe exponer errores OAuth ni tokens.
            repo.registrar("oauth:error", {"tipo": type(exc).__name__}, uid)
            raise HTTPException(502, "No pudimos completar la conexión con Belo.")
        if token is not None:
            repo.guardar_token(uid, token)
        repo.registrar("oauth:conectado", {}, uid)
        if enviar:
            chat = next((u.chat_id for u in repo.listar_usuarios() if u.id == uid), None)
            if chat:
                await _llamar(enviar, chat, "Listo, tu cuenta de Belo quedó conectada ✅")
        return "<h3>Cuenta conectada. Ya puedes volver a Telegram.</h3>"

    async def _avisos():
        if enviar and crear_herramientas:
            tareas.enviar_avisos(repo, crear_herramientas, enviar, avisos_activos)

    async def _conciliar():
        if crear_herramientas:
            tareas.conciliar_cobros(repo, crear_herramientas)

    app.state.tarea_avisos, app.state.tarea_conciliacion = _avisos, _conciliar

    if programar:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        sched = AsyncIOScheduler()
        sched.add_job(_conciliar, "cron", hour=max(hora_avisos - 1, 0), id="conciliacion")
        sched.add_job(_avisos, "cron", hour=hora_avisos, id="avisos")
        app.state.scheduler = sched
    return app
