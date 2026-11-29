# scripts/

Utilidades de arranque, demo y diagnóstico.

| Archivo | Qué hace |
|---|---|
| `arrancar.py` | Valida el `.env` sin imprimir valores (`--validar`) y levanta FastAPI, las tareas programadas y el bot de Telegram en local (polling). Guía: `docs/como-conectar.md`. Test: `tests/test_arrancar.py`. |
| `demo.py` | Recorre el caso Laura con datos simulados y sin red: `python scripts/demo.py`. Test: `tests/test_demo.py`. |
| `probar_sin_credenciales.py` | Prueba punta a punta con el `.env` vacío y reporta OK/FALLA por paso. Test: `tests/test_verificacion_final.py`. |
| `conectar_local.py` | Completa `/conectar` desde un computador cuando Belo devuelve a `127.0.0.1` (modo manual): reenvía el código al servidor sin copiar y pegar. Uso: `python scripts/conectar_local.py https://<url-api>`. Test: `tests/test_conectar_local.py`. |
| `verificar_conectores.py` | Diagnóstico de la configuración de los conectores. |
