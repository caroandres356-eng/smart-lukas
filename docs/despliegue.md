# Despliegue en la nube · Smart Lukas

Dos piezas: **servidor** (FastAPI, en contenedor) y **web** (Streamlit Community Cloud). Local: ver `DESPLIEGUE.md`.

## 1. Servidor en Railway o Render
1. Sube el repo a GitHub (lo hace la persona) y crea un servicio nuevo desde él.
2. **Render**: usa `render.yaml` (Docker). **Railway**: detecta el `Dockerfile` (o el `Procfile`).
3. Variables de entorno (nunca en el repo): `DATABASE_URL`, `CIFRADO_LLAVE` (Fernet), `TELEGRAM_BOT_TOKEN`,
   `PUBLIC_BASE_URL`, `BELO_OAUTH_CLIENT_ID`. Déjalas en simulado hasta probar: `BANCO_MODO=simulado`,
   `BELO_ESCRITURA_HABILITADA=false`.
4. Verifica: `GET {PUBLIC_BASE_URL}/salud` → `{"ok": true}`.
5. Telegram en producción: `TELEGRAM_MODO=webhook` y `PUBLIC_BASE_URL` con la URL pública.

Nota: el disco de SQLite es efímero en estos servicios; usa un volumen persistente o un `DATABASE_URL` de Postgres.

## 2. Web en Streamlit Community Cloud
1. share.streamlit.io → *New app* → repo, rama y archivo `app.py`.
2. En *Secrets* pon `BANCO_MODO="simulado"` (y el resto solo si hace falta). Usa `requirements.txt`.

## 3. Pendiente de la persona
Cuentas de Railway/Render y Streamlit, llaves y OAuth real de Belo. El proceso del bot (polling/webhook)
aún no tiene entrada propia en el contenedor (ver `PENDIENTES.md`).
