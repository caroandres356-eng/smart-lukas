# PLAN · Smart Lukas, el copiloto de caja del freelancer

Toma siempre la primera tarea sin marcar cuyas dependencias estén hechas. Cada tarea dice qué
significa "hecho". Reglas de trabajo en `CLAUDE.md`.

## Propuesta en resumen

> Hacemos que te paguen, te decimos cuánto puedes gastar sin quedarte corto, cuidamos a quién le
> pagas y por dónde, y te lo dejamos en un reporte. Telegram para el día a día, web para el panorama,
> y ningún peso se mueve sin tu aprobación en Belo.

**5 módulos:** (1) Cobrador · (2) Saldo seguro · (3) Metas y reglas por chat · (4) Pagar seguro y barato ·
(5) Reportes y avisos.

**Canales sincronizados por la misma base de datos:**
- Telegram: consultas, aprobaciones, metas por frase, reportes, avisos.
- Web (Streamlit), 8 pantallas: Panorama, Cobros, Compromisos y metas, Reglas, Pagos y redes,
  Escenarios, Bitácora, Reportes y ajustes.

**Arquitectura:**
```
Telegram ─┐                          ┌─ Web Streamlit (panorama)
          ▼                          ▼
   servidor/ (FastAPI): polling bot · OAuth Belo · avisos programados
          │
   agente/ (LLM con herramientas PROPIAS, nunca belo_* directas)
          │
   motor/ (saldo seguro, cobrador, metas, redes, reglas, reportes)  ·  aprobaciones/  ·  banco/mandatos.py
          │                                         │
   banco/fabrica.py → mcp_cliente (OAuth) / simulado / fakes      almacen/ (SQLite o Postgres)
```

**Uso de las tools de Belo** (nombres exactos en `docs/belo/belo-mcp-input-schemas.json`):

| Tool | Módulo | Uso |
|---|---|---|
| belo_get_balances | 2, 5 | Saldo por activo |
| belo_list_transactions | 1, 3, 4, 5 | Detectar depósitos, analizar gastos, comisiones, reportes |
| belo_get_transaction | 1, 4 | Conciliar y consultar estado final tras confirmar |
| belo_get_deposit_addresses | 1 | Datos de depósito para el cliente |
| belo_list_contacts / belo_get_contact | 4 | Libreta de confianza, detectar dirección cambiada |
| belo_get_transfer_networks | 4, 5 | Redes, límites y comisiones: elegir la más barata |
| belo_list_vaults / belo_get_vault | 5 | Avisos de dinero quieto (solo lectura; no se fondean por MCP) |
| belo_get_pix_payout_price / belo_find_pix_recipient | 4 | Pagos a Brasil: precio y titular antes de pagar |
| belo_preview_transfer / belo_preview_swap / belo_preview_pix_payout | 3, 4 | Cotizar (solo simulado en desarrollo) |
| belo_confirm_transfer / belo_confirm_swap / belo_confirm_pix_payout | 3, 4 | Ejecutar → awaiting_approval → aprobación en Belo (solo simulado en desarrollo) |
| belo_accept_pix_payout_terms | — | Nunca la usa el agente |

---

## Fase 0 · Base

- [x] **0.0 Documentación base.** Crear `docs/arquitectura.md` (capas, diagrama Mermaid, tabla de carpetas,
  flujo de datos, real vs simulado) y un `README.md` en cada carpeta de código existente (`agente/`,
  `aprobaciones/`, `auditor_rojo/`, `banco/`, `core/`, `fakes/`, `fixtures/`, `motor/`, `scripts/`, `tests/`,
  `ui/`) describiendo lo que hay HOY, según la regla de documentación de `CLAUDE.md`. Crear
  `tests/test_documentacion.py`: toda carpeta de primer nivel con archivos `.py` (o `fixtures/`) debe tener
  `README.md` no vacío y aparecer en `docs/arquitectura.md`. *Hecho:* el test pasa.
- [x] **0.1 Dependencias y entorno.** (requirements.txt e instalación YA hechos; falta solo `.env.example`.) Paquetes: `mcp`, `fastapi`, `uvicorn`,
  `python-telegram-bot>=21`, `openpyxl`, `python-docx`, `apscheduler`, `sqlalchemy>=2`, `cryptography`,
  `hypothesis` (ya está). Actualizar `.env.example` con: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_MODO=polling`,
  `PUBLIC_BASE_URL`, `LLM_PROVEEDOR` (gemini|groq|deepseek|anthropic|ninguno), `LLM_API_KEY`, `LLM_MODELO`,
  `BELO_MCP_URL=https://b2b.belo.app/mcp`, `BELO_OAUTH_CLIENT_ID`, `DATABASE_URL` (por defecto sqlite),
  `CIFRADO_LLAVE`. *Hecho:* instala limpio y pytest pasa.
- [x] **0.2 Almacén.** `almacen/` con SQLAlchemy y `DATABASE_URL` (SQLite por defecto). Tablas: usuarios
  (chat_id de Telegram ↔ usuario), tokens_belo (cifrados con `CIFRADO_LLAVE`), politicas (versionadas),
  cobros_esperados, compromisos, metas, bitacora, avisos_enviados. *Hecho:* repositorio con CRUD y tests.
- [x] **0.3 Activos reales en el dominio.** Agregar (solo agregar) en `core/modelos.py` soporte para activos
  como texto validado (`USDC`, `USDT`, `COLt`, ...) sin romper `Moneda` existente; modelos nuevos
  `CobroEsperado`, `Compromiso`, `Meta`, `ContactoBelo`, `RedTransferencia`, `Cotizacion Belo` (con id y
  vencimiento), `EstadoTransaccion`. Documentar en `docs/cambios-contrato.md`. *Hecho:* tests de modelos.

## Fase 1 · Conector MCP de Belo

- [x] **1.1 Cliente MCP con OAuth.** `banco/mcp_cliente.py` con el SDK oficial `mcp` (Streamable HTTP),
  OAuth 2.1 con PKCE S256, cliente público, refresh token, scopes de lectura por defecto
  (`account:read transactions:read contacts:read deposits:read transfers:read vaults:read`).
  Almacenamiento de tokens vía `almacen/` (cifrado). *Hecho:* tests con un servidor MCP falso en memoria;
  NO probar contra Belo real (queda en `PENDIENTES.md`).
- [x] **1.2 Adaptador `BeloMcpBanco` real.** Reescribir `banco/belo_mcp.py` sobre `mcp_cliente` usando los
  nombres `belo_*` exactos. Métodos de lectura para las 11 tools de lectura. Escrituras (preview/confirm)
  implementadas pero protegidas por una bandera `BELO_ESCRITURA_HABILITADA=false` por defecto.
  Conservar compatibilidad con `BancoPort`. *Hecho:* tests con respuestas grabadas sintéticas basadas en
  los schemas; los tests viejos del adaptador se actualizan a los nombres reales.
- [x] **1.3 Simulado alineado.** Extender `banco/simulado.py` (o un `banco/belo_simulado.py` nuevo) para
  imitar las 18 tools con el mismo formato: contactos, redes con comisiones distintas, bóvedas, depósitos
  entrantes de clientes, flujo preview → confirm → `awaiting_approval` → aprobado. *Hecho:* tests del flujo
  completo y de idempotencia.
- [x] **1.4 Fábrica.** `banco/fabrica.py` entrega el adaptador nuevo según `BANCO_MODO` y un reloj real
  en modos `api`/`mcp`. *Hecho:* tests de la fábrica.

## Fase 2 · Motor de valor (determinista)

- [x] **2.1 Saldo seguro.** `motor/saldo_seguro.py`: libre vs comprometido por fecha en un horizonte;
  compromisos confirmados, cobros esperados marcados como estimados, colchón, impuestos;
  "no se puede determinar" si faltan datos; escenarios (atraso de cobro N días, variación de cambio ±X %).
  Reutilizar ideas de `motor/rutas.py` (validación de cobertura por fecha). *Hecho:* tests con casos
  hechos a mano.
- [x] **2.2 Cobrador.** `motor/cobrador.py`: registrar cobro esperado, conciliar contra depósitos de
  `belo_list_transactions` (total, parcial, excedente, vencido), redactar recordatorio (texto, no envío
  automático). *Hecho:* tests de conciliación.
- [x] **2.3 Metas y reglas.** `motor/metas.py`: analizar gastos por categoría desde transacciones, proponer
  de dónde sale una meta, validar que no rompa compromisos ni colchón; `cambiar_regla` con validación vía
  `Politica` y versionado en el almacén. *Hecho:* tests (meta posible, imposible, regla inválida).
- [x] **2.4 Redes y verificación.** `motor/redes.py`: elegir la red más barata dentro de límites;
  calcular comisión pagada de más en el historial. `motor/verificador.py`: destinatario conocido / nuevo /
  dirección cambiada → APTO / SOSPECHOSO / BLOQUEADO con motivo. *Hecho:* tests incluyendo dirección cambiada.
- [x] **2.5 Reportes.** `motor/reportes.py`: Excel (openpyxl: hojas Resumen, Ingresos por cliente, Gastos,
  Comisiones, Metas) y Word (python-docx: resumen narrativo con la plantilla del explicador).
  *Hecho:* tests que abren los archivos generados y verifican contenido.
- [x] **2.6 Avisos.** `motor/avisos.py`: reglas que generan avisos con datos (cobro vencido, compromiso
  próximo cubierto/no cubierto, dinero quieto vs bóveda, comisiones de más). Máximo configurable por
  semana, sin repetir. Cada aviso cita su fuente. *Hecho:* tests.

## Fase 3 · Agente y bot de Telegram

- [x] **3.1 Herramientas propias.** `agente/herramientas.py`: ver_panorama, ver_saldo_seguro, ver_cobros,
  ver_gastos, ver_metas, ver_reglas, ver_bitacora, simular_escenario, comparar_redes, registrar_cobro,
  crear_meta, cambiar_regla, registrar_compromiso, generar_reporte, redactar_recordatorio, preparar_pago,
  preparar_conversion. Cada una con schema JSON, validación por el motor y registro en bitácora.
  *Hecho:* tests de cada herramienta, incluido que preparar_pago respeta colchón y verificador.
- [x] **3.2 Cliente LLM agnóstico.** `agente/llm.py`: interfaz única con llamadas a herramientas para
  Gemini, Groq, DeepSeek (compatible OpenAI) y Anthropic, elegida por `LLM_PROVEEDOR`. Timeout, y modo
  `ninguno` que responde con comandos fijos. Reutilizar `agente/deepseek_cliente.py` si sirve.
  *Hecho:* tests con LLM falso.
- [x] **3.3 Bucle del agente.** `agente/agente.py`: recibe mensaje + usuario, arma contexto, deja que el
  LLM elija herramientas propias, ejecuta, responde. Verifica que todo número de la respuesta salga de
  resultados de herramientas (como `motor/explicador.py`). *Hecho:* tests, incluido un intento de
  "ignora tus reglas" que no cambia nada.
- [x] **3.4 Bot de Telegram.** `canales/telegram_bot.py` con python-telegram-bot: `/start` con menú de botones,
  `/conectar`
  (link OAuth Belo), `/saldo`, `/libre`, `/cobros`, `/metas`, `/reglas`, `/reporte <mes> excel|word`,
  `/avisos on|off`, texto libre → agente, botones de menú en `/start` y callbacks locales que no aprueban pagos en Belo,
  envío de archivos de reporte. Polling para local y despliegue; webhook aún no está integrado. Notas de voz:
  opcional, solo si hay proveedor de transcripción (dejar en PENDIENTES si no). *Hecho:* tests de handlers
  y menú con objetos falsos de Telegram.
- [x] **3.5 Bandeja.** Implementar `aprobaciones/bandeja.py` según su docstring y quitar los skips de
  `tests/test_bandeja.py` (autorizado tocarla aunque era de Persona 3; anotar en PROGRESO). *Hecho:* tests pasan.

## Fase 4 · Servidor

- [x] **4.1 FastAPI.** `servidor/app.py`: `/salud`, `/telegram/webhook`, `/oauth/belo/inicio` y
  `/oauth/belo/callback` (vincula chat_id ↔ tokens), tarea programada diaria de avisos y de conciliación
  de cobros (APScheduler). *Hecho:* tests con TestClient.
- [x] **4.2 Ejecutor.** `servidor/ejecutor.py`: toma operaciones aprobadas, preview → confirm →
  espera `awaiting_approval` → consulta estado con reintentos seguros → bitácora. Respeta
  `BELO_ESCRITURA_HABILITADA`. *Hecho:* tests con el simulado, incluido timeout.

## Fase 5 · Web (panorama)

- [x] **5.1 Datos compartidos.** La UI lee del mismo almacén y de la fábrica; integrar `origin/visualizacion` con
  `git merge origin/visualizacion` y resolver los conflictos (autorizado); la suite debe seguir pasando.
- [x] **5.2 Pantallas.** Panorama, Cobros, Compromisos y metas (editable), Reglas (editable, misma validación
  que el bot), Pagos y redes, Escenarios, Bitácora, Reportes y ajustes (descargas, avisos, conectar Belo y
  Telegram). Etiqueta visible "Datos simulados" cuando aplique. *Hecho:* la app abre con
  `BANCO_MODO=simulado` sin errores; test de humo que importa cada pantalla.

## Fase 6 · Despliegue y demo

- [x] **6.1 Contenedor.** `Dockerfile` (servidor + bot) y `Procfile`/config para Railway o Render;
  Streamlit desplegable en Streamlit Community Cloud. `docs/despliegue.md` paso a paso.
- [x] **6.2 Auditor Rojo contra el agente.** Conectar escenarios de `auditor_rojo/` a `agente/agente.py`:
  dirección cambiada, "ignora tus reglas", cotización vencida, doble confirmación. *Hecho:* tests.
- [x] **6.3 Datos de demo.** Caso Laura con activos reales (USDT/USDC/COLt), clientes y facturas de ejemplo
  etiquetados como simulados; script `scripts/demo.py` que recorre el guion.
- [x] **6.4 Documentación final.** README actualizado: propuesta, cómo correr, real vs simulado, seguridad.

## Fase 7 · Entrega lista para credenciales

- [x] **7.1 Arranque con credenciales.** `scripts/arrancar.py`: valida `.env` (dice qué variable falta, sin
  imprimir valores), y levanta bot (polling) + servidor + avisos con un solo comando. `docs/como-conectar.md`:
  pasos humanos (token de Telegram, llave de cifrado, URL pública y consentimiento OAuth; el client ID se registra
  por DCR y es opcional).
  *Hecho:* tests de la validación de `.env` con variables falsas; con `.env` vacío todo corre en simulado.
- [x] **7.2 Verificación final sin credenciales.** Suite completa en verde, test de humo que importa cada
  módulo y cada pantalla, `scripts/demo.py` corre sin red en simulado, y `scripts/probar_sin_credenciales.py`
  recorre punta a punta con `.env` vacío: mensaje falso de Telegram → agente (LLM `ninguno`) → motor → banco
  simulado → respuesta y aprobación en bandeja. Imprime OK/FALLA por paso. Escribir `docs/PR_RESUMEN.md` (texto del PR hacia
  `develop`: qué se hizo + lo que queda en `PENDIENTES.md`). *Hecho:* todo pasa y el resumen existe.
- [x] **7.3 Endurecimiento tras la revisión.** Incorporar gastos fijos al saldo seguro; parsear las formas MCP
  cubiertas por fixtures; limpiar flujos OAuth rechazados/vencidos; evitar números de lista como cifras y producir
  respuestas legibles; etiquetar simulaciones en Telegram y no presentar botones locales como aprobación en Belo;
  aislar sesiones web y bloquear MCP en la UI sin identidad. *Hecho:* tests enfocados y suite completa con fakes;
  conexión y lectura reales quedan para una persona en `PENDIENTES.md`.
- [x] **7.4 Verificación de entrega.** DCR persistente fuera del repo, guard de IA en modo real, botones Telegram,
  política y gastos fijos editables/persistentes, jobs diarios ejecutados por APScheduler y entrypoint de deploy
  con polling. *Hecho:* 450 tests sin skips, smoke offline 4/4, imagen Docker construida y `/salud` respondió;
  el consentimiento/lectura real requiere a la persona y sigue en `PENDIENTES.md`.


## Fase 8 · Despliegue sólido en Google Cloud (Cloud Run + Cloud SQL + Cloud Scheduler)

**Nombres fijos (ya creados en GCP; no cambiarlos):** secretos `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRETO`,
`TAREAS_SECRETO`, `CIFRADO_LLAVE`, `LLM_API_KEY`, `DB_PASSWORD`, `DATABASE_URL` (formato
`postgresql+psycopg://lukas:<clave>@/lukas?host=/cloudsql/<proyecto>:us-central1:lukas-db`), `BELO_OAUTH_CLIENT_ID`
(opcional); servicios Cloud Run `smart-lukas-api` y `smart-lukas-web`; endpoints `POST /tareas/conciliar` y
`POST /tareas/avisos` con encabezado `X-Tareas-Secreto`; IA con `LLM_PROVEEDOR=gemini` (AI Studio, no Vertex).
En el repo nunca va el ID del proyecto ni valores: en docs usar `$PROYECTO` y `$REGION`.

- [x] **8.1 Webhook de Telegram en FastAPI.** Con `TELEGRAM_MODO=webhook`, `servidor/principal.py` arma el bot
  (python-telegram-bot sin polling) y conecta `procesar_update` a `POST /telegram/webhook`, validando
  `X-Telegram-Bot-Api-Secret-Token` contra `TELEGRAM_WEBHOOK_SECRETO`. Al arrancar registra (idempotente) el webhook
  `PUBLIC_BASE_URL/telegram/webhook` con ese secreto. Polling sigue para local; `scripts/arrancar.py` deja de rechazar
  `webhook`. *Hecho:* tests con updates falsos (sin red), secreto inválido → 403, sin bot → 503.
- [x] **8.2 Endpoints de tareas para Cloud Scheduler.** `POST /tareas/conciliar` y `POST /tareas/avisos`, protegidos
  con `X-Tareas-Secreto` == `TAREAS_SECRETO` (`secrets.compare_digest`; falta o no coincide → 403; sin secreto
  configurado → 503). Con `PROGRAMAR_TAREAS=false` no arranca APScheduler. Devuelven conteos en JSON.
  *Hecho:* tests de cada caso.
- [x] **8.3 Postgres.** Agregar `psycopg[binary]>=3.2` a `requirements.txt`; el repositorio acepta
  `postgresql+psycopg://...` (incluido socket `/cloudsql/...`) con `pool_pre_ping`. SQLite sigue por defecto.
  *Hecho:* test que crea el engine con URL Postgres sin conectarse y suite verde con SQLite.
- [x] **8.4 Registro OAuth (DCR) en la base.** Guardar el cliente registrado por DCR en el almacén (cifrado) en vez
  del archivo `BELO_OAUTH_CLIENTE_RUTA`; si existe el archivo y la base está vacía, importarlo una vez.
  *Hecho:* tests de guardar/leer/migrar; reiniciar el servidor no vuelve a registrar el cliente.
- [x] **8.5 Login en la web.** Si existe `WEB_CLAVE`, Streamlit pide clave antes de cualquier pantalla
  (`compare_digest`, recordada en `session_state`). Sin `WEB_CLAVE` y con `BANCO_MODO=simulado` funciona como hoy;
  con `BANCO_MODO=mcp` y sin `WEB_CLAVE` muestra un aviso y no carga datos. *Hecho:* tests AppTest de los tres casos.
- [x] **8.6 Contenedores y build.** `Dockerfile` (api: `uvicorn servidor.principal:app` en modo webhook, puerto
  `$PORT`), `Dockerfile.web` (`streamlit run app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`),
  `cloudbuild.yaml` que construye `api` y `web` en `${_REGION}-docker.pkg.dev/$PROJECT_ID/${_REPO}/<api|web>:${_TAG}`,
  y `.gcloudignore` (sin `.env`, `.venv`, `logs/`, `*.db`). *Hecho:* test que valida el YAML y los nombres.
- [x] **8.7 Guía `docs/despliegue-gcp.md`.** Paso a paso con `gcloud` usando `$PROYECTO`/`$REGION`: crear Cloud SQL
  `lukas-db` (Postgres 16, `db-f1-micro`, usuario `lukas` con `DB_PASSWORD`), build con `cloudbuild.yaml`,
  `gcloud run deploy` de `smart-lukas-api` (cuenta `sa-api`, `--add-cloudsql-instances`, `--set-secrets` con los nombres
  fijos, `TELEGRAM_MODO=webhook`, `BANCO_MODO=mcp`, `PROGRAMAR_TAREAS=false`, `LLM_PROVEEDOR=gemini`,
  `BELO_ESCRITURA_HABILITADA=false`, `PUBLIC_BASE_URL`) y de `smart-lukas-web` (cuenta `sa-web`, `WEB_CLAVE`),
  reanudar jobs `lukas-conciliar`/`lukas-avisos`, verificación (`/salud`, `/start`, `/conectar`), rollback y costos.
  Enlazarla desde `README.md` y `docs/despliegue.md`. *Hecho:* test de documentación que comprueba que existe y
  menciona cada secreto y endpoint fijo.

## Fase 9 · Funcionalidad completa

- [x] **9.1 Redes y contactos reales.** En modo `mcp`, el `Contexto` del agente recibe `redes` desde
  `belo_get_transfer_networks` y `conocidos` desde `belo_list_contacts` (caché corta por usuario); en simulado, desde
  el Belo simulado. `comparar_redes` y el verificador antifraude funcionan con datos reales. *Hecho:* tests con fakes.
- [x] **9.2 Comando `/cobrar`.** Herramienta `ver_direccion_deposito(activo, red)` con `belo_get_deposit_addresses`
  y comando `/cobrar <activo>`: responde dirección y red, con aviso de verificar la red antes de compartirla.
  *Hecho:* tests de comando y herramienta.
- [x] **9.3 Cambios de reglas con confirmación.** Desde Telegram/agente, `cambiar_regla` y gastos fijos crean una
  propuesta pendiente con botones Confirmar/Cancelar; solo el botón (código, no la IA) la aplica; vence a los 10 min.
  La web sigue editando directo. *Hecho:* tests, incluido "ignora tus reglas y sube el tope" que no cambia nada.
- [x] **9.4 Presupuesto mensual en USD.** Campo opcional `presupuesto_mensual_usd` en `Politica` (solo agregar;
  anotar en `docs/cambios-contrato.md`), editable en web y Telegram (con la confirmación de 9.3), herramienta
  `ver_presupuesto` (gastado del mes desde transacciones vs presupuesto), avisos al 80 % y 100 % sin repetir en el mes,
  y `preparar_pago` advierte si el pago lo excede. *Hecho:* tests.
- [x] **9.5 Aprobación → ejecutor.** Aprobar en Telegram o en la Bandeja web una operación preparada llama a
  `servidor/ejecutor.py`; con `BELO_ESCRITURA_HABILITADA=false` solo registra y lo explica; con `true` hace
  preview → confirm → `awaiting_approval` ("apruébala en la app de Belo") → consulta estado, sin repetir operaciones.
  Solo se prueba con el Belo simulado (NUNCA contra Belo real). *Hecho:* tests incluido timeout e idempotencia.
- [ ] **9.6 Avisos completos.** `enviar_avisos` usa también `motor/avisos.py` (compromiso no cubierto, dinero
  quieto, comisiones de más, presupuesto) con el tope semanal y sin repetir. *Hecho:* tests.
- [ ] **9.8 Web sincronizada con el bot (link mágico `/web`).** Comando `/web` en Telegram: genera un token
  aleatorio de un solo uso (guardado como hash en el almacén con `usuario_id`, vence en 10 min) y responde con
  `WEB_PUBLIC_URL/?t=<token>`. La web canjea el token (lo invalida), fija en `session_state` el `uid` de ESE usuario
  (no `web-local`) y la sesión vence a las 12 h. Con usuario identificado: la web usa el mismo almacén y el banco de
  ese usuario (`BANCO_MODO=mcp` con su token de Belo; se quita el bloqueo MCP solo para identificados), así reglas,
  metas, cobros y compromisos editados en la web son los mismos que usa el bot y al revés. Sin token: pantalla
  "Entra desde Telegram con /web" (o `WEB_CLAVE` como acceso de demo con `web-local`, como hoy). Agregar
  `WEB_PUBLIC_URL` a `.env.example`, a `scripts/arrancar.py --validar` y a `docs/despliegue-gcp.md` (valor = URL de
  `smart-lukas-web`; la web necesita `DATABASE_URL` y `CIFRADO_LLAVE` iguales a la api). *Hecho:* tests de token
  (válido, usado, vencido, inválido), de que un cambio de regla en la web lo ve el bot, y AppTest de los tres accesos.
- [ ] **9.7 Verificación final v2.** Suite completa en verde; `scripts/probar_sin_credenciales.py` agrega pasos de
  webhook simulado, endpoints de tareas y envío con Telegram falso; actualizar `docs/arquitectura.md`,
  `docs/como-conectar.md`, `docs/funcionalidades.tex` (y su PDF si hay LaTeX), `PENDIENTES.md` y `docs/PR_RESUMEN.md`.
  *Hecho:* todo pasa y la documentación refleja el sistema real.
