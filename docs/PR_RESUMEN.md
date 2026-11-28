# PR `feat/copiloto` → `develop`: Smart Lukas, el copiloto de caja del freelancer

## Qué se hizo

Copiloto para freelancers: Telegram para el día a día, web (Streamlit) para el panorama, y el MCP de Belo como
fuente de datos y ejecución. **Las reglas y las cuentas son código determinista; la IA solo entiende, elige
herramientas propias y redacta. Ningún peso se mueve sin aprobación de la persona en Belo.**

| Capa | Qué quedó |
|---|---|
| `core/`, `banco/` | Contrato de modelos, puertos y adaptadores (simulado, MCP de Belo, fábrica por `BANCO_MODO`). |
| `motor/`, `analisis/` | Saldo seguro, colchón, reglas, verificación de destinatario, redes y escenarios (todo `Decimal`). |
| `agente/` | Agente con herramientas propias (nunca `belo_*`), clientes LLM (Gemini/Groq/DeepSeek/Anthropic/ninguno). |
| `canales/`, `servidor/` | Bot de Telegram (polling), servidor FastAPI (OAuth, webhook, avisos). |
| `aprobaciones/`, `ui/`, `viz/` | Bandeja de aprobaciones y 15 pantallas Streamlit. |
| `auditor_rojo/` | Ataques automáticos contra el agente (dirección cambiada, ignora reglas, cotización vencida, doble confirmación). |
| Operación | Dockerfile/Procfile/render.yaml, `scripts/arrancar.py`, `scripts/demo.py`, README y `docs/`. |

## Verificación (sin credenciales ni red)

- `pytest -q`: suite completa en verde.
- `python scripts/probar_sin_credenciales.py`: OK/FALLA por paso con `.env` vacío (importa módulos y app, demo,
  mensaje falso de Telegram → agente `ninguno` → motor → banco simulado → respuesta, y pago → bandeja).
- `python scripts/demo.py`: caso Laura en simulado.
- Nunca se llamó a Belo real; no hay secretos en el repo.

## Lo que queda (detalle en `PENDIENTES.md`)

- Token del bot de Telegram y llave del proveedor de IA en `.env`.
- Client ID OAuth de Belo y probar `/conectar` y la conexión real al MCP (riesgo Cloudflare 1010), lo hace una persona.
- Preguntas a Belo: sandbox de escrituras, scopes, monedas/rieles en Colombia, vencimiento de cotizaciones.
- Cuentas de despliegue (Railway/Render y Streamlit Cloud); entrada del bot en el contenedor.
- Validar `llm.py` con llave real; notas de voz sin transcripción.
- Pasos humanos: `docs/como-conectar.md`.
