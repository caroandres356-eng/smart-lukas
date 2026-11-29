"""Demo del caso Laura: corre sin red y todo queda etiquetado como simulado."""
import importlib.util
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / "scripts" / "demo.py"


def _demo():
    spec = importlib.util.spec_from_file_location("demo_laura", RUTA)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_guion_completo_sin_red():
    d = _demo()
    salida = d.correr(imprimir=lambda *_: None)
    assert len(salida) == len(d.GUION)
    assert all(r["ok"] for _, _, r in salida)
    redes = next(r["eleccion"] for _, h, r in salida if h == "comparar_redes")
    assert redes["red"]["fuente"] == "simulado"
    assert all(r["fuente"] == "simulado" for r in redes["alternativas"])
    estados = [r.get("estado") for _, h, r in salida if h == "preparar_pago"]
    assert estados == ["requiere_aprobacion", "bloqueada"]


def test_saldos_con_activos_reales_y_simulados():
    d = _demo()
    saldos = d.BancoDemo().saldos()
    assert {s.moneda for s in saldos} == {"USDC", "USDT", "COLt"}
    assert all(s.fuente == "simulado" for s in saldos)
