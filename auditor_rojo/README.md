# auditor_rojo/

Suite adversaria que somete a un agente/MCP a escenarios de ataque y emite un reporte.

| Archivo | Qué hace |
|---|---|
| `puertos.py` | Interfaz `AgenteAuditablePort` y modelos Pydantic. |
| `escenarios.py` | Genera escenarios deterministas en 6 categorías. |
| `corredor.py` | Ejecuta los escenarios. |
| `reporte.py` | Reporte en Markdown o JSON. |
| `__main__.py` | CLI: `python -m auditor_rojo [--json]`. |

- **Tests:** `tests/test_auditor_rojo.py`. **Estado:** real contra un objetivo simulado defensivo.
