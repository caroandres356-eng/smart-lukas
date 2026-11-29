"""Despliegue: archivos de contenedor coherentes y app arrancable sin credenciales."""
from pathlib import Path

from fastapi.testclient import TestClient
import yaml

from servidor.principal import crear_desde_entorno

RAIZ = Path(__file__).resolve().parent.parent


def test_archivos_de_despliegue():
    assert 'CMD ["python", "scripts/arrancar.py"]' in (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    assert "web: python scripts/arrancar.py" in (RAIZ / "Procfile").read_text(encoding="utf-8")
    render = yaml.safe_load((RAIZ / "render.yaml").read_text(encoding="utf-8"))["services"][0]
    entorno = {v["key"]: v.get("value") for v in render["envVars"]}
    assert render["disk"]["mountPath"] == "/var/data"
    assert entorno["DATABASE_URL"] == "sqlite:////var/data/lukas.db"
    assert entorno["BELO_OAUTH_CLIENTE_RUTA"] == "/var/data/oauth_cliente.json"
    assert entorno["TELEGRAM_MODO"] == "polling"
    assert (RAIZ / "docs" / "despliegue.md").exists()


def test_app_desde_entorno_responde_salud():
    app = crear_desde_entorno({"DATABASE_URL": "sqlite:///:memory:", "PROGRAMAR_TAREAS": "false"})
    assert TestClient(app).get("/salud").json() == {"ok": True}
