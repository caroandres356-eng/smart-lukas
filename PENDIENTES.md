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
- [ ] **Probar OAuth de solo lectura de la aplicación:** registrar/configurar `BELO_OAUTH_CLIENT_ID`, usar el redirect
  `<PUBLIC_BASE_URL>/oauth/belo/callback`, conectar desde Telegram y comprobar `/saldo` y `/cobros`. El MCP
  administrado por VS Code ya confirmó lecturas reales de solo lectura y el formato de saldos/tasas; falta validar
  la conexión propia de la aplicación. No usar `belo_preview_*`, confirmaciones ni `belo_accept_pix_payout_terms`.
- [ ] **Probar proveedor LLM real:** `llm.py` tiene tests con transporte falso. Validar una llave propia de Gemini,
  Groq, DeepSeek o Anthropic. Para Anthropic se debe configurar explícitamente `LLM_MODELO`; no hay un modelo
  predeterminado certificado aquí.
- [ ] **Telegram en vivo:** probar con `TELEGRAM_BOT_TOKEN` real y `/conectar` una vez configurado el OAuth. Notas de
  voz siguen pendientes de proveedor de transcripción.
- [ ] **Identidad/autenticación de la web:** la UI separa datos por sesión y bloquea MCP, pero no identifica usuarios
  ni permite recuperar sus datos al cerrar sesión. No publicar como servicio multiusuario ni conectar cuentas reales
  desde la web hasta implementar y revisar autenticación por usuario.
- [ ] **Despliegue:** cuentas Railway/Render y demo privada de Streamlit. El proceso de arranque actual levanta bot y
  servidor localmente; revisar el modo de despliegue antes de producción.
