# servidor/

Servidor FastAPI: recibe el webhook de Telegram, hace el OAuth de Belo y corre las tareas diarias.

| Archivo | Qué hace |
|---|---|
| `__init__.py` | Paquete. |
| `app.py` | `crear_app(repo, procesar_update=, url_autorizacion=, intercambiar_codigo=, enviar=, crear_herramientas=, secreto_webhook=, programar=)`. Rutas: `GET /salud`, `POST /telegram/webhook` (secreto opcional), `GET /oauth/belo/inicio?chat_id=` (state de un solo uso, 10 min), `GET /oauth/belo/callback` (guarda el token cifrado y avisa por Telegram). Con `programar=True` usa APScheduler: conciliación y avisos diarios. |
| `tareas.py` | `conciliar_cobros(repo, crear_herramientas)` (marca cobrados los pagados) y `enviar_avisos(repo, crear_herramientas, enviar, avisos_activos)` (cobros vencidos/parciales, sin repetir). |
| `ejecutor.py` | `Ejecutor(banco, repo, usuario_id=, intentos=, espera_s=, dormir=).ejecutar(op, destino=None)`: preview → confirm → consulta estado con reintentos → bitácora. Respeta `BELO_ESCRITURA_HABILITADA`; idempotente por `operacion.id`; tras timeout solo consulta estado. Si la persona aún no aprueba en Belo devuelve `ok=False` (pendiente), sin mover dinero. |

- **Uso:** `app = crear_app(repo, procesar_update=..., programar=True)`; `uvicorn` lo sirve.
- **Depende de:** `almacen/`, `fastapi`, `apscheduler`. **La usa:** arranque de despliegue.
- **Tests:** `tests/test_servidor.py`, `tests/test_ejecutor.py` (TestClient, sin red).
- **Estado:** probado con fakes. El callback cancela estados rechazados o vencidos y el token MCP queda limitado a lectura. Pendiente (humano): client ID OAuth, `PUBLIC_BASE_URL` y probar `/conectar` con la cuenta de Belo; no se han consultado datos reales.

- `principal.py`: entrada de producción (`uvicorn servidor.principal:app`); `crear_desde_entorno(env)` arma la app con `DATABASE_URL`/`CIFRADO_LLAVE`. Test: `tests/test_despliegue.py`.
