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
| `datos.py` | Lógica sin Streamlit: repo de sesión, usuario separado por sesión web, almacén→modelos, altas validadas, saldo seguro y redes de ejemplo. |
| `panorama.py` | Panorama: observado vs libre vs estimado, línea de saldo, cobros y compromisos. |
| `gestion.py` | Cobros, Compromisos y metas (editables), Reglas (`cambiar_regla`, misma validación que el bot, versiona) y Bitácora. |
| `redes_escenarios.py` | Pagos y redes (`elegir_red`) y Escenarios (variación del dólar / atraso de cobros sobre el saldo seguro). |
| `ajustes.py` | Descargas Excel/Word, estado de Belo/Telegram y avisos. |

- Etiqueta "Datos simulados" visible con banco simulado/fakes. Base: `DATABASE_URL` (SQLite local por defecto).
- Cada sesión web usa un usuario local aleatorio para no mezclar registros. No hay autenticación de identidad ni persistencia recuperable de sesión; la UI bloquea el uso de MCP y vuelve a fakes, así que no debe publicarse para varias personas ni usarse para cuentas reales hasta implementar autenticación.
- **Tests:** `tests/test_ui_pantallas.py` (AppTest por pantalla, aislamiento de sesiones y bloqueo MCP). **Estado:** simulado; redes de ejemplo hasta tener autenticación e integración web por usuario.
