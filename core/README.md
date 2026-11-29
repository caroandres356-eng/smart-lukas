# core/

Contrato compartido. Solo se agregan campos/modelos; nunca se borran ni renombran (anotar en `docs/cambios-contrato.md`).

| Archivo | Qué hace |
|---|---|
| `modelos.py` | Modelos de datos (dinero en `Decimal`); `Activo` y modelos del copiloto (`CobroEsperado`, `Compromiso`, `Meta`, `ContactoBelo`, `RedTransferencia`, `CotizacionBelo`, `EstadoTransaccion`). Cubierto por `tests/test_modelos_activos.py`. |
| `puertos.py` | Interfaces `BancoPort`, `MercadoPort`, `Reloj`. |

- **La usan:** todas las carpetas. **Tests:** `tests/test_core.py`. **Estado:** real.
