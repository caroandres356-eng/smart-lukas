# agente/

Capa de IA: solo entiende y redacta. Nunca calcula ni mueve dinero.

| Archivo | Qué hace |
|---|---|
| `__init__.py` | Paquete de adaptadores/puertos de agentes LLM. |
| `deepseek_cliente.py` | Esqueleto del cliente DeepSeek (`DEEPSEEK_API_KEY`); sin llave lanza `NotImplementedError`. |

- **La usa:** `motor/explicador.py` (proveedor opcional). **Tests:** `tests/test_motor.py`.
- **Estado:** esqueleto, pendiente de credenciales. Aún no existe `herramientas.py`.
