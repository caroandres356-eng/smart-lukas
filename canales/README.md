# canales/

Canales por donde la persona habla con el copiloto. Hoy: Telegram.

| Archivo | Qué hace |
|---|---|
| `__init__.py` | Paquete. |
| `telegram_bot.py` | `BotLukas(repo, crear_herramientas, llm, url_conectar=None, url_web='')`: handlers async para comandos de lectura, `/web` (link `WEB_PUBLIC_URL/?t=<token>` de un solo uso, 10 min), `/cobrar <activo> [red]` (dirección de depósito con aviso de verificar la red), reportes, avisos, texto y callbacks. `/start` muestra menú persistente de botones de navegación. `teclado_cambio(id)` (Confirmar/Cancelar un cambio de reglas; vence a los 10 min; lo aplica el botón, no la IA). `teclado_aprobacion(ref)` registra decisiones locales; no aprueba pagos ni mueve dinero en Belo. Webhook aún no está integrado; `ejecutar(app)` exige polling. |
| `enviador.py` | `crear_enviador(token) -> enviar(chat_id, texto) -> bool`: envía por la API HTTP de Telegram (`sendMessage`) desde el servidor (avisos diarios y "cuenta conectada"). Nunca lanza ni registra el token; ignora perfiles locales como `web-local` (`es_chat_telegram`). |

- **Uso:** `app = crear_aplicacion(token, BotLukas(repo, fabrica_herramientas, crear_cliente())); ejecutar(app)`; el despliegue usa `python scripts/arrancar.py`.
- **Depende de:** `agente/`, `almacen/`, `python-telegram-bot`. **La usa:** futuro `servidor/` y arranque local.
- **Tests:** `tests/test_telegram_bot.py`, `tests/test_cambios_pendientes.py` (objetos falsos de Telegram, sin red).
- **Estado:** handlers, menú, reportes y callbacks probados con fakes. La prueba en vivo requiere `TELEGRAM_BOT_TOKEN` y consentimiento humano en OAuth. Notas de voz: pendiente.
