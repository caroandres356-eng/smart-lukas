#!/usr/bin/env bash
# Loop autónomo y acotado del agente de Smart Lukas. Todo queda LOCAL: no hace push.
# Documentación completa: docs/loop-agente.md
#
# Cada iteración = 1 tarea de PLAN.md en una sesión NUEVA de Claude (contexto limpio = barato).
# Frenos duros contra consumo infinito y cobros:
#   - Se niega a arrancar si hay ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN en el entorno
#     (eso cobraría por uso de API en vez de usar tu plan).
#   - PRESUPUESTO_TOTAL_USD: suma el costo estimado de cada iteración y para al llegar al tope.
#   - PRESUPUESTO_USD por iteración (--max-budget-usd) y TIMEOUT_MIN por iteración.
#   - Para de inmediato si Claude responde que llegaste al límite de tu plan.
#   - MAX_ITER iteraciones como máximo.
#   - Para tras SIN_AVANCE_MAX iteraciones seguidas sin commit nuevo.
#   - Para si no quedan tareas "- [ ]", si existe el archivo DETENER, si los tests fallan
#     o si un commit trae atribución a IA.
#
# Uso (Git Bash, desde la raíz):  bash scripts/loop_agente.sh
# Variables: MAX_ITER=30 PRESUPUESTO_USD=3 PRESUPUESTO_TOTAL_USD=20 TIMEOUT_MIN=40 MODELO=sonnet
set -u
cd "$(dirname "$0")/.."

MAX_ITER="${MAX_ITER:-30}"
PRESUPUESTO_USD="${PRESUPUESTO_USD:-3}"
PRESUPUESTO_TOTAL_USD="${PRESUPUESTO_TOTAL_USD:-20}"
TIMEOUT_MIN="${TIMEOUT_MIN:-40}"
MODELO="${MODELO:-sonnet}"
SIN_AVANCE_MAX="${SIN_AVANCE_MAX:-2}"
LOGS="logs/loop"
RESUMEN="$LOGS/resumen.txt"
mkdir -p "$LOGS"

log() { echo "$*" | tee -a "$RESUMEN"; }

# --- Comprobaciones previas -------------------------------------------------
if [ -n "${ANTHROPIC_API_KEY:-}" ] || [ -n "${ANTHROPIC_AUTH_TOKEN:-}" ]; then
  echo "ALTO: hay ANTHROPIC_API_KEY o ANTHROPIC_AUTH_TOKEN en el entorno."
  echo "Con eso Claude cobraría por uso de API en vez de usar tu plan. Quítala y vuelve a intentar."
  exit 1
fi
rama=$(git rev-parse --abbrev-ref HEAD)
[ "$rama" = "feat/copiloto" ] || { echo "Debes estar en feat/copiloto (estás en $rama)."; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "Hay cambios sin commit. Haz commit o stash antes de arrancar."; exit 1; }

cp scripts/hooks/commit-msg .git/hooks/commit-msg && chmod +x .git/hooks/commit-msg

PROMPT='Eres el agente de Smart Lukas en modo autónomo. Lee CLAUDE.md (sección "Loop autónomo") y sigue sus reglas.
Haz EXACTAMENTE UNA tarea: la primera "- [ ]" de PLAN.md. Implementa, prueba, marca [x] (o [!] si queda bloqueada),
anota PROGRESO.md / PENDIENTES.md y haz UN commit. Después de ese commit, termina la sesión sin hacer nada más.
No hagas push. No abras otras tareas. Si algo te bloquea, márcalo [!], explica en PENDIENTES.md, commit y termina.'

LIMITE_RE='usage limit|limit reached|reached your .*limit|hit your limit|out of extra usage|credit balance|rate.limit|limit will reset|resets at'

gastado="0"
sin_avance=0
log "=== Inicio $(date '+%F %T') · modelo=$MODELO · max_iter=$MAX_ITER · tope/iter=\$$PRESUPUESTO_USD · tope total=\$$PRESUPUESTO_TOTAL_USD"

for i in $(seq 1 "$MAX_ITER"); do
  [ -f DETENER ] && { log "Archivo DETENER encontrado. Fin."; break; }
  grep -q -- "- \[ \]" PLAN.md || { log "No quedan tareas pendientes. Fin."; break; }

  # ¿Alcanza el presupuesto total para una iteración más (en el peor caso)?
  if python -c "import sys; sys.exit(0 if float('$gastado')+float('$PRESUPUESTO_USD')<=float('$PRESUPUESTO_TOTAL_USD') else 1)"; then :; else
    log "Presupuesto total casi agotado (gastado ~\$$gastado de \$$PRESUPUESTO_TOTAL_USD). Me detengo antes de pasarme."
    break
  fi

  n=$(printf %02d "$i")
  tarea=$(grep -m1 -- "- \[ \]" PLAN.md | cut -c1-90)
  antes=$(git rev-parse HEAD)
  log "--- Iteración $i/$MAX_ITER · $(date '+%F %T') · $tarea"

  timeout "${TIMEOUT_MIN}m" claude -p "$PROMPT" \
    --model "$MODELO" \
    --permission-mode acceptEdits \
    --max-budget-usd "$PRESUPUESTO_USD" \
    --output-format json \
    > "$LOGS/iter_$n.json" 2> "$LOGS/iter_$n.err"
  salida=$?

  # Costo estimado de esta iteración (si no se puede leer, se asume el peor caso).
  costo=$(python - "$LOGS/iter_$n.json" "$PRESUPUESTO_USD" <<'EOF'
import json, sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    print(float(d.get("total_cost_usd")))
except Exception:
    print(float(sys.argv[2]))
EOF
)
  gastado=$(python -c "print(round(float('$gastado')+float('$costo'),4))")
  log "    salida=$salida · costo≈\$$costo · acumulado≈\$$gastado"

  # Solo se considera límite si la sesión terminó con error (evita falsos positivos por texto del agente).
  if { [ "$salida" -ne 0 ] || grep -qE '"is_error": *true' "$LOGS/iter_$n.json"; } && \
     grep -qiE "$LIMITE_RE" "$LOGS/iter_$n.json" "$LOGS/iter_$n.err" 2>/dev/null; then
    log "Claude avisa que llegaste al límite de tu plan. Me detengo (no reintento). Revisa /usage."
    [ -n "$(git status --porcelain)" ] && git stash push -u -m "loop iter $i cortada por límite" >/dev/null
    break
  fi

  # Limpia cualquier cambio sin commit que haya quedado a medias.
  if [ -n "$(git status --porcelain)" ]; then
    log "    cambios sin commit: guardados en git stash (\"loop iter $i sin terminar\")."
    git stash push -u -m "loop iter $i sin terminar" >/dev/null
  fi

  despues=$(git rev-parse HEAD)
  if [ "$antes" = "$despues" ]; then
    sin_avance=$((sin_avance+1))
    log "    sin commit nuevo ($sin_avance/$SIN_AVANCE_MAX)."
    [ "$sin_avance" -ge "$SIN_AVANCE_MAX" ] && { log "Sin avance repetido. Me detengo para no gastar."; break; }
    continue
  fi
  sin_avance=0
  log "    commit: $(git log -1 --format='%h %s' | cut -c1-90)"

  if git log "$antes..$despues" --format=%B | grep -qiE 'co-authored-by|anthropic|generated with'; then
    log "Un commit trae atribución a IA. Me detengo (no reescribo historial)."; break
  fi

  source .venv/Scripts/activate
  if ! python -m pytest -q -x > "$LOGS/pytest_$n.txt" 2>&1; then
    log "Los tests fallan después de la iteración $i. Me detengo. Ver $LOGS/pytest_$n.txt"; break
  fi
done

log "=== Fin $(date '+%F %T') · gastado≈\$$gastado · pendientes: $(grep -c -- '- \[ \]' PLAN.md) · bloqueadas: $(grep -c -- '- \[!\]' PLAN.md)"
log "Todo quedó en local (sin push). Revisa: git log --oneline -15 · PENDIENTES.md · $RESUMEN"
