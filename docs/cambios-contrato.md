# Cambios al contrato (`core/modelos.py`)

Solo se agregan campos/modelos; nunca se borra ni renombra.

| Fecha | Tarea | Cambio |
|---|---|---|
| 2026-11-28 | 0.3 | Nuevo tipo `Activo` (texto validado: USDC, USDT, COLt...). `Moneda` queda igual. |
| 2026-11-28 | 0.3 | Modelos nuevos: `CobroEsperado`, `Compromiso`, `Meta`, `ContactoBelo`, `RedTransferencia`, `CotizacionBelo` (id + `vence_en`), `EstadoTransaccion`. |
| 2026-11-28 | 1.3 | `Moneda` ahora también admite `USDC` y `COLt` (valores agregados; los anteriores siguen válidos) para parsear saldos del simulado alineado con Belo. |
| 2026-11-29 | 9.4 | `Politica.presupuesto_mensual_usd` (opcional, Decimal ≥ 0; 0/vacío = sin presupuesto). |
