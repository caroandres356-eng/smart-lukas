# Despliegue en Google Cloud (Cloud Run + Cloud SQL + Cloud Scheduler)

Guía paso a paso con `gcloud` (Git Bash, desde la raíz del repo). Los secretos ya viven en Secret Manager:
nunca los pongas en el repo ni en la línea de comandos a mano.

**Ya preparado en GCP:** APIs, cuentas `sa-api`/`sa-web`, Artifact Registry `smart-lukas`, servicios Cloud Run
`smart-lukas-api` y `smart-lukas-web` (URLs reservadas), secretos `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRETO`,
`TAREAS_SECRETO`, `CIFRADO_LLAVE`, `LLM_API_KEY`, `DB_PASSWORD`, `DATABASE_URL`, y jobs `lukas-conciliar` /
`lukas-avisos` en pausa (`POST /tareas/conciliar` y `POST /tareas/avisos` con `X-Tareas-Secreto`).

## 0. Variables (pégalas en cada ventana nueva)

```bash
export PROYECTO=<tu-id-de-proyecto>
export REGION=us-central1
export REPO=smart-lukas
gcloud config set project $PROYECTO
URL_API=$(gcloud run services describe smart-lukas-api --region=$REGION --format='value(status.url)')
URL_WEB=$(gcloud run services describe smart-lukas-web --region=$REGION --format='value(status.url)')
echo "API: $URL_API  WEB: $URL_WEB"
```

## 1. Secreto de la web (una sola vez)

Clave de acceso de demo a la web (`WEB_CLAVE`, usuario `web-local`). El acceso normal es con el link de `/web`.

```bash
printf '%s' "$(openssl rand -hex 12)" | gcloud secrets create WEB_CLAVE --data-file=- --replication-policy=automatic
gcloud secrets versions access latest --secret=WEB_CLAVE   # anótala en tu gestor de contraseñas
```

## 2. Cloud SQL (cobra 24/7: créala solo al desplegar, tarda ~10 min)

```bash
gcloud sql instances create lukas-db --database-version=POSTGRES_16 --edition=ENTERPRISE \
  --tier=db-f1-micro --region=$REGION --storage-size=10GB
gcloud sql databases create lukas --instance=lukas-db
gcloud sql users create lukas --instance=lukas-db --password="$(gcloud secrets versions access latest --secret=DB_PASSWORD)"
```

`DATABASE_URL` (secreto) ya apunta a `/cloudsql/$PROYECTO:$REGION:lukas-db`. Las tablas se crean solas al arrancar.

## 3. Build de las imágenes (~5 min)

```bash
gcloud builds submit --config cloudbuild.yaml --substitutions _REGION=$REGION,_REPO=$REPO,_TAG=v1
```

Debe terminar en `STATUS: SUCCESS`. Para versiones nuevas usa `_TAG=v2`, `v3`…

## 4. API (`smart-lukas-api`: webhook, OAuth de Belo, tareas)

```bash
gcloud run deploy smart-lukas-api \
  --image=$REGION-docker.pkg.dev/$PROYECTO/$REPO/api:v1 --region=$REGION \
  --service-account=sa-api@$PROYECTO.iam.gserviceaccount.com \
  --add-cloudsql-instances=$PROYECTO:$REGION:lukas-db \
  --allow-unauthenticated --min-instances=0 --max-instances=1 --memory=512Mi \
  --set-secrets=TELEGRAM_BOT_TOKEN=TELEGRAM_BOT_TOKEN:latest,TELEGRAM_WEBHOOK_SECRETO=TELEGRAM_WEBHOOK_SECRETO:latest,TAREAS_SECRETO=TAREAS_SECRETO:latest,CIFRADO_LLAVE=CIFRADO_LLAVE:latest,LLM_API_KEY=LLM_API_KEY:latest,DATABASE_URL=DATABASE_URL:latest \
  --set-env-vars=TELEGRAM_MODO=webhook,BANCO_MODO=mcp,PROGRAMAR_TAREAS=false,LLM_PROVEEDOR=gemini,LLM_DATOS_REALES=true,BELO_ESCRITURA_HABILITADA=false,PUBLIC_BASE_URL=$URL_API,WEB_PUBLIC_URL=$URL_WEB,BELO_REDIRECT_URI=http://127.0.0.1:8765/callback
```

- `--allow-unauthenticated`: Telegram, Belo y Cloud Scheduler deben poder llamarla; la protegen
  `TELEGRAM_WEBHOOK_SECRETO` y `TAREAS_SECRETO` (sin el secreto del webhook el bot no se conecta).
- `--max-instances=1`: evita procesar mensajes dos veces y limita el gasto.
- `LLM_DATOS_REALES=true`: autoriza enviar saldos y movimientos reales de Belo a Gemini para responder en
  lenguaje natural. Con la llave gratuita de AI Studio, Google puede usarlos para entrenar: para usuarios reales usa
  un plan de pago. Sin esta variable (o en `false`) el bot arranca sin IA, solo con comandos y botones.
- `PROGRAMAR_TAREAS=false`: las tareas diarias las dispara Cloud Scheduler, no el proceso.
- `BELO_ESCRITURA_HABILITADA=false`: Smart Lukas solo lee y prepara; los pagos se hacen en Belo.
- `BELO_REDIRECT_URI=http://127.0.0.1:8765/callback` (modo manual): Belo solo acepta redirects http de loopback o
  https de hosts que ellos permiten, y el de Cloud Run no está en su lista. Tras autorizar en Belo, el navegador abre
  una página que no carga; la persona copia esa dirección y la pega en el bot, que completa la conexión. Cuando Belo
  permita el host de la api, quita esta variable y el retorno será automático.
- `--min-instances=1`: la conexión con Belo guarda el paso intermedio (PKCE) en memoria; una instancia siempre viva
  evita que se pierda si Cloud Run apaga el servicio entre `/conectar` y pegar la dirección. Cuesta más (créditos).
- `BELO_OAUTH_CLIENT_ID` es opcional: el servidor se registra solo (DCR) y guarda el registro en la base.
- Al arrancar, la API registra sola el webhook `$URL_API/telegram/webhook` en Telegram.

## 5. Web (`smart-lukas-web`)

```bash
gcloud run deploy smart-lukas-web \
  --image=$REGION-docker.pkg.dev/$PROYECTO/$REPO/web:v1 --region=$REGION \
  --service-account=sa-web@$PROYECTO.iam.gserviceaccount.com \
  --add-cloudsql-instances=$PROYECTO:$REGION:lukas-db \
  --allow-unauthenticated --session-affinity --timeout=3600 \
  --min-instances=0 --max-instances=2 --memory=1Gi \
  --set-secrets=DATABASE_URL=DATABASE_URL:latest,CIFRADO_LLAVE=CIFRADO_LLAVE:latest,WEB_CLAVE=WEB_CLAVE:latest \
  --set-env-vars=BANCO_MODO=mcp,PUBLIC_BASE_URL=$URL_API
```

- La web y la API usan los MISMOS `DATABASE_URL` y `CIFRADO_LLAVE`: así `/web` muestra los datos del usuario del bot
  y lo que cambies en la web lo ve el bot.
- `--session-affinity` y `--timeout=3600`: Streamlit mantiene una conexión abierta con cada navegador.
- Acceso: escribe `/web` en Telegram (link de un solo uso, vence en 10 min; la sesión dura 12 h) o usa `WEB_CLAVE`
  (demo con `web-local`).

## 6. Avisos diarios (reanudar los jobs)

```bash
gcloud scheduler jobs resume lukas-conciliar --location=$REGION   # 8am America/Bogota
gcloud scheduler jobs resume lukas-avisos --location=$REGION      # 9am America/Bogota
```

## 7. Verificación

1. `curl $URL_API/salud` → `{"ok": true}`.
2. Webhook registrado (sin `last_error_message`):
   `curl "https://api.telegram.org/bot$(gcloud secrets versions access latest --secret=TELEGRAM_BOT_TOKEN)/getWebhookInfo"`
3. Telegram: `/start` → `/saldo` → texto libre ("¿cuánto tengo libre?").
4. `/conectar` → autorizar en Belo → `/saldo` con datos reales. Si falla con error 1010, es Cloudflare de Belo.
5. `/web` → abrir el link → revisar Panorama y Reglas.
6. Avisos ya: `gcloud scheduler jobs run lukas-avisos --location=$REGION`.
7. Logs: `gcloud run services logs read smart-lukas-api --region=$REGION --limit=50`.

## 8. Rollback

```bash
gcloud run revisions list --service=smart-lukas-api --region=$REGION
gcloud run services update-traffic smart-lukas-api --region=$REGION --to-revisions=<revision-anterior>=100
gcloud scheduler jobs pause lukas-conciliar --location=$REGION && gcloud scheduler jobs pause lukas-avisos --location=$REGION
```

## 9. Costos (Free Trial)

- Cloud SQL `db-f1-micro` es lo único que cobra siempre. Apágala si no la usas:
  `gcloud sql instances patch lukas-db --activation-policy=NEVER` (`ALWAYS` para prenderla).
- Cloud Run escala a cero; Scheduler y Secret Manager tienen cuota gratis amplia.
- Gemini por AI Studio (`LLM_PROVEEDOR=gemini`), no Vertex: el Free Trial no cubre Gemini en Vertex.
- Ten un presupuesto con alertas en Facturación → Presupuestos y alertas.
