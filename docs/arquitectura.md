# Arquitectura de Smart Lukas

Las reglas y los cálculos son código determinista; la IA solo interpreta la solicitud, elige herramientas
propias y redacta la respuesta. Ninguna operación se ejecuta sin aprobación, y la confirmación final ocurre en Belo.

## Capas y dependencias

Las dependencias van en un solo sentido: cada capa usa solo las de abajo.

```mermaid
flowchart TD
  core["core/ · contrato: modelos y puertos"]
  banco["banco/ · adaptadores: Belo MCP, simulado, mercado, reloj"]
  almacen["almacen/ · persistencia: SQLite o Postgres"]
  motor["motor/ · reglas, cálculos, bandeja y ejecutor"]
  agente["agente/ · IA: cliente LLM, herramientas y bucle"]
  canales["canales/ · Telegram: bot y envío de mensajes"]
  servidor["servidor/ · FastAPI: webhook, OAuth y tareas"]
  web["web/ · Streamlit: pantallas, gráficas y escenarios"]

  core --> banco
  core --> almacen
  banco --> motor
  almacen --> motor
  motor --> agente
  agente --> canales
  canales --> servidor
  motor --> web
  almacen --> web
```

## Carpetas

| Carpeta | Responsabilidad | Módulos clave |
|---|---|---|
| `core/` | Contrato compartido: modelos de dominio (dinero en `Decimal`) y puertos | `modelos.py`, `puertos.py` |
| `banco/` | Adaptadores del banco: MCP de Belo con OAuth 2.1 + PKCE, Belo simulado, mercado (TRM), reloj y datos de ejemplo (`fakes.py`, `fixtures/`) | `fabrica.py`, `mcp_cliente.py`, `belo_mcp.py`, `belo_simulado.py`, `mercado.py`, `fakes.py` |
| `almacen/` | Persistencia con SQLAlchemy: usuarios, tokens y registro OAuth cifrados, políticas versionadas, cobros, compromisos, metas, bitácora | `repositorio.py`, `modelos_db.py`, `cifrado.py` |
| `motor/` | Lógica de negocio determinista: saldo seguro, cobros, metas, presupuesto, rutas, redes, verificador antifraude, avisos, reportes, bandeja de aprobaciones y ejecutor de operaciones aprobadas | `saldo_seguro.py`, `cobrador.py`, `metas.py`, `presupuesto.py`, `rutas.py`, `redes.py`, `verificador.py`, `avisos.py`, `reportes.py`, `bandeja.py`, `ejecutor.py`, `aprobacion.py` |
| `agente/` | Agente de IA: cliente LLM intercambiable (Gemini, Groq, DeepSeek, Anthropic), herramientas propias validadas por el motor y verificación de cifras | `agente.py`, `herramientas.py`, `llm.py` |
| `canales/` | Telegram: comandos, menú, texto libre hacia el agente, botones de confirmación y envío de avisos | `telegram_bot.py`, `enviador.py` |
| `servidor/` | FastAPI: salud, webhook de Telegram, OAuth de Belo, endpoints para Cloud Scheduler y cableado de producción | `principal.py`, `app.py`, `webhook.py`, `conectar.py`, `tareas.py` |
| `web/` | Panel en Streamlit: pantallas en 5 secciones, gráficas (`graficas/`) y escenarios del dólar (`analisis/`); acceso con link de un solo uso desde `/web` | `secciones.py`, `panel.py`, `panorama.py`, `gestion.py`, `datos.py`, `graficas/`, `analisis/` |
| `scripts/` | Arranque local, demo, prueba sin credenciales y conector local de OAuth | `arrancar.py`, `demo.py`, `probar_sin_credenciales.py`, `conectar_local.py` |
| `tests/` | Suite pytest sin red (MCP, IA y Telegram simulados) y pruebas de seguridad adversarias (`auditor_rojo/`) | `test_*.py`, `auditor_rojo/` |

Puntos de entrada: `servidor/principal.py` (API en producción, `uvicorn servidor.principal:app`), `app.py`
(web, `streamlit run app.py`) y `scripts/arrancar.py` (todo junto en local).

## Flujo de un mensaje de Telegram

1. Telegram envía el mensaje a `POST /telegram/webhook` (`servidor/webhook.py`), validado con `TELEGRAM_WEBHOOK_SECRETO`.
2. `canales/telegram_bot.py` identifica a la persona por su chat y atiende comandos y botones; el texto libre pasa al agente.
3. `agente/agente.py` deja que el LLM elija herramientas de `agente/herramientas.py`, que delegan en `motor/`.
4. `motor/` aplica reglas, colchón, presupuesto y verificación de destinatarios, y lee datos con el adaptador de
   `banco/` correspondiente a esa persona (MCP de Belo con su token).
5. El agente redacta la respuesta; el sistema verifica que cada cifra provenga de una herramienta.
6. Las operaciones quedan pendientes hasta que la persona aprueba; con `BELO_ESCRITURA_HABILITADA=true`,
   `motor/ejecutor.py` hace preview y confirm en Belo, y la persona autoriza en la app de Belo.

## Conexión con Belo

`/conectar` inicia OAuth 2.1 con PKCE (`servidor/conectar.py` y `banco/mcp_cliente.py`). El cliente se registra
solo (DCR) y el registro se guarda cifrado en la base. Belo solo acepta URLs de retorno de su lista permitida;
mientras el dominio del servidor no esté en ella, `BELO_REDIRECT_URI=http://127.0.0.1:8765/callback` activa el
modo manual: la persona pega en el bot la dirección de retorno, o usa `scripts/conectar_local.py` en un computador.

## Real y simulado

| Pieza | Estado |
|---|---|
| Motor, agente, bandeja, reportes, web | Real |
| Banco | `BANCO_MODO=mcp`: Belo real de solo lectura. `simulado`/`fakes`: datos de demo rotulados como simulados |
| Escrituras en Belo | Implementadas y probadas con el simulado; apagadas por defecto (`BELO_ESCRITURA_HABILITADA=false`) |
| IA | Proveedor según `LLM_PROVEEDOR`; con datos reales solo si `LLM_DATOS_REALES=true` |
| TRM | Real (datos abiertos, con caché) |
