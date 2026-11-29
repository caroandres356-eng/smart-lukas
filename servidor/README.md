# servidor/

FastAPI sirve salud y OAuth de Belo; el proceso integrado arranca además el bot de Telegram por polling y APScheduler.

| Archivo | Qué hace |
|---|---|
| `__init__.py` | Paquete. |
| `app.py` | `crear_app(repo, procesar_update=, url_autorizacion=, intercambiar_codigo=, enviar=, crear_herramientas=, secreto_webhook=, programar=)`. Rutas: `GET /salud`, `POST /telegram/webhook` (secreto opcional), `GET /oauth/belo/inicio?chat_id=` (state de un solo uso, 10 min), `GET /oauth/belo/callback` (guarda el token cifrado y avisa por Telegram). `POST /tareas/conciliar` y `POST /tareas/avisos` (Cloud Scheduler) exigen `X-Tareas-Secreto` == `TAREAS_SECRETO` (403 si falta/no coincide, 503 si no hay secreto) y devuelven conteos. Con `programar=True` usa APScheduler (`PROGRAMAR_TAREAS=false` lo apaga): conciliación y avisos diarios. |
| `conectar.py` | `armar_conexion_belo(env, repo)` -> `ConexionBelo`: único punto de cableado; cada `Contexto` recibe `direcciones` (`belo_get_deposit_addresses`, lectura), `redes` (`belo_get_transfer_networks`) y `conocidos` (`belo_list_contacts`) con caché de 2 min por usuario (simulado: desde `BeloSimulado`; si Belo falla, vacíos). Con `BANCO_MODO=mcp`, DCR registra un cliente público con `<PUBLIC_BASE_URL>/oauth/belo/callback`; su metadata persiste fuera del repo en `BELO_OAUTH_CLIENTE_RUTA` o `~/.smart-lukas/oauth_cliente.json`. |
| `webhook.py` | `armar_webhook(aplicacion, url_base, secreto)` -> `(procesar_update, al_arrancar, al_cerrar)` y `cablear_desde_entorno(env, repo, conexion, llm)`: con `TELEGRAM_MODO=webhook` + token, el bot de python-telegram-bot (sin polling) atiende `POST /telegram/webhook` y al arrancar registra `PUBLIC_BASE_URL/telegram/webhook` con el secreto (un fallo solo avisa). |
| `tareas.py` | `conciliar_cobros(repo, crear_herramientas)` (marca cobrados los pagados) y `enviar_avisos(repo, crear_herramientas, enviar, avisos_activos)` (cobros vencidos/parciales, compromisos y dinero quieto vía `motor/avisos` con tope semanal, presupuesto; sin repetir; salta perfiles locales y no cuenta envíos rechazados) y `avisos_activos(repo, uid)` (último `/avisos on|off`; otros eventos no la cambian). `arrancar.py` y `principal.py` cablean `enviar` con `canales/enviador.py` cuando hay `TELEGRAM_BOT_TOKEN`. |
| `ejecutor.py` | `Ejecutor(banco, repo, usuario_id=, intentos=, espera_s=, dormir=).ejecutar(op, destino=None)`: preview → confirm → consulta estado con reintentos → bitácora. Respeta `BELO_ESCRITURA_HABILITADA`; idempotente por `operacion.id`; tras timeout solo consulta estado. Si la persona aún no aprueba en Belo devuelve `ok=False` (pendiente), sin mover dinero. |
| `aprobacion.py` | `guardar_operacion`, `aprobar_operacion`, `rechazar_operacion`: guarda la operación preparada y la ejecuta con `Ejecutor` solo al aprobar (botón de Telegram); sin repetir. |

- **Uso:** `python scripts/arrancar.py` inicia FastAPI, el bot por polling y los jobs. `principal.py` permite construir FastAPI aparte para pruebas.
- **Depende de:** `almacen/`, `fastapi`, `apscheduler`, `python-telegram-bot`. **La usa:** arranque de despliegue.
- **Tests:** `tests/test_servidor.py`, `tests/test_webhook.py`, `tests/test_ejecutor.py` (TestClient, sin red).
- **Estado:** probado con fakes; los jobs diarios usan `America/Bogota`. Polling (local) y webhook (Cloud Run) integrados; webhook probado solo con fakes. El flujo DCR es automático si `BELO_OAUTH_CLIENT_ID` queda vacío; falta probar consentimiento y lectura real desde la app.

- `principal.py`: `crear_desde_entorno(env)` arma FastAPI y cablea OAuth; no arranca el bot. El comando de producción es `scripts/arrancar.py`. Tests: `tests/test_despliegue.py`, `tests/test_conectar.py`.
