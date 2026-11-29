# analisis/

Escenarios del dólar para la UI. No calcula pesos: arma históricos hipotéticos y reutiliza `motor.rutas.calcular_rutas`.

| Archivo | Qué hace |
|---|---|
| `escenarios.py` | `historico_escenario`, `Escenario`, `escenarios(...)`, `escenario_en(...)` (un %), `curva(...)` (de −10 % a +10 %), `punto_equilibrio(...)` |

- Depende de: `core`, `motor.rutas`. Lo usan: `ui/redes_escenarios.py`, `viz/escenarios.py`, `viz/escenarios_echarts.py`.
- Tests: `tests/test_analisis.py`. Estado: real (cálculo determinista; es un escenario, nunca una promesa).
