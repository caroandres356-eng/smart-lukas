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
- [ ] **Coordinar con el equipo:** este trabajo toca carpetas de Persona 1 (`banco/`) y Persona 3
  (`ui/`, `aprobaciones/`). Revisar el PR de `feat/copiloto` juntos antes de integrar a `develop`.
