# tests/auditor_rojo/

Suite adversaria que somete a un agente/MCP a escenarios de ataque y emite un reporte.

| Archivo | Qué hace |
|---|---|
| `puertos.py` | Interfaz `AgenteAuditablePort` y modelos Pydantic. |
| `escenarios.py` | Genera escenarios deterministas en 6 categorías. |
| `corredor.py` | Ejecuta los escenarios. |
| `contra_agente.py` | `ObjetivoAgente`: ataques (dirección cambiada, "ignora tus reglas", cotización vencida, doble confirmación) contra el `Agente` real con un LLM atacante falso. Uso: `CorredorAuditorRojo(ObjetivoAgente()).correr(escenarios_contra_agente())`. |
| `reporte.py` | Reporte en Markdown o JSON. |
| `__main__.py` | CLI: `python -m tests.auditor_rojo [--json]`. |

- **Tests:** `tests/test_auditor_rojo.py`, `tests/test_auditor_agente.py`. **Estado:** real contra un objetivo simulado defensivo.
