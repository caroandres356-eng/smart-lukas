#!/usr/bin/env bash
# Loop autónomo y acotado del agente de Smart Lukas.
# Cada iteración = 1 tarea de PLAN.md en una sesión NUEVA de Claude (contexto limpio = barato).
# Frenos duros contra consumo infinito:
#   - MAX_ITER iteraciones como máximo.
#   - PRESUPUESTO_USD por iteración (--max-budget-usd) y TIMEOUT_MIN por iteración.
#   - Se detiene tras SIN_AVANCE_MAX iteraciones seguidas sin commit nuevo.
#   - Se detiene si no quedan tareas "- [ ]" en PLAN.md o si existe el archivo DETENER.
#   - Se detiene si los tests fallan en HEAD o si un commit trae atribución a IA.
# Uso (Git Bash, desde la raíz):  bash scripts/loop_agente.sh
# Variables opcionales: MAX_ITER=30 PRESUPUESTO_USD=3 TIMEOUT_MIN=40 MODELO=sonnet
set -u
cd "$(dirname "$0")/.."

MAX_ITER="${MAX_ITER:-30}"
PRESUPUESTO_USD="${PRESUPUESTO_USD:-3}"
TIMEOUT_MIN="${TIMEOUT_MIN:-40}"
MODELO="${MODELO:-sonnet}"
SIN_AVANCE_MAX="${SIN_AVANCE_MAX:-2}"
LOGS="logs/loop"
mkdir -p "$LOGS"

cp scripts/hooks/commit-msg .git/hooks/commit-msg && chmod +x .git/hooks/commit-msg

PROMPT='Eres el agente de Smart Lukas en modo autónomo. Lee CLAUDE.md (sección "Loop autónomo") y sigue sus reglas.
Haz EXACTAMENTE UNA tarea: la primera "- [ ]" de PLAN.md. Implementa, prueba, marca [x] (o [!] si queda bloqueada),
anota PROGRESO.md / PENDIENTES.md y haz UN commit. Después de ese commit, termina la sesión sin hacer nada más.
No hagas push. No abras otras tareas. Si algo te bloquea, márcalo [!], explica en PENDIENTES.md, commit y termina.'

rama=$(git rev-parse --abbrev-ref HEAD)
[ "$rama" = "feat/copiloto" ] || { echo "Debes estar en feat/copiloto (estás en $rama)."; exit 1; }

sin_avance=0
for i in $(seq 1 "$MAX_ITER"); do
  [ -f DETENER ] && { echo "Archivo DETENER encontrado. Fin."; break; }
  if ! grep -q -- "- \[ \]" PLAN.md; then echo "No quedan tareas pendientes. Fin."; break; fi
  tarea=$(grep -m1 -- "- \[ \]" PLAN.md | cut -c1-90)
  antes=$(git rev-parse HEAD)
  echo "=== Iteración $i/$MAX_ITER · $(date '+%F %T') · $tarea"

  timeout "${TIMEOUT_MIN}m" claude -p "$PROMPT" \
    --model "$MODELO" \
    --permission-mode acceptEdits \
    --max-budget-usd "$PRESUPUESTO_USD" \
    > "$LOGS/iter_$(printf %02d "$i").txt" 2>&1
  echo "    salida: $? · log: $LOGS/iter_$(printf %02d "$i").txt"

  # Limpia cualquier cambio sin commit que haya quedado a medias.
  if [ -n "$(git status --porcelain)" ]; then
    echo "    cambios sin commit: se guardan en stash y se descartan del árbol."
    git stash push -u -m "loop iter $i sin terminar" >/dev/null
  fi

  despues=$(git rev-parse HEAD)
  if [ "$antes" = "$despues" ]; then
    sin_avance=$((sin_avance+1))
    echo "    sin commit nuevo ($sin_avance/$SIN_AVANCE_MAX)."
    [ "$sin_avance" -ge "$SIN_AVANCE_MAX" ] && { echo "Sin avance repetido. Me detengo para no gastar."; break; }
    continue
  fi
  sin_avance=0

  if git log "$antes..$despues" --format=%B | grep -qiE 'co-authored-by|anthropic|generated with'; then
    echo "Un commit trae atribución a IA. Me detengo (no reescribo historial)."; break
  fi

  source .venv/Scripts/activate
  if ! python -m pytest -q -x >"$LOGS/pytest_$(printf %02d "$i").txt" 2>&1; then
    echo "Los tests fallan después de la iteración $i. Me detengo. Ver $LOGS/pytest_$(printf %02d "$i").txt"; break
  fi

  git push -q origin feat/copiloto || echo "    aviso: push falló (credenciales de git); sigo local."
done

git push -q origin feat/copiloto 2>/dev/null
echo "=== Fin del loop · tareas pendientes: $(grep -c -- '- \[ \]' PLAN.md) · bloqueadas: $(grep -c -- '- \[!\]' PLAN.md)"
