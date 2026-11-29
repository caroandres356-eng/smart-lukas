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
| `arrancar.py` | Valida el `.env` (sin imprimir valores; rechaza API de developer y webhook no integrado) y levanta FastAPI + APScheduler + bot Telegram por polling. Guía: `docs/como-conectar.md`. Test: `tests/test_arrancar.py`. |
| `conectar_local.py` | Conector local para `/conectar` en modo manual (`BELO_REDIRECT_URI=http://127.0.0.1:8765/callback`): escucha en ese puerto, reenvía `state`/`code` al callback del servidor y muestra el resultado, sin copiar y pegar. Uso: `python scripts/conectar_local.py https://<url-api>`. Test: `tests/test_conectar_local.py`. |
| `hooks/` | Hooks de git (anti-atribución). |

- **Tests:** `tests/test_scripts_loop.py`, `tests/test_arrancar.py`, `tests/test_verificacion_final.py`. **Estado:** arranque simulado probado; OAuth y lectura real por MCP pendientes de consentimiento humano.
