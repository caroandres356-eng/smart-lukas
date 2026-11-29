# Cómo conectar Smart Lukas (pasos humanos)

Todo lo demás ya funciona en simulado. Solo tú puedes hacer esto:

1. `cp .env.example .env` (nunca subas el `.env`).
2. **Telegram:** crea un bot con @BotFather y pon el token en `TELEGRAM_BOT_TOKEN`.
3. **LLM (opcional):** elige `LLM_PROVEEDOR` (`gemini`, `groq`, `deepseek`, `anthropic`) y pon `LLM_API_KEY`.
   Con `anthropic`, define también `LLM_MODELO` con un modelo habilitado en tu cuenta; con `ninguno` el bot solo
   responde comandos.
4. **Llave de cifrado:** genera `CIFRADO_LLAVE` (Fernet) con
   `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
5. **Belo:** registra/configura el cliente OAuth público con redirect
   `<PUBLIC_BASE_URL>/oauth/belo/callback`, define `BELO_OAUTH_CLIENT_ID` y `BANCO_MODO=mcp`.
   Mantén `BELO_ESCRITURA_HABILITADA=false`; la conexión de esta entrega es de solo lectura.
6. Valida: `python scripts/arrancar.py --validar` (dice qué variable falta, sin mostrar valores).
7. Arranca: `python scripts/arrancar.py` (servidor + avisos + bot en polling).
8. En Telegram escribe `/start` y luego `/conectar`; abre el enlace y autoriza solo permisos de lectura en Belo.
9. Comprueba `/saldo` y `/cobros`. Si hay errores de OAuth o datos, detente y comparte solo el mensaje de error
   sanitizado; no pegues tokens, códigos, saldos ni datos de cuenta en el repo.

Esta sesión no conectó una cuenta real ni consultó datos de Belo. La validación real de conexión y lectura la
hace una persona; no se invocan `belo_preview_*`, confirmaciones ni `belo_accept_pix_payout_terms`.
La UI web aún no tiene identidad/autenticación ni OAuth por usuario: al configurar `BANCO_MODO=mcp` muestra fakes,
por lo que no se debe desplegar para varias personas ni usar con cuentas reales. El `.env.example` vacío usa
`BANCO_MODO=simulado` y `LLM_PROVEEDOR=ninguno`.
