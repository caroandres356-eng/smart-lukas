# motor/

Reglas y cuentas deterministas.

| Archivo | Qué hace |
|---|---|
| `politica.py` / `politica.yaml` | Carga, guarda y modifica la política del usuario. |
| `rutas.py` | Calcula las 3 rutas de conversión (A/B/C). |
| `decisor.py` | Veredicto: `auto`, `requiere_aprobacion` o `bloqueada`. |
| `explicador.py` | Explicaciones simples (plantillas; IA opcional). |
| `saldo_seguro.py` | `calcular_saldo_seguro()`: libre vs comprometido por horizonte; cobros solo como estimado; colchón, impuestos, escenarios; indeterminable sin tasa. |
| `cobrador.py` | `registrar_cobro()`, `conciliar()` (total/parcial/excedente/vencido/pendiente contra `Deposito`), `redactar_recordatorio()` (solo texto, no envía). |
| `backtest.py` | Qué ruta habría ganado cada mes. |

- **Depende de:** `core`. **La usan:** `ui/`, `aprobaciones/`. **Tests:** `tests/test_motor.py`, `tests/test_saldo_seguro.py`, `tests/test_cobrador.py`. **Estado:** real.
