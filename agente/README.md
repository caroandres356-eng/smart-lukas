# agente/

Capa de IA: solo entiende y redacta. Nunca calcula ni mueve dinero.

| Archivo | Qué hace |
|---|---|
| `__init__.py` | Paquete de adaptadores/puertos de agentes LLM. |
| `herramientas.py` | `Herramientas(Contexto)`: 20 herramientas propias (incluye `ver_presupuesto`; `preparar_pago` avisa si excede el presupuesto mensual) (`cambiar_regla` y `cambiar_gasto_fijo` solo PROPONEN: quedan pendientes hasta que la persona confirme con el botón) (incluye `ver_direccion_deposito`, solo lectura, vía `Contexto.direcciones`) con schema JSON (`definiciones()`), `ejecutar(nombre, args)` → dict JSON; registra en bitácora. `preparar_pago`/`preparar_conversion` solo preparan (colchón, límites, verificador); nunca ejecutan. |
| `llm.py` | Cliente LLM agnóstico con herramientas: `crear_cliente()` según `LLM_PROVEEDOR` → `ClienteOpenAI` (gemini/groq/deepseek), `ClienteAnthropic` o `ClienteNinguno` (comandos fijos `/saldo`, `/cobros`…). `responder(system, mensajes, herramientas) → RespuestaLLM`; timeout 30 s y `ErrorLLM`. Sin llave cae a `ninguno`. |
| `agente.py` | `Agente(llm, herramientas).responder(mensaje)`: bucle LLM↔herramientas propias (máx. 5 pasos). Si la respuesta trae un número que no salió de una herramienta ni del mensaje, la descarta y resume los resultados en español; registra errores LLM sin incluir secretos. Herramienta inexistente (`belo_*`) → error sin efecto. |
| `deepseek_cliente.py` | Esqueleto del cliente DeepSeek (`DEEPSEEK_API_KEY`); sin llave lanza `NotImplementedError`. |

- **Uso:** `Herramientas(Contexto(repo=repo, usuario_id=1, banco=banco)).ejecutar("ver_saldo_seguro", {})`
- **Depende de:** `motor/*`, `almacen`, `core`. **La usan:** `motor/explicador.py` (cliente), futuro bot/agente.
- **Tests:** `tests/test_herramientas.py`, `tests/test_cambios_pendientes.py`, `tests/test_llm.py`, `tests/test_agente.py`, `tests/test_motor.py`.
- **Estado:** `herramientas.py` real (probado con fakes); cliente DeepSeek es esqueleto pendiente de credenciales; `llm.py` probado con transporte falso (no contra proveedores reales). Anthropic exige `LLM_MODELO` explícito; `Contexto.fuente_datos` etiqueta los datos simulados o de Belo.
