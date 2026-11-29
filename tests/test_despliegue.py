"""Despliegue: archivos de contenedor coherentes y app arrancable sin credenciales."""
from pathlib import Path

from fastapi.testclient import TestClient
import yaml

from servidor.principal import crear_desde_entorno

RAIZ = Path(__file__).resolve().parent.parent


def test_archivos_de_despliegue():
    assert "uvicorn servidor.principal:app" in (RAIZ / "Dockerfile").read_text(encoding="utf-8")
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


def test_contenedores_y_cloudbuild():
    web = (RAIZ / "Dockerfile.web").read_text(encoding="utf-8")
    assert "streamlit run app.py" in web and "--server.address 0.0.0.0" in web
    cb = yaml.safe_load((RAIZ / "cloudbuild.yaml").read_text(encoding="utf-8"))
    assert [p["id"] for p in cb["steps"]] == ["api", "web"]
    base = "${_REGION}-docker.pkg.dev/$PROJECT_ID/${_REPO}/"
    assert cb["images"] == [base + "api:${_TAG}", base + "web:${_TAG}"]
    ign = (RAIZ / ".gcloudignore").read_text(encoding="utf-8").split()
    for x in (".env", ".venv", "logs/", "*.db"):
        assert x in ign


def test_guia_gcp_menciona_secretos_y_endpoints():
    t = (RAIZ / "docs" / "despliegue-gcp.md").read_text(encoding="utf-8")
    for x in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_WEBHOOK_SECRETO", "TAREAS_SECRETO", "CIFRADO_LLAVE", "LLM_API_KEY",
              "DB_PASSWORD", "DATABASE_URL", "WEB_CLAVE", "X-Tareas-Secreto", "/tareas/conciliar", "/tareas/avisos",
              "/salud", "/start", "/conectar", "lukas-db", "sa-api", "sa-web", "smart-lukas-api", "smart-lukas-web",
              "BELO_ESCRITURA_HABILITADA=false", "PROGRAMAR_TAREAS=false", "TELEGRAM_MODO=webhook"):
        assert x in t, x
    assert "despliegue-gcp.md" in (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "despliegue-gcp.md" in (RAIZ / "docs" / "despliegue.md").read_text(encoding="utf-8")
