"""Tests del cableado de la conexión Belo (``servidor/conectar.py``) y del arranque en modo mcp.

Sin red: el flujo OAuth real no se inicia; se verifica el cableado (redirect, DCR sin client_id,
fail-fast de configuración) y que la app arranca con ``BANCO_MODO=mcp``.
"""
from fastapi.testclient import TestClient

from almacen.cifrado import generar_llave
from almacen.repositorio import crear_repositorio
from servidor.conectar import armar_conexion_belo

import pytest


def _repo():
    return crear_repositorio("sqlite:///:memory:", llave=generar_llave())


def test_mcp_sin_client_id_cablea_oauth_con_redirect_de_la_app():
    """Sin BELO_OAUTH_CLIENT_ID el DCR del SDK hará el registro con este redirect."""
    repo = _repo()
    conexion = armar_conexion_belo(
        {"BANCO_MODO": "mcp", "PUBLIC_BASE_URL": "http://127.0.0.1:8080"}, repo)
    assert conexion.oauth_activo
    assert conexion.redirect_uri == "http://127.0.0.1:8080/oauth/belo/callback"
    assert callable(conexion.iniciar_oauth) and callable(conexion.completar_oauth)


def test_mcp_con_client_id_de_third_party_tambien_cablea():
    conexion = armar_conexion_belo(
        {"BANCO_MODO": "mcp", "PUBLIC_BASE_URL": "https://lukas.example",
         "BELO_OAUTH_CLIENT_ID": "cliente-ya-registrado"}, _repo())
    assert conexion.oauth_activo
    assert conexion.redirect_uri == "https://lukas.example/oauth/belo/callback"


def test_mcp_sin_public_base_url_falla_claro():
    with pytest.raises(ValueError, match="PUBLIC_BASE_URL"):
        armar_conexion_belo({"BANCO_MODO": "mcp"}, _repo())


def test_api_developer_no_se_usa_para_conectar():
    with pytest.raises(ValueError, match="usa el MCP"):
        armar_conexion_belo({"BANCO_MODO": "api"}, _repo())


def test_modo_fakes_sin_oauth_pero_con_herramientas():
    repo = _repo()
    u = repo.obtener_o_crear_usuario("1")
    conexion = armar_conexion_belo({"BANCO_MODO": "fakes"}, repo)
    assert not conexion.oauth_activo
    herramientas = conexion.crear_herramientas(u.id)
    assert herramientas.ejecutar("ver_panorama", {}).get("ok")


def test_principal_arranca_en_mcp_con_env_completo():
    """El punto de entrada uvicorn ya cablea OAuth (antes: 503 sin configuración)."""
    from servidor.principal import crear_desde_entorno

    env = {"BANCO_MODO": "mcp", "PUBLIC_BASE_URL": "http://127.0.0.1:8080",
           "CIFRADO_LLAVE": generar_llave(), "DATABASE_URL": "sqlite:///:memory:",
           "PROGRAMAR_TAREAS": "false"}
    app = crear_desde_entorno(env)
    with TestClient(app) as cliente:
        assert cliente.get("/salud").status_code == 200


def test_principal_arranca_en_mcp_incompleto_sin_cablear_oauth(capsys):
    """Sin PUBLIC_BASE_URL la app sigue viva (/salud) y avisa el problema (fail-soft)."""
    from servidor.principal import crear_desde_entorno

    env = {"BANCO_MODO": "mcp", "DATABASE_URL": "sqlite:///:memory:",
           "PROGRAMAR_TAREAS": "false"}
    app = crear_desde_entorno(env)
    assert "AVISO" in capsys.readouterr().out
    with TestClient(app) as cliente:
        assert cliente.get("/salud").status_code == 200
