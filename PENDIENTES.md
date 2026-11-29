# Pendientes que necesitan a una persona

El agente anota aquí lo que no puede resolver solo. Formato: qué se necesita, por qué y quién.

## Desde el inicio

- [ ] **Token del bot de Telegram.** Crear el bot con @BotFather y poner el token en `.env`
  (`TELEGRAM_BOT_TOKEN`). Nunca en el repo.
- [ ] **Llave de un proveedor de IA** (Gemini, Groq, DeepSeek o Anthropic) en `.env`
  (`LLM_PROVEEDOR`, `LLM_API_KEY`).
- [ ] **OAuth de Belo para el servidor.** Registrar un cliente OAuth público con el redirect URI del
  servidor desplegado (`<PUBLIC_BASE_URL>/oauth/belo/callback`) y poner el client ID en `BELO_OAUTH_CLIENT_ID`.
- [ ] **Probar la conexión real al MCP desde el servidor** (riesgo de Cloudflare 1010). Lo hace una persona.
- [ ] **Preguntar a Belo:** sandbox para escrituras, scopes por tool, monedas/rieles disponibles en
  Colombia, flujo de aprobación y vencimiento de cotizaciones.
- [ ] **Cuentas de despliegue:** Railway o Render (back y bot) y Streamlit Community Cloud (web).
- [x] **Coordinar con el equipo:** autorizado tocar todas las carpetas e integrar `origin/visualizacion`.
- [ ] **Probar el OAuth real de 1.1** (banco/mcp_cliente.py): client ID/registro dinámico de Belo, redirect URI y login. Lo hace una persona.
- [ ] **Ampliar Moneda** (core/modelos.py): Saldo/Movimiento/Rendimiento solo aceptan USD/COP/USDT; Belo devuelve USDC/COLt. Pasar a Activo (1.3/1.4). Además cotizacion usa belo_preview_swap (solo con escritura habilitada) y el formato real de respuestas está por verificar con cuenta real.
- 3.2: `llm.py` probado solo con transporte falso; validar con llave real (Gemini/Groq/DeepSeek/Anthropic) y modelo por defecto en `.env`.

- **4.1 Servidor (humano):** inyectar url_autorizacion/intercambiar_codigo reales (OAuth Belo), TELEGRAM_BOT_TOKEN y secreto_webhook al desplegar.
- **3.4 Telegram (humano):** probar con TELEGRAM_BOT_TOKEN real; /conectar necesita inyectar url_conectar (OAuth Belo); notas de voz sin proveedor de transcripción (el bot pide escribir).
- 6.1: falta entrada del bot (polling/webhook) en el contenedor y cuentas de Railway/Render/Streamlit; lo hace la persona.
