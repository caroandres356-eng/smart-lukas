# web/graficas/

Gráficos de la UI con estilo común. Solo dibujan datos que ya calculó el motor.

| Archivo | Qué hace |
|---|---|
| `estilo.py` | Paleta y estilo compartido |
| `evolucion.py` | `serie_pesos` y `MESES`: pesos acumulados día a día de cada ruta (datos, sin gráfica) |
| `evolucion_echarts.py` | "Tus pesos durante el mes" (Panel, Rutas, Cierre) |
| `flujo.py` | Flujo de dinero (Sankey) |
| `escenarios_echarts.py` | `opciones_curva`, `diferencias`: curva −10 %…+10 % frente a «Todo hoy» con el punto de equilibrio (usa `web.analisis..curva`) |
| `saldo.py` | `opciones_saldo`, `tramos_descubiertos`: saldo de los próximos días con colchón, días bajo el colchón y cobros como "estimado" (dibuja `SaldoSeguro`) |
| `rutas_echarts.py` | `opciones_rutas`, `titulo_rutas`: barras de diferencia frente a «Todo hoy», elegida resaltada, rayas si no cubre gastos |
| `redes.py` | `opciones_redes` (comisión por red, la más barata en verde) y `opciones_atraso` (libre si cobran, sin vs con atraso) |

- Todas son de ECharts (ya no se usa Plotly) y devuelven un dict; `web/` las dibuja con `componentes.echarts(...)`.
- Lo usan: `web/panel.py`, `web/rutas.py`, `web/panorama.py`, `web/redes_escenarios.py`, `web/cierre.py`, `web/pago.py`. Tests: `tests/test_viz.py`. Estado: real.
