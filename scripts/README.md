# scripts/

Utilidades del loop autónomo y diagnóstico.

| Archivo | Qué hace |
|---|---|
| `loop_agente.sh` | Lanza el loop (una tarea por sesión). Ver `docs/loop-agente.md`. |
| `estado_loop.sh` | Estado del loop. |
| `ver_agente.py` | Vista en vivo del agente. |
| `_leer_resultado.py` | Lee costo/error del log stream-json. |
| `verificar_conectores.py` | Diagnóstico de conectores. |
| `demo.py` | Demo del caso Laura (datos simulados, sin red): `python scripts/demo.py`. Test: `tests/test_demo.py`. |
| `probar_sin_credenciales.py` | Recorrido punta a punta con `.env` vacío, OK/FALLA por paso: `python scripts/probar_sin_credenciales.py`. Test: `tests/test_verificacion_final.py`. |
| `arrancar.py` | Valida el `.env` (solo nombres de variables) y levanta servidor + avisos + bot: `python scripts/arrancar.py [--validar]`. Guía: `docs/como-conectar.md`. Test: `tests/test_arrancar.py`. |
| `hooks/` | Hooks de git (anti-atribución). |

- **Tests:** `tests/test_scripts_loop.py`. **Estado:** real.
