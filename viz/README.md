# viz/

Gráficos de la UI con estilo común. Solo dibujan datos que ya calculó el motor.

| Archivo | Qué hace |
|---|---|
| `estilo.py` | Paleta y estilo compartido |
| `evolucion.py`, `evolucion_echarts.py` | Evolución del saldo |
| `flujo.py` | Flujo de dinero (Sankey) |
| `reparto.py` | Reparto por activo/meta |
| `rutas.py` | Comparación de rutas (Plotly, versión anterior; solo la usan las pruebas) |
| `escenarios.py` | Escenarios del dólar en barras (Plotly, versión anterior; solo la usan las pruebas) |
| `escenarios_echarts.py` | `opciones_curva`, `diferencias`: curva −10 %…+10 % frente a «Todo hoy» con el punto de equilibrio (usa `analisis.escenarios.curva`) |
| `saldo.py` | `opciones_saldo`, `tramos_descubiertos`: saldo de los próximos días con colchón, días bajo el colchón y cobros como "estimado" (dibuja `SaldoSeguro`) |
| `rutas_echarts.py` | `opciones_rutas`, `titulo_rutas`: barras de diferencia frente a «Todo hoy», elegida resaltada, rayas si no cubre gastos |
| `redes.py` | `opciones_redes` (comisión por red, la más barata en verde) y `opciones_atraso` (libre si cobran, sin vs con atraso) |

- Todas las de ECharts devuelven un dict; `ui/` las dibuja con `componentes.echarts(...)`.
- Lo usan: `ui/panel.py`, `ui/rutas.py`, `ui/panorama.py`, `ui/redes_escenarios.py`, `ui/cierre.py`, `ui/pago.py`. Tests: `tests/test_viz.py`. Estado: real.
