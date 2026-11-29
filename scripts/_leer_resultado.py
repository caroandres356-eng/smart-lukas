"""Lee el evento final "result" de un log stream-json de Claude e imprime: <costo_usd> <si|no error>.

Si no encuentra el evento (sesión cortada), devuelve el peor caso: el presupuesto por iteración y "si".
Uso: python scripts/_leer_resultado.py logs/loop/iter_01.jsonl 3
"""
import json
import sys


def leer(ruta: str, peor_caso: float) -> tuple[float, str]:
    costo, error = peor_caso, "si"
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                try:
                    d = json.loads(linea)
                except ValueError:
                    continue
                if d.get("type") == "result":
                    costo = float(d.get("total_cost_usd", costo))
                    error = "si" if d.get("is_error") else "no"
    except OSError:
        pass
    return costo, error


if __name__ == "__main__":
    c, e = leer(sys.argv[1], float(sys.argv[2]))
    print(c, e)
