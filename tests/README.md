# tests/

Suite `pytest` sin red. Correr: `source .venv/Scripts/activate && pytest -q`.

| Archivo | Cubre |
|---|---|
| `test_core.py` | `core/` |
| `test_motor.py` | `motor/` |
| `test_bandeja.py` | `aprobaciones/` |
| `test_banco_simulado.py`, `test_contrato_banco.py`, `test_reloj_registro.py`, `test_mandatos.py`, `test_mercado_socrata.py` | `banco/` |
| `test_belo_adaptadores.py`, `test_esqueletos_conectores.py` | Adaptadores Belo |
| `test_auditor_rojo.py` | `auditor_rojo/` |
| `test_scripts_loop.py` | `scripts/` |
| `test_mcp_cliente.py` | MCP/OAuth: scopes, callback, cancelación y expiración (fakes) |
| `test_agente.py`, `test_llm.py` | Verificación de cifras, respuestas de respaldo y clientes LLM |
| `test_telegram_bot.py` | Etiqueta de datos simulados y decisiones locales no ejecutables |
| `test_ui_pantallas.py` | Pantallas, aislamiento por sesión y MCP desactivado sin identidad web |
| `test_documentacion.py` | README por carpeta y `docs/arquitectura.md` |
