# Arquitectura de Smart Lukas

Capas: `core` → `banco` → `motor` → `agente`/canales/servidor → `ui`. Reglas y cuentas son código determinista; la IA solo explica.

```mermaid
flowchart TD
  core[core: modelos y puertos] --> banco[banco: adaptadores]
  core --> motor[motor: política, rutas, decisor]
  banco --> motor
  motor --> aprobaciones[aprobaciones: bandeja]
  motor --> agente[agente: LLM explica]
  aprobaciones --> ui[ui: Streamlit]
  motor --> ui
  fakes --> banco
  fixtures --> fakes
  auditor_rojo -. prueba .-> motor
```

## Carpetas

| Carpeta | Responsabilidad | Módulos clave | La usa |
|---|---|---|---|
| `core/` | Contrato: modelos y puertos | `modelos.py`, `puertos.py` | todas |
| `almacen/` | Persistencia SQLAlchemy: usuarios, tokens cifrados, políticas, cobros, metas | `repositorio.py`, `cifrado.py` | bot, agente, servidor |
| `banco/` | Adaptadores de banco, mercado y reloj; OAuth MCP solo lectura | `fabrica.py` (`obtener_banco_belo`), `simulado.py`, `belo_mcp.py`, `mcp_cliente.py` | motor, ui |
| `motor/` | Política, rutas, decisor, saldo seguro con gastos fijos y extracción numérica | `decisor.py`, `rutas.py`, `saldo_seguro.py`, `explicador.py`, `cobrador.py`, `metas.py`, `redes.py`, `verificador.py`, `reportes.py`, `avisos.py`, `presupuesto.py` | ui, agente, aprobaciones |
| `aprobaciones/` | Bandeja de aprobaciones | `bandeja.py` | ui |
| `agente/` | Herramientas propias del LLM (17, validadas por el motor, nunca ejecutan dinero), verificación numérica y respuesta legible de respaldo | `herramientas.py`, `agente.py`, `llm.py`, `deepseek_cliente.py` | bot, motor |
| `canales/` | Bot de Telegram en polling con menú visible; identifica datos simulados y registra decisiones localmente sin aprobar pagos en Belo | `telegram_bot.py` | `scripts/arrancar.py` |
| `servidor/` | FastAPI: salud y OAuth de Belo; APScheduler ejecuta conciliación y avisos diarios en `America/Bogota` | `app.py`, `tareas.py`, `ejecutor.py`, `principal.py` (fábrica FastAPI) | `scripts/arrancar.py`, despliegue |
| `ui/` | Pantallas Streamlit; persiste reglas y gastos fijos en un perfil local compartido y bloquea MCP sin identidad web | `panorama.py`, `gestion.py`, `redes_escenarios.py`, `ajustes.py`, `datos.py` | `app.py` |
| `canales/` | Bot de Telegram; identifica datos simulados y registra decisiones localmente sin aprobar pagos en Belo | `telegram_bot.py` | arranque local, servidor |
| `servidor/` | FastAPI: webhook de Telegram, OAuth de Belo, avisos y conciliación diarios (APScheduler), ejecutor de operaciones aprobadas | `app.py`, `tareas.py`, `ejecutor.py`, `principal.py` (entrada de producción) | despliegue (`docs/despliegue.md`) |
| `ui/` | Pantallas Streamlit agrupadas en 5 secciones con pestañas (Inicio, Tu pago, Agente, Tu plata, Reglas y ajustes); entra con el link de un solo uso de `/web` (usuario real, mismo almacén y banco MCP que el bot; sesión de 12 h) o con `WEB_CLAVE` (demo, `web-local`, sin MCP) (`app.py`) | `secciones.py`, `panel.py`, `rutas.py`, `bandeja.py`, `gestion.py`, `redes_escenarios.py`, `datos.py` | `app.py` |
| `analisis/` | Escenarios del dólar (reutiliza `motor.rutas`) | `escenarios.py` | ui |
| `viz/` | Gráficos de la UI en ECharts (evolución, flujo, rutas, escenarios del dólar, saldo libre, redes) | `estilo.py`, `flujo.py`, `evolucion_echarts.py`, `escenarios_echarts.py`, `saldo.py` | ui |
| `auditor_rojo/` | Pruebas adversarias | `corredor.py`, `contra_agente.py` (ataques al agente) | CLI |
| `fakes/` | Dobles de prueba | `fakes.py` | tests, banco |
| `fixtures/` | Datos JSON de ejemplo | `saldos.json`, … | fakes |
| `scripts/` | Arranque local, demo, prueba sin credenciales y conector local de OAuth | `arrancar.py`, `demo.py`, `conectar_local.py` | desarrollo |
| `tests/` | Suite pytest sin red | `test_*.py` | CI y desarrollo |

## Flujo de un mensaje de Telegram hasta Belo (objetivo)

Telegram → menú/comando → bot → OAuth de lectura por usuario → agente (elige herramienta propia) → motor (reglas, colchón, verificación) → adaptador MCP de solo lectura. El arranque de despliegue inicia polling (o, con `TELEGRAM_MODO=webhook`, recibe updates en `POST /telegram/webhook` vía `servidor/webhook.py`), FastAPI y el scheduler en un proceso. Las operaciones siguen separadas: los botones visibles son navegación y los botones de decisión solo registran localmente; nada ejecuta pagos en Belo. El flujo OAuth y las lecturas están probados con fakes; la autorización real de la app requiere consentimiento humano. La UI privada comparte una identidad local para persistir la política; no tiene autenticación y no usa MCP.

## Real vs simulado

| Pieza | Estado |
|---|---|
| Motor, bandeja, UI | Real (sobre datos simulados) |
| Banco | Simulado (`BANCO_MODO=simulado`) |
| Belo MCP | El MCP administrado por VS Code verificó lecturas reales de solo lectura; el flujo OAuth propio de la app está probado con fakes y DCR persiste fuera del repo. Falta consentimiento/lectura end-to-end con la app. No se hicieron previews ni escrituras. |
| TRM | Real vía Socrata, con caché |
| LLM | Plantillas; DeepSeek pendiente de llave |
