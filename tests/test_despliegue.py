"""Despliegue: archivos de contenedor coherentes y app arrancable sin credenciales."""
from pathlib import Path

from fastapi.testclient import TestClient

from servidor.principal import crear_desde_entorno

RAIZ = Path(__file__).resolve().parent.parent


def test_archivos_de_despliegue():
    assert "servidor.principal:app" in (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    assert "servidor.principal:app" in (RAIZ / "Procfile").read_text(encoding="utf-8")
    assert (RAIZ / "render.yaml").exists() and (RAIZ / "docs" / "despliegue.md").exists()


def test_app_desde_entorno_responde_salud():
    app = crear_desde_entorno({"DATABASE_URL": "sqlite:///:memory:", "PROGRAMAR_TAREAS": "false"})
    assert TestClient(app).get("/salud").json() == {"ok": True}
