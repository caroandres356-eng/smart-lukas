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
| `ejecutor.py` | `Ejecutor(banco, repo, usuario_id=, intentos=, espera_s=, dormir=).ejecutar(op, destino=None)`: preview → confirm → consulta estado con reintentos → bitácora. Respeta `BELO_ESCRITURA_HABILITADA`; idempotente por `operacion.id`; tras timeout solo consulta estado. Si la persona aún no aprueba en Belo devuelve `ok=False` (pendiente), sin mover dinero. |
| `aprobacion.py` | `guardar_operacion`, `aprobar_operacion`, `rechazar_operacion`: guarda la operación preparada y la ejecuta con `Ejecutor` solo al aprobar (botón de Telegram); sin repetir. |
| `bandeja.py` | `Bandeja`: `crear_solicitud`, `responder`, `actualizar_vencidas`, `pendientes`, `en_cola`, `historial`. Control humano antes de operaciones importantes; no ejecuta, solo devuelve `CambioPolitica`. |

- **Depende de:** `core`. **La usan:** `agente/`, `canales/`, `servidor/`, `web/`. **Tests:** `tests/test_motor.py`, `tests/test_saldo_seguro.py`, `tests/test_cobrador.py`, `tests/test_metas.py`, `tests/test_redes_verificador.py`, `tests/test_reportes.py`, `tests/test_avisos.py`, `tests/test_cambios_pendientes.py`, `tests/test_presupuesto.py`, `tests/test_bandeja.py`, `tests/test_ejecutor.py`. **Estado:** real.
