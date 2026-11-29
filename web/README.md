# web/

Pantallas de Streamlit; cada módulo expone `render()`. Se lanzan con `streamlit run app.py`.

## Navegación: 5 secciones con pestañas (`secciones.py`)

Arriba hay 5 secciones; dentro, un selector dibuja **solo** la pestaña elegida y la guarda en la URL (`?tab=`).

| Sección | Pestañas |
|---|---|
| Inicio | Panel · Saldo libre (Panorama) |
| Tu pago | Llega el pago · Rutas · Escenarios |
| Agente | Bandeja · Operaciones · Cierre · Bitácora |
| Tu plata | Cobros · Compromisos y metas · Pagos y redes |
| Reglas y ajustes | Política · Reglas · Reportes y ajustes |

- `SECCIONES` (el reparto), `render_seccion(ruta, pestanas)`, `segura(fn)` (aviso en vez de traceback), `subpantallas()`.
- Para agregar una pantalla: súmala a la lista de pestañas de su sección en `SECCIONES`.

| Archivo | Pantalla |
|---|---|
| `estado.py` | Estado en `st.session_state` y utilidades. |
| `pago.py` | 1 · Llega el pago. |
| `rutas.py` | 2 · Comparación de rutas (el escenario del dólar vive en Escenarios). |
| `operaciones.py` | 3 · Operaciones y veredicto. |
| `bandeja.py` | 4 · Bandeja de aprobaciones. |
| `politica.py` | 5 · Política. |
| `cierre.py` | 6 · Cierre del mes. |

- **Depende de:** `banco.fabrica`, `motor`, `aprobaciones`, `almacen`. **Estado:** funciona con banco simulado/fakes.

## Pantallas de 5.2 (sobre el almacén)

| Archivo | Qué hace |
|---|---|
| `datos.py` | Lógica de almacén: un perfil local web compartido, conversión a modelos, altas validadas, saldo seguro y redes de ejemplo. |
| `panorama.py` | Panorama: observado vs libre vs estimado, línea de saldo, cobros y compromisos. |
| `gestion.py` | Cobros, Compromisos y metas (editables), Reglas y gastos fijos mensuales (validación determinista, versionado) y Bitácora. |
| `redes_escenarios.py` | Pagos y redes (`elegir_red`) y Escenarios (variación del dólar / atraso de cobros sobre el saldo seguro). |
| `ajustes.py` | Descargas Excel/Word, estado de Belo/Telegram y avisos. |

- Etiqueta "Datos simulados" visible con banco simulado/fakes. Base: `DATABASE_URL` (SQLite local por defecto).
- Las reglas y gastos fijos persisten en `DATABASE_URL`: bajo el usuario de `/web` (compartidos con el bot) o, en demo, bajo `web-local`. No hay autenticación: mantener la web privada y no compartirla con varias personas. La UI bloquea MCP y usa fakes si `BANCO_MODO=mcp`.
- **Tests:** `tests/test_ui_pantallas.py` (AppTest por pantalla, edición/versionado persistente y bloqueo MCP). **Estado:** simulado; redes de ejemplo.
| `datos.py` | Lógica sin Streamlit: repo de sesión, usuario separado por sesión web, almacén→modelos, altas validadas (`agregar_cobro/compromiso/meta`), `monto_valido`, saldo seguro y redes de ejemplo. |
| `panorama.py` | Saldo libre: KPIs (observado / comprometido / libre / si cobran), "¿te alcanza hasta fin de mes?" (`web.graficas.`), cobros y compromisos. |
| `gestion.py` | Cobros, Compromisos y metas (editables), Reglas (`cambiar_regla`, misma validación que el bot, versiona) y Bitácora. |
| `redes_escenarios.py` | Pagos y redes (`elegir_red`) y Escenarios: ¿y si el dólar cambia? (rutas con `web.analisis.` + punto de equilibrio) y ¿y si un cobro se atrasa? (saldo seguro). |
| `ajustes.py` | Descargas Excel/Word, estado de Belo/Telegram y avisos. |

- `componentes.fila_kpis(items)`: fila de KPIs como la del Panel (misma altura, sin mayúsculas).
- Etiqueta "Datos simulados" visible con banco simulado/fakes (`estado.es_simulado()`); con `api`/`mcp` no aparece, salvo en Pagos y redes (redes de ejemplo). Base: `DATABASE_URL` (SQLite local por defecto).
- Cada sesión web usa un usuario local aleatorio para no mezclar registros. No hay autenticación de identidad ni persistencia recuperable de sesión; la UI bloquea el uso de MCP y vuelve a fakes, así que no debe publicarse para varias personas ni usarse para cuentas reales hasta implementar autenticación. La conexión real con Belo se prueba desde Telegram.
- **Tests:** `tests/test_ui_pantallas.py` (AppTest por pantalla y por pestaña de cada sección, aislamiento de sesiones y bloqueo MCP). **Estado:** simulado; redes de ejemplo hasta tener autenticación e integración web por usuario.

**Login:** `app.py` (`acceso_permitido`) primero canjea el link `?t=<token>` de `/web` en Telegram (un solo uso, 10 min; fija `uid` del usuario e `identificado`, sesión 12 h; con `BANCO_MODO=mcp` usa su banco de solo lectura). Sin token pide `WEB_CLAVE` antes de cualquier pantalla (`compare_digest`, recordada en `session_state`). Sin clave solo abre con `BANCO_MODO` banco/fakes.pysimulado; con `mcp`/`api` avisa y no carga datos. Tests: `tests/test_web_login.py`.
