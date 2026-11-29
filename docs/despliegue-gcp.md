# Despliegue en Google Cloud (Cloud Run + Cloud SQL)

Guía paso a paso con `gcloud`. Los secretos ya viven en Secret Manager; nunca los pongas en el repo.

```bash
export PROYECTO=smart-luks-dplyd
export REGION=us-central1
export REPO=smart-lukas
gcloud config set project $PROYECTO
```

## 1. Cloud SQL (cobra 24/7: créala solo al desplegar)

```bash
gcloud sql instances create lukas-db --database-version=POSTGRES_16 --tier=db-f1-micro --region=$REGION
gcloud sql databases create lukas --instance=lukas-db
gcloud sql users create lukas --instance=lukas-db --password="$(gcloud secrets versions access latest --secret=DB_PASSWORD)"
```

`DATABASE_URL` (secreto) apunta a `/cloudsql/$PROYECTO:$REGION:lukas-db`.

## 2. Build de las imágenes

```bash
gcloud builds submit --config cloudbuild.yaml --substitutions _REGION=$REGION,_REPO=$REPO,_TAG=latest
```

## 3. API (`smart-lukas-api`)

```bash
gcloud run deploy smart-lukas-api \
  --image $REGION-docker.pkg.dev/$PROYECTO/$REPO/api:latest --region $REGION \
  --service-account sa-api@$PROYECTO.iam.gserviceaccount.com \
  --add-cloudsql-instances $PROYECTO:$REGION:lukas-db --allow-unauthenticated \
  --set-secrets TELEGRAM_BOT_TOKEN=TELEGRAM_BOT_TOKEN:latest,TELEGRAM_WEBHOOK_SECRETO=TELEGRAM_WEBHOOK_SECRETO:latest,TAREAS_SECRETO=TAREAS_SECRETO:latest,CIFRADO_LLAVE=CIFRADO_LLAVE:latest,LLM_API_KEY=LLM_API_KEY:latest,DATABASE_URL=DATABASE_URL:latest \
  --set-env-vars TELEGRAM_MODO=webhook,BANCO_MODO=mcp,PROGRAMAR_TAREAS=false,LLM_PROVEEDOR=gemini,BELO_ESCRITURA_HABILITADA=false,PUBLIC_BASE_URL=https://<url-de-smart-lukas-api>
```

- `PROGRAMAR_TAREAS=false`: las tareas diarias las dispara Cloud Scheduler, no el proceso.
- `BELO_ESCRITURA_HABILITADA=false` hasta probar en sandbox con una persona.
- `BELO_OAUTH_CLIENT_ID` es opcional: el servidor se registra solo (DCR).
- `DB_PASSWORD` solo se usa al crear el usuario de Cloud SQL (paso 1); la app lee `DATABASE_URL`.

## 4. Web (`smart-lukas-web`)

```bash
gcloud run deploy smart-lukas-web \
  --image $REGION-docker.pkg.dev/$PROYECTO/$REPO/web:latest --region $REGION \
  --service-account sa-web@$PROYECTO.iam.gserviceaccount.com \
  --add-cloudsql-instances $PROYECTO:$REGION:lukas-db \
  --set-secrets DATABASE_URL=DATABASE_URL:latest,WEB_CLAVE=WEB_CLAVE:latest
```

`WEB_CLAVE` es solo acceso de demo (usuario `web-local`): sin ella y sin link de `/web`, la web solo funciona con datos simulados.

**Web sincronizada con el bot (`/web`):** la web y la api deben usar los MISMOS `DATABASE_URL` y `CIFRADO_LLAVE`
(añade `CIFRADO_LLAVE=CIFRADO_LLAVE:latest` a `--set-secrets` y `BANCO_MODO`, `PUBLIC_BASE_URL` con `--set-env-vars`).
En la api (y el bot) define `WEB_PUBLIC_URL` = URL de `smart-lukas-web`: `/web` responde `WEB_PUBLIC_URL/?t=<token>`
(un solo uso, vence en 10 min; la sesión web dura 12 h).

## 5. Webhook de Telegram y jobs

```bash
curl "https://api.telegram.org/bot<TOKEN>/setWebhook" \
  -d url=https://<url-api>/telegram/webhook -d secret_token=<TELEGRAM_WEBHOOK_SECRETO>
gcloud scheduler jobs resume lukas-conciliar --location $REGION   # POST /tareas/conciliar, 8am
gcloud scheduler jobs resume lukas-avisos --location $REGION      # POST /tareas/avisos, 9am
```

Ambos jobs envían el header `X-Tareas-Secreto` (valor de `TAREAS_SECRETO`).

## 6. Verificación

1. `GET https://<url-api>/salud` → `{"ok": true}`.
2. En Telegram: `/start` y luego `/conectar` (abre `/oauth/belo/inicio` y vuelve por `/oauth/belo/callback`).
3. Dispara un job a mano: `gcloud scheduler jobs run lukas-avisos --location $REGION`.

## 7. Rollback

```bash
gcloud run revisions list --service smart-lukas-api --region $REGION
gcloud run services update-traffic smart-lukas-api --region $REGION --to-revisions <revision-anterior>=100
gcloud scheduler jobs pause lukas-conciliar --location $REGION && gcloud scheduler jobs pause lukas-avisos --location $REGION
```

## 8. Costos (Free Trial)

- Cloud SQL `db-f1-micro` es lo único que cobra siempre; bórrala (`gcloud sql instances delete lukas-db`) si no la usas.
- Cloud Run escala a cero; Scheduler y Secret Manager tienen cuota gratis amplia.
- Gemini por AI Studio (`LLM_PROVEEDOR=gemini`), no Vertex: el Free Trial no cubre Gemini en Vertex.
