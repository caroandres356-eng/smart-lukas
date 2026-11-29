# Pendientes que necesitan a una persona

El agente anota aquí lo que no puede resolver solo. Formato: qué se necesita, por qué y quién.

## Desde el inicio

- [ ] **Token del bot de Telegram.** Crear el bot con @BotFather y poner el token en `.env`
  (`TELEGRAM_BOT_TOKEN`). Nunca en el repo.
- [ ] **Llave de un proveedor de IA** (Gemini, Groq, DeepSeek o Anthropic) en `.env`
  (`LLM_PROVEEDOR`, `LLM_API_KEY`).
- [ ] **OAuth de Belo para el servidor.** Configurar `PUBLIC_BASE_URL` y `CIFRADO_LLAVE`; dejar
  `BELO_OAUTH_CLIENT_ID` vacío para DCR automático. La autorización/consentimiento sigue siendo humana.
- [ ] **Probar la conexión real al MCP desde el servidor** (riesgo de Cloudflare 1010). Lo hace una persona.
- [ ] **Preguntar a Belo:** sandbox para escrituras, scopes por tool, monedas/rieles disponibles en
  Colombia, flujo de aprobación y vencimiento de cotizaciones.
- [ ] **Cuentas de despliegue:** Railway o Render (back y bot) y Streamlit Community Cloud (web).
- [x] **Coordinar con el equipo:** autorizado tocar todas las carpetas e integrar `origin/visualizacion`.
- [ ] **Probar OAuth de solo lectura de la aplicación:** iniciar `/conectar` desde Telegram, autorizar el cliente DCR
  con el redirect `<PUBLIC_BASE_URL>/oauth/belo/callback` y comprobar `/saldo` y `/cobros`. El MCP
  administrado por VS Code ya confirmó lecturas reales de solo lectura y el formato de saldos/tasas; falta validar
  la conexión propia de la aplicación. No usar `belo_preview_*`, confirmaciones ni `belo_accept_pix_payout_terms`.
- [ ] **Probar proveedor LLM real:** `llm.py` tiene tests con transporte falso. Validar una llave propia de Gemini,
  Groq, DeepSeek o Anthropic. Para Anthropic se debe configurar explícitamente `LLM_MODELO`; no hay un modelo
  predeterminado certificado aquí.
- [ ] **Telegram en vivo:** probar con `TELEGRAM_BOT_TOKEN` real y `/conectar` una vez configurado el OAuth. Notas de
  voz siguen pendientes de proveedor de transcripción.
- [ ] **Web con usuario real (9.8):** implementado `/web` (link de un solo uso). Falta probar en vivo con `WEB_PUBLIC_URL`, `DATABASE_URL`/`CIFRADO_LLAVE` iguales en api y web y `BANCO_MODO=mcp`. `WEB_CLAVE` sigue siendo demo (`web-local`, sin MCP).
- [ ] **Despliegue:** cuentas Railway/Render y demo privada de Streamlit. El entrypoint, polling, disco persistente,
  health check y scheduler tienen pruebas locales; falta desplegar con las credenciales de la persona y verificarlo.
- 9.5 (parcial): la Bandeja web (ui/estado.responder) aún ejecuta con banco.ejecutar y no con servidor/ejecutor; unificarlo con el ejecutor ahora que la web usa el almacén del usuario identificado (9.8 ya hecha).
- 9.6: el aviso de comisiones de más no se envía aún: falta una herramienta con historial de envíos y redes; umbral de dinero quieto fijo en 500 USD (servidor/tareas.UMBRAL_QUIETO_USD), sin campo en Politica.
- [ ] **funcionalidades.pdf:** regenerar desde docs/funcionalidades.tex (no hay LaTeX en esta máquina; el .tex ya dice 6/6 pasos).
