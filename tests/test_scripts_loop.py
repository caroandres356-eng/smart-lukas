"""Tests de las utilidades del loop del agente (scripts/_leer_resultado.py y scripts/ver_agente.py)."""
import importlib.util
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _cargar(nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, RAIZ / "scripts" / f"{nombre}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


leer_resultado = _cargar("_leer_resultado")
ver_agente = _cargar("ver_agente")


def _escribir(tmp_path, eventos, extra=""):
    ruta = tmp_path / "iter.jsonl"
    ruta.write_text("\n".join(json.dumps(e) for e in eventos) + extra, encoding="utf-8")
    return str(ruta)


def test_lee_costo_y_exito(tmp_path):
    ruta = _escribir(tmp_path, [
        {"type": "system", "subtype": "init"},
        {"type": "result", "is_error": False, "total_cost_usd": 0.42, "result": "listo"},
    ])
    assert leer_resultado.leer(ruta, 3.0) == (0.42, "no")


def test_detecta_error(tmp_path):
    ruta = _escribir(tmp_path, [{"type": "result", "is_error": True, "total_cost_usd": 0.1}])
    assert leer_resultado.leer(ruta, 3.0) == (0.1, "si")


def test_sin_evento_final_asume_peor_caso(tmp_path):
    ruta = _escribir(tmp_path, [{"type": "assistant", "message": {"content": []}}], extra="\nbasura")
    assert leer_resultado.leer(ruta, 3.0) == (3.0, "si")


def test_archivo_inexistente_asume_peor_caso(tmp_path):
    assert leer_resultado.leer(str(tmp_path / "no.jsonl"), 2.5) == (2.5, "si")


def test_describe_herramientas_y_texto():
    evento = {"type": "assistant", "message": {"content": [
        {"type": "text", "text": "Voy con la tarea 0.2"},
        {"type": "tool_use", "name": "Bash", "input": {"command": "pytest -q tests/test_almacen.py"}},
        {"type": "tool_use", "name": "Edit", "input": {"file_path": "almacen/repo.py"}},
    ]}}
    lineas = ver_agente.describir(evento)
    assert lineas[0].startswith("💬") and "0.2" in lineas[0]
    assert "pytest" in lineas[1] and "almacen/repo.py" in lineas[2]


def test_describe_fin_y_recorta():
    assert "costo≈$0.5" in ver_agente.describir({"type": "result", "total_cost_usd": 0.5, "result": "ok"})[0]
    assert len(ver_agente.corto("x" * 500, 20)) == 20
    assert ver_agente.describir({"type": "user"}) == []
