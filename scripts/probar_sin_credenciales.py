"""Verificación punta a punta SIN credenciales ni red: `python scripts/probar_sin_credenciales.py`.

Recorre: importar módulos → demo → mensaje falso de Telegram → agente (LLM `ninguno`) → motor → banco
simulado → respuesta → pago preparado → solicitud en la bandeja. Imprime OK/FALLA por paso; sale con 1 si falla alguno.
"""
from __future__ import annotations

import asyncio
import importlib
import os
import pkgutil
import sys
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

CARPETAS = ["agente", "almacen", "banco", "canales", "core", "motor", "servidor",
            "web", "web.graficas", "web.analisis", "tests.auditor_rojo"]


def forzar_entorno_vacio() -> None:
    prefijos = (
        "BELO_", "TELEGRAM_", "LLM_", "IA_", "DEEPSEEK_", "GEMINI_", "OPENAI_", "GROQ_",
        "ANTHROPIC_", "CIFRADO_", "SOCRATA_", "MANDATO_",
    )
    for k in list(os.environ):
        if k == "DATABASE_URL" or k.startswith(prefijos):
            del os.environ[k]
    os.environ.update(
        BANCO_MODO="simulado",
        LLM_PROVEEDOR="ninguno",
        IA_PROVEEDOR="plantillas",
        IA_API_KEY="",
        PYTHON_DOTENV_DISABLED="1",
        DATABASE_URL="sqlite:///:memory:",
    )


def paso_importar() -> str:
    n = 0
    for carpeta in CARPETAS:
        if not (RAIZ / carpeta.replace(".", "/")).is_dir():
            continue
        pkg = importlib.import_module(carpeta)
        for m in pkgutil.iter_modules(pkg.__path__):
            importlib.import_module(f"{carpeta}.{m.name}")
            n += 1
    importlib.import_module("app")
    return f"{n} módulos y app.py importan"


def paso_demo() -> str:
    from scripts import demo
    salida = demo.correr(imprimir=lambda *_: None)
    assert salida and all(r["ok"] for _, _, r in salida), "el guion de la demo falló"
    return f"demo: {len(salida)} pasos OK"


class _Msg:
    def __init__(self, text: str) -> None:
        self.text, self.respuestas = text, []

    async def reply_text(self, t, **kw):
        self.respuestas.append(t)


def paso_telegram_agente_motor_banco() -> str:
    from agente.llm import ClienteNinguno
    from canales.telegram_bot import BotLukas
    from scripts import demo
    h, repo, _ = demo.crear_herramientas()
    bot = BotLukas(repo, lambda _uid: h, ClienteNinguno())
    upd = SimpleNamespace(effective_chat=SimpleNamespace(id=1, first_name="Laura"), message=_Msg("/saldo"))
    asyncio.run(bot.texto(upd, SimpleNamespace(args=[])))
    resp = upd.message.respuestas[0]
    assert "libre" in resp.lower() or "saldo" in resp.lower(), f"respuesta inesperada: {resp[:80]}"
    return "mensaje /saldo → agente → motor → banco simulado → respuesta"


def paso_pago_a_bandeja() -> str:
    from agente.agente import Agente
    from agente.llm import LlamadaHerramienta, RespuestaLLM
    from motor.bandeja import Bandeja
    from banco.fakes import RelojFalso
    from scripts import demo

    args = {"destinatario": "Proveedor", "direccion": demo.DIR_PROVEEDOR, "red": "TRON",
            "monto": "100", "activo": "USDT"}

    class LLMGuion:
        """LLM falso: pide preparar un pago y luego resume."""

        def __init__(self) -> None:
            self.n = 0

        def responder(self, system, mensajes, herramientas):
            self.n += 1
            if self.n == 1:
                return RespuestaLLM(llamadas=[LlamadaHerramienta("1", "preparar_pago", args)])
            return RespuestaLLM(texto="Dejé el pago listo para que lo apruebes en Belo.")

    h, _, _ = demo.crear_herramientas()
    res = h.ejecutar("preparar_pago", args)
    assert res.get("estado") == "requiere_aprobacion" and res.get("ejecutada") is False, res
    assert Agente(LLMGuion(), h).responder("Paga 100 USDT al proveedor")
    bandeja = Bandeja(RelojFalso(), vence_en_segundos=3600, max_interrupciones_dia=5)
    sol = bandeja.crear_solicitud(res["operacion"], res["motivo"])
    assert sol in bandeja.pendientes(), "la solicitud no quedó pendiente en la bandeja"
    return "pago preparado (no ejecutado) → solicitud pendiente en la bandeja"


def paso_webhook_simulado() -> str:
    from fastapi.testclient import TestClient
    from servidor.app import crear_app
    from scripts import demo
    _, repo, _ = demo.crear_herramientas()
    recibidos: list = []
    c = TestClient(crear_app(repo, procesar_update=recibidos.append, secreto_webhook="s"))
    assert c.post("/telegram/webhook", json={"update_id": 1}).status_code == 403
    r = c.post("/telegram/webhook", json={"update_id": 1}, headers={"X-Telegram-Bot-Api-Secret-Token": "s"})
    assert r.status_code == 200 and recibidos == [{"update_id": 1}], (r.status_code, recibidos)
    return "webhook simulado: rechaza sin secreto y entrega el update con secreto"


def paso_tareas_y_envio() -> str:
    from fastapi.testclient import TestClient
    from servidor.app import crear_app
    from scripts import demo
    import tempfile
    from almacen.repositorio import crear_repositorio
    from almacen.cifrado import generar_llave
    h, _, _ = demo.crear_herramientas()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:  # archivo: el servidor usa otro hilo y :memory: no se comparte
        repo = crear_repositorio(f"sqlite:///{Path(d) / 'v.db'}", llave=generar_llave())
        repo.obtener_o_crear_usuario("123456", "Laura")  # chat de Telegram falso
        return _tareas_y_envio(repo, h, TestClient, crear_app)


def _tareas_y_envio(repo, h, TestClient, crear_app) -> str:
    enviados: list = []
    c = TestClient(crear_app(repo, enviar=lambda chat, texto: enviados.append((chat, texto)),
                             crear_herramientas=lambda _uid: h, tareas_secreto="t"))
    assert c.post("/tareas/avisos").status_code == 403
    cab = {"X-Tareas-Secreto": "t"}
    assert c.post("/tareas/conciliar", headers=cab).json()["ok"] is True
    r = c.post("/tareas/avisos", headers=cab).json()
    assert r["ok"] is True and r["avisos_enviados"] == len(enviados), (r, enviados)
    return f"tareas con secreto OK; envío con Telegram falso: {len(enviados)} aviso(s), sin red"


PASOS = [("Importar módulos y pantallas", paso_importar), ("Demo del caso Laura", paso_demo),
         ("Telegram → agente → motor → banco", paso_telegram_agente_motor_banco),
         ("Pago → aprobación en bandeja", paso_pago_a_bandeja),
         ("Webhook de Telegram simulado", paso_webhook_simulado),
         ("Tareas programadas y envío falso", paso_tareas_y_envio)]


def correr(imprimir=print) -> bool:
    entorno_original = os.environ.copy()
    try:
        forzar_entorno_vacio()
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(errors="replace")
        todo_ok = True
        for nombre, fn in PASOS:
            try:
                imprimir(f"OK    {nombre}: {fn()}")
            except Exception as e:  # noqa: BLE001 - se informa y se sigue
                todo_ok = False
                imprimir(f"FALLA {nombre}: {type(e).__name__}: {e}")
        return todo_ok
    finally:
        os.environ.clear()
        os.environ.update(entorno_original)


if __name__ == "__main__":
    sys.exit(0 if correr() else 1)
