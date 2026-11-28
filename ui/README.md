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

- **Depende de:** `banco.fabrica`, `motor`, `aprobaciones`. **Estado:** funciona con banco simulado/fakes.
