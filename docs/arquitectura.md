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
| `motor/` | Política, rutas, decisor, saldo seguro con gastos fijos y extracción numérica | `decisor.py`, `rutas.py`, `saldo_seguro.py`, `explicador.py`, `cobrador.py`, `metas.py`, `redes.py`, `verificador.py`, `reportes.py`, `avisos.py` | ui, agente, aprobaciones |
| `aprobaciones/` | Bandeja de aprobaciones | `bandeja.py` | ui |
| `agente/` | Herramientas propias del LLM (17, validadas por el motor, nunca ejecutan dinero), verificación numérica y respuesta legible de respaldo | `herramientas.py`, `agente.py`, `llm.py`, `deepseek_cliente.py` | bot, motor |
| `canales/` | Bot de Telegram; identifica datos simulados y registra decisiones localmente sin aprobar pagos en Belo | `telegram_bot.py` | arranque local, servidor |
| `servidor/` | FastAPI: webhook de Telegram, OAuth de Belo, avisos y conciliación diarios (APScheduler), ejecutor de operaciones aprobadas | `app.py`, `tareas.py`, `ejecutor.py`, `principal.py` (entrada de producción) | despliegue (`docs/despliegue.md`) |
| `ui/` | Pantallas Streamlit agrupadas en 5 secciones con pestañas (Inicio, Tu pago, Agente, Tu plata, Reglas y ajustes); aísla datos por sesión y bloquea MCP porque aún no hay identidad/OAuth web por usuario | `secciones.py`, `panel.py`, `rutas.py`, `bandeja.py`, `gestion.py`, `redes_escenarios.py`, `datos.py` | `app.py` |
| `analisis/` | Escenarios del dólar (reutiliza `motor.rutas`) | `escenarios.py` | ui |
| `viz/` | Gráficos de la UI en ECharts (evolución, flujo, rutas, escenarios del dólar, saldo libre, redes) | `estilo.py`, `flujo.py`, `evolucion_echarts.py`, `escenarios_echarts.py`, `saldo.py` | ui |
| `auditor_rojo/` | Pruebas adversarias | `corredor.py`, `contra_agente.py` (ataques al agente) | CLI |
| `fakes/` | Dobles de prueba | `fakes.py` | tests, banco |
| `fixtures/` | Datos JSON de ejemplo | `saldos.json`, … | fakes |
| `scripts/` | Utilidades del loop y arranque con credenciales | `loop_agente.sh`, `arrancar.py` | humano |
| `tests/` | Suite pytest sin red | `test_*.py` | loop |

## Flujo de un mensaje de Telegram hasta Belo (objetivo)

Telegram → bot → OAuth de lectura por usuario → agente (elige herramienta propia) → motor (reglas, colchón, verificación) → adaptador MCP de solo lectura. Las operaciones siguen un flujo separado: se preparan en el motor y requieren consentimiento de la persona en Belo; los botones Telegram solo registran una decisión local. El flujo OAuth, incluidos rechazo y expiración, está probado con fakes; la conexión y lectura de cuenta real corresponden a una persona. La UI web no usa MCP hasta contar con identidad y OAuth web por usuario.

## Real vs simulado

| Pieza | Estado |
|---|---|
| Motor, bandeja, UI | Real (sobre datos simulados) |
| Banco | Simulado (`BANCO_MODO=simulado`) |
| Belo MCP | Adaptador OAuth de solo lectura probado con servidor falso; sin conexión real ni lectura de datos de una cuenta. Consentimiento real pendiente de una persona. |
| TRM | Real vía Socrata, con caché |
| LLM | Plantillas; DeepSeek pendiente de llave |
