# motor/

Reglas y cuentas deterministas.

| Archivo | Qué hace |
|---|---|
| `politica.py` / `politica.yaml` | Carga, guarda y modifica la política del usuario. |
| `rutas.py` | Calcula las 3 rutas de conversión (A/B/C). |
| `decisor.py` | Veredicto: `auto`, `requiere_aprobacion` o `bloqueada`. |
| `explicador.py` | Explicaciones simples (plantillas; IA opcional solo con datos simulados); extracción de cifras para la verificación numérica del agente. |
| `saldo_seguro.py` | `calcular_saldo_seguro()`: libre vs comprometido por horizonte, incluidos gastos fijos recurrentes; cobros solo como estimado; colchón, impuestos y escenarios; indeterminable sin tasa. |
| `cobrador.py` | `registrar_cobro()`, `conciliar()` (total/parcial/excedente/vencido/pendiente contra `Deposito`), `redactar_recordatorio()` (solo texto, no envía). |
| `metas.py` | `gastos_por_categoria()`, `evaluar_meta()` (sale del saldo libre o de recortes; imposible con motivo), `cambiar_regla()` y `cambiar_gastos_fijos()` validadas y versionadas en el almacén. |
| `presupuesto.py` | `estado_presupuesto()` (gastado del mes observado vs `presupuesto_mensual_usd`), `umbral_alcanzado()` (80/100 %), `excede()`. |
| `cambios_pendientes.py` | `proponer()` valida y deja pendiente un cambio de regla/gasto fijo; `resolver()` (solo desde el botón) lo aplica, cancela o vence a los 10 min; un solo uso. |
| `redes.py` | `elegir_red()` (más barata dentro de límite y redes permitidas), `comision_pagada_de_mas()` sobre el historial. |
| `verificador.py` | `verificar_destinatario()`: APTO / SOSPECHOSO / BLOQUEADO (nuevo, dirección cambiada, lista negra) con motivo. |
| `reportes.py` | `generar_excel()` (hojas Resumen, Ingresos por cliente, Gastos, Comisiones, Metas) y `generar_word()` (resumen narrativo) desde `DatosReporte`. |
| `avisos.py` | `generar_avisos()`: cobro vencido, compromiso cubierto o no, dinero quieto vs bóveda, comisión de más; tope semanal, sin repetir, con fuente. |
| `backtest.py` | Qué ruta habría ganado cada mes. |

- **Depende de:** `core`. **La usan:** `ui/`, `aprobaciones/`. **Tests:** `tests/test_motor.py`, `tests/test_saldo_seguro.py`, `tests/test_cobrador.py`, `tests/test_metas.py`, `tests/test_redes_verificador.py`, `tests/test_reportes.py`, `tests/test_avisos.py`, `tests/test_cambios_pendientes.py`, `tests/test_presupuesto.py`. **Estado:** real.
