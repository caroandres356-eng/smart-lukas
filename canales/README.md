# canales/

Canales por donde la persona habla con el copiloto. Hoy: Telegram.

| Archivo | Qué hace |
|---|---|
| `__init__.py` | Paquete. |
| `telegram_bot.py` | `BotLukas(repo, crear_herramientas, llm, url_conectar=None)`: handlers async para comandos de lectura, reportes, avisos, texto y callbacks. `/start` muestra menú persistente de botones de navegación. `teclado_aprobacion(ref)` registra decisiones locales; no aprueba pagos ni mueve dinero en Belo. Webhook aún no está integrado; `ejecutar(app)` exige polling. |

- **Uso:** `app = crear_aplicacion(token, BotLukas(repo, fabrica_herramientas, crear_cliente())); ejecutar(app)`; el despliegue usa `python scripts/arrancar.py`.
- **Depende de:** `agente/`, `almacen/`, `python-telegram-bot`. **La usa:** futuro `servidor/` y arranque local.
- **Tests:** `tests/test_telegram_bot.py` (objetos falsos de Telegram, sin red).
- **Estado:** handlers, menú, reportes y callbacks probados con fakes. La prueba en vivo requiere `TELEGRAM_BOT_TOKEN` y consentimiento humano en OAuth. Notas de voz: pendiente.
