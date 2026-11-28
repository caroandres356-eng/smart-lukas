# scripts/

Utilidades del loop autónomo y diagnóstico.

| Archivo | Qué hace |
|---|---|
| `loop_agente.sh` | Lanza el loop (una tarea por sesión). Ver `docs/loop-agente.md`. |
| `estado_loop.sh` | Estado del loop. |
| `ver_agente.py` | Vista en vivo del agente. |
| `_leer_resultado.py` | Lee costo/error del log stream-json. |
| `verificar_conectores.py` | Diagnóstico de conectores. |
| `hooks/` | Hooks de git (anti-atribución). |

- **Tests:** `tests/test_scripts_loop.py`. **Estado:** real.
