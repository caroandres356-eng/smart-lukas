"""Verificación final sin credenciales: el recorrido punta a punta y el resumen del PR existen y pasan."""
import importlib.util
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_recorrido_sin_credenciales(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 't.db'}")
    monkeypatch.setenv("IA_API_KEY", "no-imprimir")
    monkeypatch.setenv("LLM_API_KEY", "no-imprimir")
    spec = importlib.util.spec_from_file_location("probar_sc", RAIZ / "scripts" / "probar_sin_credenciales.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lineas: list[str] = []
    assert mod.correr(imprimir=lineas.append), "\n".join(lineas)
    assert len(lineas) == len(mod.PASOS) and all(l.startswith("OK") for l in lineas)
    assert os.environ["IA_API_KEY"] == "no-imprimir"
    assert os.environ["LLM_API_KEY"] == "no-imprimir"
    assert os.environ["DATABASE_URL"] == f"sqlite:///{tmp_path / 't.db'}"


def test_resumen_pr_existe():
    texto = (RAIZ / "docs" / "PR_RESUMEN.md").read_text(encoding="utf-8")
    assert "PENDIENTES.md" in texto and len(texto) > 500
