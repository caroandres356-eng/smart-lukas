"""Toda carpeta de código (o banco/fixtures/) debe tener README.md no vacío y aparecer en docs/arquitectura.md."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
IGNORAR = {".venv", "docs", "logs", "__pycache__", ".git", ".claude"}


def _carpetas():
    for d in sorted(RAIZ.iterdir()):
        if not d.is_dir() or d.name in IGNORAR or d.name.startswith("."):
            continue
        if d.name == "fixtures" or any(d.glob("*.py")):
            yield d


def test_cada_carpeta_tiene_readme():
    for d in _carpetas():
        r = d / "README.md"
        assert r.is_file() and r.read_text(encoding="utf-8").strip(), "falta README en " + d.name


def test_cada_carpeta_en_arquitectura():
    texto = (RAIZ / "docs" / "arquitectura.md").read_text(encoding="utf-8")
    for d in _carpetas():
        assert "`" + d.name + "/`" in texto, d.name + "/ no aparece en docs/arquitectura.md"
