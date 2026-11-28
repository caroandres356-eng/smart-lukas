# agente/

Capa de IA: solo entiende y redacta. Nunca calcula ni mueve dinero.

| Archivo | Qué hace |
|---|---|
| `__init__.py` | Paquete de adaptadores/puertos de agentes LLM. |
| `herramientas.py` | `Herramientas(Contexto)`: 17 herramientas propias con schema JSON (`definiciones()`), `ejecutar(nombre, args)` → dict JSON; registra en bitácora. `preparar_pago`/`preparar_conversion` solo preparan (colchón, límites, verificador); nunca ejecutan. |
| `deepseek_cliente.py` | Esqueleto del cliente DeepSeek (`DEEPSEEK_API_KEY`); sin llave lanza `NotImplementedError`. |

- **Uso:** `Herramientas(Contexto(repo=repo, usuario_id=1, banco=banco)).ejecutar("ver_saldo_seguro", {})`
- **Depende de:** `motor/*`, `almacen`, `core`. **La usan:** `motor/explicador.py` (cliente), futuro bot/agente.
- **Tests:** `tests/test_herramientas.py`, `tests/test_motor.py`.
- **Estado:** `herramientas.py` real (probado con fakes); cliente DeepSeek es esqueleto pendiente de credenciales; faltan 3.2 y 3.3.
