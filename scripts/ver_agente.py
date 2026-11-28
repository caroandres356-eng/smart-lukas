"""Muestra en vivo, en lenguaje simple, lo que hace el agente del loop.

Uso (otra terminal, desde la raíz):  python scripts/ver_agente.py
Sigue el log más reciente de logs/loop/ y salta solo al siguiente cuando empieza otra iteración.
Ctrl+C para salir (no detiene el loop; para eso: crear el archivo DETENER).
"""
import glob
import json
import os
import time

LOGS = os.path.join("logs", "loop")


def ultimo_log() -> str | None:
    archivos = sorted(glob.glob(os.path.join(LOGS, "iter_*.jsonl")))
    return archivos[-1] if archivos else None


def corto(texto: str, n: int = 110) -> str:
    texto = " ".join(str(texto).split())
    return texto if len(texto) <= n else texto[: n - 1] + "…"


def describir(d: dict) -> list[str]:
    tipo = d.get("type")
    if tipo == "system" and d.get("subtype") == "init":
        return [f"▶ sesión nueva · modelo {d.get('model', '?')}"]
    if tipo == "assistant":
        lineas = []
        for b in d.get("message", {}).get("content", []):
            if b.get("type") == "text" and b.get("text", "").strip():
                lineas.append(f"💬 {corto(b['text'])}")
            elif b.get("type") == "tool_use":
                inp = b.get("input", {})
                detalle = inp.get("command") or inp.get("file_path") or inp.get("pattern") or ""
                lineas.append(f"🔧 {b.get('name')}: {corto(detalle, 95)}")
        return lineas
    if tipo == "result":
        estado = "con error" if d.get("is_error") else "ok"
        return [f"■ fin de la iteración ({estado}) · costo≈${d.get('total_cost_usd', '?')} · {corto(d.get('result', ''), 80)}"]
    return []


def seguir() -> None:
    actual, pos = None, 0
    print("Esperando actividad del loop en logs/loop/ … (Ctrl+C para salir)")
    while True:
        nuevo = ultimo_log()
        if nuevo and nuevo != actual:
            actual, pos = nuevo, 0
            print(f"\n===== {os.path.basename(actual)} =====")
        if actual:
            with open(actual, encoding="utf-8", errors="replace") as f:
                f.seek(pos)
                for linea in f:
                    try:
                        for texto in describir(json.loads(linea)):
                            print(texto, flush=True)
                    except ValueError:
                        pass
                pos = f.tell()
        time.sleep(2)


if __name__ == "__main__":
    try:
        seguir()
    except KeyboardInterrupt:
        pass
