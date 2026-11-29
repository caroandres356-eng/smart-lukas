# canales/

Canales por donde la persona habla con el copiloto. Hoy: Telegram.

| Archivo | Qué hace |
|---|---|
| `__init__.py` | Paquete. |
| `telegram_bot.py` | `BotLukas(repo, crear_herramientas, llm, url_conectar=None)`: handlers async `start`, `conectar`, `lectura` (`/saldo` `/libre` `/cobros` `/metas` `/reglas`), `reporte` (`/reporte <mes> excel\|word` envía el archivo), `avisos` (`/avisos on\|off`, guardado en bitácora), `texto` (texto libre → `Agente`), `voz` (aún no soportada), `boton` (registra una decisión local; no aprueba pagos en Belo ni mueve dinero). Las respuestas identifican datos simulados. También `teclado_aprobacion(ref)`, `crear_aplicacion(token, bot)` y `ejecutar(app)` (polling o webhook según `TELEGRAM_MODO`). |

- **Uso:** `app = crear_aplicacion(token, BotLukas(repo, fabrica_herramientas, crear_cliente())); ejecutar(app)`
- **Depende de:** `agente/`, `almacen/`, `python-telegram-bot`. **La usa:** futuro `servidor/` y arranque local.
- **Tests:** `tests/test_telegram_bot.py` (objetos falsos de Telegram, sin red).
- **Estado:** handlers probados con fakes; falta probar con un token real (`TELEGRAM_BOT_TOKEN`) y el link OAuth de `/conectar` (inyectado vía `url_conectar`). Notas de voz: pendiente. La autorización real es de solo lectura y la completa una persona.
