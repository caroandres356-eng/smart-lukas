# analisis/

Escenarios del dólar para la UI. No calcula pesos: arma históricos hipotéticos y reutiliza `motor.rutas.calcular_rutas`.

| Archivo | Qué hace |
|---|---|
| `escenarios.py` | `historico_escenario`, `Escenario`, `escenarios(...)`, `punto_equilibrio(...)` |

- Depende de: `core`, `motor.rutas`. Lo usan: `ui/rutas.py`, `viz/escenarios.py`.
- Tests: `tests/test_analisis.py`. Estado: real (cálculo determinista; es un escenario, nunca una promesa).
