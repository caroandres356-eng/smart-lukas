# ui/

Pantallas de Streamlit; cada módulo expone `render()`. Se lanzan con `streamlit run app.py`.

| Archivo | Pantalla |
|---|---|
| `estado.py` | Estado en `st.session_state` y utilidades. |
| `pago.py` | 1 · Llega el pago. |
| `rutas.py` | 2 · Comparación de rutas. |
| `operaciones.py` | 3 · Operaciones y veredicto. |
| `bandeja.py` | 4 · Bandeja de aprobaciones. |
| `politica.py` | 5 · Política. |
| `cierre.py` | 6 · Cierre del mes. |

- **Depende de:** `banco.fabrica`, `motor`, `aprobaciones`, `almacen`. **Estado:** funciona con banco simulado/fakes.

## Pantallas de 5.2 (sobre el almacén)

| Archivo | Qué hace |
|---|---|
| `datos.py` | Lógica sin Streamlit: repo de sesión, almacén→modelos, altas validadas (`agregar_cobro/compromiso/meta`), `monto_valido`, saldo seguro y redes de ejemplo. |
| `panorama.py` | Panorama: observado vs libre vs estimado, línea de saldo, cobros y compromisos. |
| `gestion.py` | Cobros, Compromisos y metas (editables), Reglas (`cambiar_regla`, misma validación que el bot, versiona) y Bitácora. |
| `redes_escenarios.py` | Pagos y redes (`elegir_red`) y Escenarios (variación del dólar / atraso de cobros sobre el saldo seguro). |
| `ajustes.py` | Descargas Excel/Word, estado de Belo/Telegram y avisos. |

- Etiqueta "Datos simulados" visible con banco simulado/fakes (`estado.es_simulado()`); con `api`/`mcp` no aparece, salvo en Pagos y redes (redes de ejemplo). Base: `DATABASE_URL` (SQLite local por defecto).
- **Tests:** `tests/test_ui_pantallas.py` (AppTest por pantalla). **Estado:** simulado; redes de ejemplo hasta tener MCP real.
