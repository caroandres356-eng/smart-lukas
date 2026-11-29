# viz/

Gráficos de la UI con estilo común. Solo dibujan datos que ya calculó el motor.

| Archivo | Qué hace |
|---|---|
| `estilo.py` | Paleta y estilo compartido |
| `evolucion.py`, `evolucion_echarts.py` | Evolución del saldo |
| `flujo.py` | Flujo de dinero (Sankey) |
| `reparto.py` | Reparto por activo/meta |
| `rutas.py` | Comparación de rutas |
| `escenarios.py` | Escenarios del dólar (usa `analisis/`) |

- Lo usan: `ui/panel.py`, `ui/rutas.py`. Tests: `tests/test_viz.py`. Estado: real.
