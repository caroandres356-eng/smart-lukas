# PR `feat/copiloto` → `develop`: Smart Lukas, el copiloto de caja del freelancer

## Qué se hizo

Copiloto para freelancers: Telegram para el día a día, web (Streamlit) para el panorama, y el MCP de Belo como
fuente de datos y ejecución. **Las reglas y las cuentas son código determinista; la IA solo entiende, elige
herramientas propias y redacta. Ningún peso se mueve sin aprobación de la persona en Belo.**

| Capa | Qué quedó |
|---|---|
| `core/`, `banco/` | Contrato de modelos, saldo/transacciones MCP parseados desde respuestas de fixtures, OAuth MCP de solo lectura y adaptadores simulados. |
| `motor/`, `analisis/` | Saldo seguro con gastos fijos, colchón, reglas, verificación numérica, destinatarios, redes y escenarios (todo `Decimal`). |
| `agente/` | Agente con herramientas propias (nunca `belo_*`), salida de respaldo en español y clientes LLM (Gemini/Groq/DeepSeek/Anthropic/ninguno). |
| `canales/`, `servidor/` | Bot de Telegram con menú de botones; FastAPI, polling, OAuth por DCR y jobs diarios probados con fakes. |
| `aprobaciones/`, `ui/`, `viz/` | Bandeja de aprobaciones y 15 pantallas Streamlit. |
| `auditor_rojo/` | Ataques automáticos contra el agente (dirección cambiada, ignora reglas, cotización vencida, doble confirmación). |
| Operación | Dockerfile/Procfile/render.yaml con volumen persistente, `scripts/arrancar.py`, `scripts/demo.py`, README y `docs/`. |

## Verificación (sin credenciales ni red)

- `pytest -q`: **425 pasaron, 14 omitidos** (los omitidos requieren credenciales reales de Belo).
- `python scripts/probar_sin_credenciales.py`: **4/4 OK** con `.env` vacío (importa módulos y app, demo,
  mensaje falso de Telegram → agente `ninguno` → motor → banco simulado → respuesta, y pago → bandeja).
- `python scripts/demo.py`: caso Laura y redes identificadas como simuladas.
- Nunca se llamó a Belo real ni se consultó una cuenta; no hay secretos en el repo.

## Lo que queda (detalle en `PENDIENTES.md`)

- Token del bot de Telegram y llave del proveedor de IA en `.env`.
- Configurar URL pública y llave Fernet, consentir el OAuth DCR y probar `/conectar` más lecturas reales del MCP; una persona autoriza solo lectura. No se requiere API de developer ni client ID manual.
- Preguntas a Belo: sandbox de escrituras, scopes, monedas/rieles en Colombia, vencimiento de cotizaciones.
- Cuentas de despliegue (Railway/Render y Streamlit Cloud); entrada del bot en el contenedor.
- Validar `llm.py` con llave real; para Anthropic configurar `LLM_MODELO`; notas de voz sin transcripción.
- Identidad/autenticación web: la UI persiste un perfil `web-local` compartido y bloquea MCP; no está autenticada, debe mantenerse privada y no usar cuentas reales.
- Pasos humanos: `docs/como-conectar.md`.
