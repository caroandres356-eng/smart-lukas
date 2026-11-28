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
| `test_documentacion.py` | README por carpeta y `docs/arquitectura.md` |
