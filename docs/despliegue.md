# Despliegue en la nube · Smart Lukas

El servidor integrado levanta FastAPI, el bot por polling y APScheduler con `python scripts/arrancar.py`.
La web Streamlit es independiente. No uses `uvicorn servidor.principal:app` como comando de producción:
esa fábrica no inicia el bot.

## 1. Servidor en Render

1. Crea un servicio desde el repositorio y usa `render.yaml` (Docker).
2. El blueprint monta un disco en `/var/data`: SQLite queda en `/var/data/lukas.db` y el registro OAuth
   de DCR en `/var/data/oauth_cliente.json`. Mantén una sola instancia para evitar polling duplicado.
3. Configura en el dashboard `TELEGRAM_BOT_TOKEN`, `CIFRADO_LLAVE` y `PUBLIC_BASE_URL` con la URL HTTPS
   definitiva del servicio. No pegues secretos en Git ni en el chat. El bot debe usar `TELEGRAM_MODO=polling`.
4. El modo inicial es seguro: `BANCO_MODO=simulado`, `LLM_PROVEEDOR=ninguno` y
   `BELO_ESCRITURA_HABILITADA=false`. Comprueba `GET {PUBLIC_BASE_URL}/salud` → `{"ok": true}` y que
   `/start` muestre el menú de botones en Telegram.
5. Para conectar Belo después de validar el despliegue, deja `BELO_OAUTH_CLIENT_ID` vacío: el SDK registra
   un cliente público por DCR al abrir `/conectar`. Cambia `BANCO_MODO=mcp`, conserva la URL HTTPS estable,
   usa `LLM_PROVEEDOR=ninguno` y autoriza solo lectura. El registro OAuth y los tokens necesitan persistir.
   No pruebes previews ni confirmaciones reales.

`render.yaml` usa SQLite sobre el disco persistente. En Railway configura igualmente un volumen persistente
y `BELO_OAUTH_CLIENTE_RUTA` en ese volumen. El cliente DCR queda asociado al redirect
`<PUBLIC_BASE_URL>/oauth/belo/callback`; si cambia la URL, registra uno nuevo en una ruta persistente separada.
Webhook de Telegram todavía no está integrado; el modo soportado por el proceso combinado es polling.

## 2. Web Streamlit

La web persiste reglas, límites y gastos fijos bajo un único perfil local (`web-local`), pero no tiene
autenticación y bloquea `BANCO_MODO=mcp`. Despliégala solo como privada y de una persona; no pongas datos
financieros reales en una instancia pública o multiusuario. Usa `BANCO_MODO=simulado` y `LLM_PROVEEDOR=ninguno`.
Para conservar cambios, `DATABASE_URL` debe apuntar a una base persistente.

## 3. Pendiente de una persona

Crear/seleccionar cuentas de despliegue, completar variables secretas en el proveedor y hacer el consentimiento
OAuth/lectura de la cuenta real. La prueba local de la aplicación usa fakes; la prueba en vivo requiere interacción
humana con el bot y Belo (ver `PENDIENTES.md`).

Para Google Cloud (Cloud Run + Cloud SQL) sigue `docs/despliegue-gcp.md`.
