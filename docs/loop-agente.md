# Loop autónomo del agente

Cómo dejar a un agente de Claude Code construyendo Smart Lukas solo, en local, sin credenciales,
sin pedirte aprobaciones y sin gastar de más.

## Resumen en 30 segundos

```bash
# Git Bash, desde la raíz del proyecto, en la rama feat/copiloto y sin cambios pendientes
MAX_ITER=3 bash scripts/loop_agente.sh      # prueba corta
bash scripts/loop_agente.sh                 # corrida completa (con los topes por defecto)
touch DETENER                               # para el loop antes de la siguiente iteración
```

- Cada iteración abre una sesión **nueva** de Claude que hace **una sola tarea** de `PLAN.md`, la prueba,
  hace commit y termina.
- **Todo queda en local.** Nadie hace push. Subes los cambios tú cuando quieras (`git push -u origin feat/copiloto`).
- No necesita token de Telegram, llave de LLM ni OAuth de Belo: todo corre en modo simulado y con fakes.

## Piezas

| Archivo | Para qué |
|---|---|
| `scripts/loop_agente.sh` | El loop: lanza una sesión por tarea y aplica todos los frenos. |
| `.claude/settings.json` | Permisos del agente: qué puede hacer sin preguntar y qué tiene prohibido. |
| `scripts/hooks/commit-msg` | Rechaza commits con atribución a IA. El script lo copia a `.git/hooks/` en cada arranque. |
| `CLAUDE.md` | Reglas del proyecto y del loop que el agente lee en cada sesión. |
| `PLAN.md` | Lista de tareas. `[ ]` pendiente, `[x]` hecha, `[!]` bloqueada. |
| `PROGRESO.md` / `PENDIENTES.md` | Bitácora de lo hecho y de lo que necesita a una persona. |
| `logs/loop/` | Salida de cada iteración (`iter_NN.jsonl`, `iter_NN.err`, `pytest_NN.txt`) y `resumen.txt`. No va a git. |
| `scripts/ver_agente.py` | Muestra en vivo y en simple lo que hace el agente. |
| `scripts/estado_loop.sh` | Foto rápida: tareas hechas/pendientes/bloqueadas, commits, gasto. |
| `docs/arquitectura.md` + `<carpeta>/README.md` | Documentación que el agente mantiene al día en cada tarea. |

## Cómo ver lo que va haciendo

| Quiero ver… | Dónde |
|---|---|
| **En vivo**, paso a paso (archivos que edita, comandos, lo que piensa) | Otra terminal: `python scripts/ver_agente.py` |
| Avance general, siguiente tarea, bloqueos, gasto | `bash scripts/estado_loop.sh` |
| Qué hizo cada iteración, costo y por qué paró | `logs/loop/resumen.txt` |
| Qué quedó hecho, en una línea por tarea | `PROGRESO.md` |
| Qué necesita a una persona | `PENDIENTES.md` y las tareas `[!]` de `PLAN.md` |
| Cómo está construido el proyecto | `docs/arquitectura.md` y el `README.md` de cada carpeta |
| El código exacto de cada tarea | `git log --oneline` y `git show <commit>` |
| Cuánto límite del plan llevas | `/usage` en Claude Code |

`ver_agente.py` solo lee los logs locales: no consume tokens. Ctrl+C lo cierra sin detener el loop.

## Documentación que mantiene el agente

En cada tarea, en el mismo commit, el agente actualiza `docs/arquitectura.md` (mapa global, capas, diagrama,
flujo de datos, real vs simulado) y el `README.md` de cada carpeta que toca (archivos, funciones públicas,
ejemplo de uso, dependencias, tests, estado). `tests/test_documentacion.py` falla si alguna carpeta queda sin
README o fuera del mapa, y como el loop se detiene cuando un test falla, la documentación no se puede saltar.

## Recomendaciones antes de dejarlo solo

- **Que el PC no se suspenda:** Configuración → Sistema → Energía → "Suspender" en *Nunca* mientras corre
  (enchufado). Si se suspende, la iteración en curso se corta por tiempo y el loop sigue al despertar.
- Lánzalo en una terminal de Git Bash propia y no la cierres; usa otra para mirar.
- Cierra las sesiones interactivas de Claude que no uses: también gastan límite.
- Primera vez: `MAX_ITER=3` y revisa antes de soltarlo del todo.

## Variables del script

| Variable | Por defecto | Qué controla |
|---|---|---|
| `MAX_ITER` | `30` | Iteraciones máximas (≈ tareas). |
| `PRESUPUESTO_USD` | `3` | Tope de costo estimado por iteración (`--max-budget-usd`). |
| `PRESUPUESTO_TOTAL_USD` | `0` (apagado) | Opcional: tope de costo estimado sumando iteraciones. Con `0` solo frena el límite del plan. |
| `TIMEOUT_MIN` | `40` | Minutos máximos por iteración. |
| `MODELO` | `sonnet` | Modelo del agente. `opus` es más fuerte pero gasta bastante más límite. |
| `SIN_AVANCE_MAX` | `2` | Iteraciones seguidas sin commit antes de detenerse. |

Ejemplo: `MAX_ITER=10 bash scripts/loop_agente.sh`

## Frenos contra consumo infinito

El loop **siempre termina**. Se detiene en cuanto pasa cualquiera de estas cosas:

1. Llega a `MAX_ITER` iteraciones.
2. (Solo si lo activas) el costo acumulado superaría `PRESUPUESTO_TOTAL_USD`.
3. Claude responde que llegaste al límite de tu plan (no reintenta).
4. Dos iteraciones seguidas sin commit nuevo.
5. No quedan tareas `[ ]` en `PLAN.md`.
6. Existe el archivo `DETENER` en la raíz.
7. Los tests fallan después de una tarea.
8. Algún commit trae atribución a IA.

Además, dentro de cada sesión: tope de costo (`--max-budget-usd`), tope de tiempo (`timeout`), máximo 3
intentos por test fallido (luego marca la tarea `[!]` y sigue con otra), y prohibido usar subagentes,
búsquedas web, despertadores/cron o lanzar otro `claude`.

## Límite de tu plan y cobros extra

**Con suscripción (Pro/Max), lo que gastas es tu límite de uso, no dinero.** Solo podrías pagar de más en
dos casos, y el loop protege los dos:

| Riesgo | Protección |
|---|---|
| **Créditos de uso encendidos** (`/usage-credits`): al pasar el límite, Claude sigue y cobra aparte. | Mantenlos **apagados**. Así, al llegar al límite Claude se detiene y no te cobra; el script lo detecta y para. Revísalo con `/usage` (debe decir *"Usage credits are off"*). |
| **`ANTHROPIC_API_KEY` en el entorno**: Claude usaría la API pagando por uso, en vez de tu plan. | El script se niega a arrancar si encuentra `ANTHROPIC_API_KEY` o `ANTHROPIC_AUTH_TOKEN`. (El `LLM_API_KEY` del `.env` del producto es otra cosa: el agente no lo usa.) |

### (Opcional) Tope propio en dólares

No hace falta: con los créditos de uso apagados, el límite del plan ya frena todo. Solo si quieres guardar parte de tu semana para otras cosas:

1. Mira `/usage` y anota el % semanal (por ejemplo 48 %).
2. Corre `MAX_ITER=3 bash scripts/loop_agente.sh`.
3. Mira otra vez `/usage` (por ejemplo 54 %) y el `acumulado≈$` en `logs/loop/resumen.txt` (por ejemplo $3).
4. Aquí $3 ≈ 6 % → $1 ≈ 2 %. Si quieres dejar un 15 % de margen y te queda 46 %, puedes gastar ~31 % ≈ $15.
5. Ejemplo: `PRESUPUESTO_TOTAL_USD=15 bash scripts/loop_agente.sh`.

Dónde ver tu uso: `/usage` en Claude Code, o claude.ai → Configuración → Uso. El límite semanal se
reinicia en la fecha que muestra `/usage`; el loop retoma donde quedó.

## Permisos del agente (`.claude/settings.json`)

**Puede sin preguntar:** leer y editar archivos del repo, correr `pytest`/`python`, `pip install` dentro del
`.venv`, `git status/diff/log/add/commit/restore/stash/fetch`, `git merge origin/visualizacion`, y comandos
básicos de archivos.

**Tiene prohibido:** cualquier `git push`; tocar `main`/`develop`; `rebase`, `reset --hard`, `--amend`,
`--no-verify`, borrar ramas, `git config`; `curl`/`wget`/`ssh`/`gh`; leer `.env`; búsquedas web; subagentes;
cron/despertadores; lanzar `claude`; herramientas MCP de Belo. Las mismas reglas valen con el prefijo `rtk`.

Como el script usa `claude -p`, lo que no está permitido **se rechaza solo**: el agente nunca se queda
esperando tu aprobación.

**Riesgo conocido:** `python` está permitido para correr tests y scripts, y técnicamente podría salir a la red.
La barrera ahí es la regla de `CLAUDE.md` que prohíbe llamar a Belo real.

## Sin atribución a IA

- `.claude/settings.json` deja vacía la atribución de commits y PRs.
- `scripts/hooks/commit-msg` rechaza mensajes con `Co-Authored-By`, `Anthropic`, `Generated with`, etc.
- El script se detiene si algún commit se cuela con atribución.

## Después de una corrida

1. `logs/loop/resumen.txt`: qué tarea hizo cada iteración, cuánto costó y por qué paró.
2. `git log --oneline -15`: los commits nuevos.
3. `PENDIENTES.md` y las tareas `[!]` de `PLAN.md`: lo que necesita a una persona o quedó bloqueado.
4. `git stash list`: si una iteración quedó a medias, sus cambios están guardados ahí (no se pierden).
5. Una tarea difícil bloqueada se puede reintentar con un modelo más fuerte:
   desmarca `[!]` → `[ ]` y corre `MODELO=opus MAX_ITER=1 bash scripts/loop_agente.sh`.

## Cuando termine todo el plan

1. Verificación sin credenciales: `python scripts/probar_sin_credenciales.py` (lo crea la tarea 7.2).
2. Pon tus credenciales en `.env` siguiendo `docs/como-conectar.md` (lo crea la tarea 7.1): token de
   Telegram, llave del LLM y client ID de OAuth de Belo.
3. Sube la rama y abre el PR hacia `develop` usando `docs/PR_RESUMEN.md` como descripción.
