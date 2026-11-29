# Cómo conectar Smart Lukas (pasos humanos)

Todo lo demás ya funciona en simulado. Solo tú puedes hacer esto:

1. `cp .env.example .env` (nunca subas el `.env`).
2. **Telegram:** crea un bot con @BotFather y pon el token en `TELEGRAM_BOT_TOKEN`.
3. **LLM (opcional):** elige `LLM_PROVEEDOR` (`gemini`, `groq`, `deepseek`, `anthropic`) y pon `LLM_API_KEY`.
   Con `ninguno` el bot solo responde comandos.
4. **Llave de cifrado:** genera `CIFRADO_LLAVE` (Fernet) con
   `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
5. **Belo:** pon tu `BELO_OAUTH_CLIENT_ID` y `BANCO_MODO=mcp`. Mantén `BELO_ESCRITURA_HABILITADA=false`
   hasta haber probado la lectura.
6. Valida: `python scripts/arrancar.py --validar` (dice qué variable falta, sin mostrar valores).
7. Arranca: `python scripts/arrancar.py` (servidor + avisos + bot en polling).
8. En Telegram escribe `/start` y luego `/conectar`; abre el enlace y autoriza en Belo.

Los pagos siempre los confirmas tú en Belo; `belo_accept_pix_payout_terms` nunca se automatiza.
Con el `.env` vacío todo corre en simulado.
