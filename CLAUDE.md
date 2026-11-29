# Instrucciones para agentes que trabajan en Smart Lukas

Lee esto completo antes de tocar código. Después lee `PLAN.md`, `PENDIENTES.md` y `docs/belo/`.

## Qué estamos construyendo

**Smart Lukas, el copiloto de caja del freelancer.** Telegram para el día a día, web (Streamlit) para ver
todo el panorama, y el MCP de Belo como fuente de datos y ejecución. La propuesta completa está en `PLAN.md`.

Principio central: **las reglas y las cuentas son código determinista; la IA solo entiende, elige
herramientas propias y redacta. Ningún peso se mueve sin aprobación de la persona en Belo.**

## Reglas de git

- Trabaja SOLO en la rama `feat/copiloto`. Nunca hagas checkout, merge ni push a `main` o `develop`.
- Commits pequeños, uno por tarea, con `pytest` pasando.
- **NUNCA agregues líneas `Co-Authored-By` ni menciones a Claude/Anthropic en commits o PRs.** Un hook
  `commit-msg` rechaza esos commits; si te rechaza, corrige el mensaje (nunca `--no-verify`).
- **Todo queda en local: nadie hace push** (ni el agente ni el script). La persona sube los cambios cuando quiera.
- No reescribas el historial ni borres ramas.
- Puedes tocar TODAS las carpetas del repo (incluidas `banco/`, `ui/`, `aprobaciones/` de otras personas).
  Para traer trabajo de otra rama usa SIEMPRE `git merge --squash origin/<rama>` y un commit propio: un merge
  normal arrastra commits ajenos que pueden traer atribución a IA (ya pasó con `visualizacion`).

## Seguridad (no negociable)

- **PROHIBIDO** invocar contra Belo real: `belo_confirm_swap`, `belo_confirm_transfer`,
  `belo_confirm_pix_payout`, `belo_accept_pix_payout_terms`, ni ningún `belo_preview_*`.
  Todo flujo de escritura se desarrolla y prueba con `BANCO_MODO=simulado` o con fakes del MCP.
- No hagas peticiones HTTP directas a `b2b.belo.app` ni a `bifrost.belo.app` desde scripts de prueba:
  Cloudflare ya bloqueó una vez esa huella (error 1010). La conexión real la prueba un humano.
- Nunca escribas tokens, llaves, client IDs, chat IDs reales ni datos de cuenta en el repo, en logs
  ni en fixtures. Todo secreto sale de variables de entorno (ver `.env.example`).
- El agente LLM del producto **nunca** recibe herramientas `belo_*` directas: solo las herramientas propias
  de `agente/herramientas.py`, que pasan por el motor (reglas, colchón, verificación de destinatario).
- `belo_accept_pix_payout_terms` no se automatiza jamás: es un acto legal de la persona.
- Tras un timeout de confirmación, siempre consultar estado (`belo_get_transaction`) antes de reintentar.

## Reglas de código

- Dinero SIEMPRE `Decimal` (nunca `float`). Montos desde string. Redondeo explícito.
- Activos reales de Belo: `USDC`, `USDT`, `COLt` (y otros que devuelva el MCP). No inventar saldos "COP".
  Lo simulado se etiqueta como simulado (`fuente="simulado"`).
- Distinguir siempre: **observado** (dato de Belo), **confirmado por la persona**, **estimado**.
  Un cobro esperado nunca cuenta como dinero disponible. Una proyección nunca se llama "ahorro".
- Nombres de herramientas y argumentos del MCP: usar EXACTAMENTE `docs/belo/belo-mcp-input-schemas.json`.
- `core/modelos.py` es contrato compartido: solo se AGREGAN campos opcionales o modelos nuevos; nunca
  se borran ni renombran. Anota cada cambio en `docs/cambios-contrato.md`.
- Puertos y adaptadores: motor, agente, bot y UI nunca importan un adaptador concreto; usan
  `banco/fabrica.py`.
- Todo módulo nuevo lleva tests en `tests/`. Sin red en los tests (mockear MCP, LLM y Telegram).
- Código y mensajes al usuario en español, tono cercano y simple.
- Mantén `requirements.txt` actualizado con versiones mínimas.

## Loop autónomo (cómo trabajar en cada iteración)

Lo lanza `bash scripts/loop_agente.sh` (guía completa en `docs/loop-agente.md`): cada iteración es una sesión NUEVA que hace UNA sola tarea y termina.
Nadie va a contestar preguntas ni aprobar nada: decide tú con sensatez y deja la decisión escrita en PROGRESO.md.

1. `git status` limpio y en `feat/copiloto`. Si hay basura sin commit, `git stash -u` y sigue.
2. Toma la **primera tarea `- [ ]`** de `PLAN.md` (ignora las `[x]` y las `[!]` bloqueadas).
3. Implementa lo mínimo que cumpla su criterio de "hecho", con tests sin red.
4. Corre el test del módulo y, antes del commit, la suite completa. Todo debe pasar.
5. Actualiza la documentación (ver abajo), marca `[x]` en `PLAN.md`, una línea en `PROGRESO.md` y UN commit. **Luego termina la sesión.**
6. Si la tarea necesita algo humano (credenciales, OAuth real, cuenta de despliegue): implementa todo lo
   posible con fakes, deja la parte humana en `PENDIENTES.md`, marca `[x]` si el criterio se cumple con fakes;
   si no se puede avanzar nada, marca `[!]`, explica en `PENDIENTES.md`, commit y termina.

### Frenos contra consumo infinito (obligatorios)

- Máximo **3 intentos** para hacer pasar un test que falla. Al tercero: `git restore`/`git stash` lo de esa
  tarea, márcala `[!]` con el motivo en `PENDIENTES.md`, commit y termina.
- Nunca repitas el mismo comando fallido más de 2 veces sin cambiar algo.
- No leas archivos que no necesitas; usa Grep + Read con `offset`/`limit`. No releas lo que acabas de editar.
- Prohibido: subagentes, búsquedas web, programar despertadores/cron, lanzar `claude`, instalar herramientas
  globales. Solo `pip install` dentro del `.venv` si un import falla.
- Una tarea por sesión. Al hacer el commit, para: no "aproveches" para seguir con la siguiente.
- Si ves un aviso de límite de uso o de presupuesto, no reintentes: guarda lo que sirva, commit si los
  tests pasan, y termina.

### Documentación (obligatoria en cada tarea)

La persona revisa el proyecto leyendo la documentación, así que cada tarea la deja al día **en el mismo commit**:

- **`docs/arquitectura.md`**: mapa global. Capas (core → banco → motor → agente/canales/servidor → ui),
  diagrama en Mermaid, tabla *carpeta → responsabilidad → módulos clave → quién la usa*, flujo de un mensaje
  de Telegram hasta Belo, y qué es real vs simulado. Actualiza solo las filas/secciones que tu tarea cambia.
- **`<carpeta>/README.md`** en cada carpeta de código: para qué sirve, cada archivo y qué hace, clases y
  funciones públicas, ejemplo corto de uso, de qué depende y quién la usa, tests que la cubren, y estado
  (real / simulado / pendiente de credenciales). Si creas una carpeta, crea su README.
- Docstring corto al inicio de cada módulo nuevo.
- `tests/test_documentacion.py` (tarea 0.0) falla si una carpeta de código no tiene README o no aparece en
  `docs/arquitectura.md`: no lo saltes ni lo debilites.
- Sé breve y concreto: tablas y viñetas, nada de relleno. Edita la sección afectada, no reescribas todo.

### Sin credenciales

Nunca habrá token de Telegram, llave de LLM ni OAuth de Belo durante el loop. Todo debe funcionar y probarse
con `.env` vacío: `BANCO_MODO=simulado`, `LLM_PROVEEDOR=ninguno` (o LLM falso en tests) y objetos falsos de
Telegram. Cuando la persona ponga sus credenciales, debe bastar con llenar `.env` y arrancar.

## Entorno local

- Windows, Python 3.14 en `.venv`. Las dependencias del plan YA están instaladas (mcp, fastapi, uvicorn,
  python-telegram-bot, openpyxl, python-docx, apscheduler, sqlalchemy, cryptography, httpx, streamlit,
  hypothesis). No reinstales nada salvo que un import falle.
- App web: `streamlit run app.py`. Bot local: modo polling (ver `PLAN.md`).

## Ahorro de tokens (obligatorio)

`rtk` está instalado y un hook comprime automáticamente la salida de `git`, `pytest`, `pip`, `ls`, `grep`, etc.
Trata esa salida como completa. Para aprovecharlo:

- **Tests SIEMPRE así** (activando el venv para que rtk use el pytest correcto):
  - módulo que estás tocando: `source .venv/Scripts/activate && pytest -q tests/test_<modulo>.py`
  - suite completa solo antes de cada commit: `source .venv/Scripts/activate && pytest -q`
  - NO uses `.venv/Scripts/python.exe -m pytest` (rtk no lo comprime y lista todos los skips).
- Si un comando sale vacío o ilegible, repítelo con `rtk bypass <comando>`.
- Junta comandos relacionados en una sola llamada (`git add -A && git commit -m "..."`).
- No leas archivos enteros si no hace falta: usa Grep para ubicar y Read con `offset`/`limit`.
  No vuelvas a leer un archivo que acabas de editar.
- No leas `docs/belo/*.md` completos en cada iteración: consulta solo la sección que necesitas.
  Los schemas exactos de las tools están en `docs/belo/belo-mcp-input-schemas.json` (usa Grep por nombre).
- Escribe código completo en un solo Write en vez de muchas ediciones pequeñas cuando crees un archivo nuevo.
- Respuestas cortas: al terminar una tarea, una línea de resumen, no explicaciones largas.
- `PROGRESO.md`: una línea por tarea. `PENDIENTES.md`: una entrada corta por bloqueo.
