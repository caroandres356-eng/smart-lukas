# aprobaciones/

Bandeja de aprobaciones: control humano antes de operaciones importantes.

| Archivo | Qué hace |
|---|---|
| `bandeja.py` | `Bandeja`: `crear_solicitud`, `responder`, `actualizar_vencidas`, `pendientes`, `en_cola`, `historial`. |

- **Usa:** `core`. **La usa:** `ui/bandeja.py`. **Tests:** `tests/test_bandeja.py`.
- **Estado:** implementada (en memoria, con Reloj inyectado); no ejecuta operaciones, solo devuelve `CambioPolitica`.
