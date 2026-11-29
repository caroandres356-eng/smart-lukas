#!/usr/bin/env bash
# Foto rápida del avance del loop. Uso: bash scripts/estado_loop.sh
cd "$(dirname "$0")/.."
hechas=$(grep -c -- "- \[x\]" PLAN.md); pend=$(grep -c -- "- \[ \]" PLAN.md); bloq=$(grep -c -- "- \[!\]" PLAN.md)
echo "Tareas: $hechas hechas · $pend pendientes · $bloq bloqueadas"
echo "Siguiente: $(grep -m1 -- '- \[ \]' PLAN.md | cut -c1-90)"
[ "$bloq" -gt 0 ] && { echo "Bloqueadas:"; grep -- "- \[!\]" PLAN.md | cut -c1-90; }
echo; echo "Últimos commits:"; git log --oneline -8
echo; echo "Resumen del loop (últimas líneas):"; tail -n 8 logs/loop/resumen.txt 2>/dev/null || echo "(el loop aún no ha corrido)"
[ -f DETENER ] && echo "⚠ Existe DETENER: el loop parará antes de la siguiente iteración."
n=$(git stash list | grep -c "loop iter"); [ "$n" -gt 0 ] && echo "Hay $n iteraciones a medias guardadas en git stash."
exit 0
