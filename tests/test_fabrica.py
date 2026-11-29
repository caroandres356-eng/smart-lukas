"""Tests de la fábrica: reloj según modo y adaptador BeloMcpBanco (sin red)."""

import pytest

from banco import fabrica
from banco.belo_mcp import BeloMcpBanco
from banco.mcp_cliente import SCOPES_LECTURA
from banco.reloj import RelojReal, RelojSimulado


def test_reloj_real_en_api_y_mcp(monkeypatch):
    for modo in ("api", "mcp"):
        monkeypatch.setenv("BANCO_MODO", modo)
        r = fabrica.obtener_reloj()
        assert isinstance(r, RelojReal)
        assert r.ahora().tzinfo is not None
        assert r.hoy() == r.ahora().date()


def test_reloj_simulado_en_simulado(monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "simulado")
    assert isinstance(fabrica.obtener_reloj(), RelojSimulado)


def test_banco_belo_simulado_funciona_sin_red(monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "simulado")
    banco = fabrica.obtener_banco_belo()
    assert isinstance(banco, BeloMcpBanco)
    assert banco.escritura_habilitada is True
    assert banco.saldos()


def test_banco_belo_mcp_sin_url_es_pendiente(monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "mcp")
    monkeypatch.delenv("BELO_MCP_URL", raising=False)
    with pytest.raises(NotImplementedError, match="BANCO_MODO=mcp"):
        fabrica.obtener_banco_belo()


def test_banco_belo_mcp_con_url_no_habilita_escritura(monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "mcp")
    monkeypatch.setenv("BELO_MCP_URL", "https://mcp.ejemplo.test/mcp")
    monkeypatch.delenv("BELO_ESCRITURA_HABILITADA", raising=False)
    assert fabrica.obtener_banco_belo().escritura_habilitada is False


def test_banco_mcp_usuario_usa_oauth_de_solo_lectura(monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "mcp")
    monkeypatch.setenv("BELO_MCP_URL", "https://mcp.ejemplo.test/mcp")

    class Repo:
        def leer_token(self, _usuario_id):
            return None

    banco = fabrica.obtener_banco_mcp_usuario(
        Repo(), 7, client_id="id-publico",
        redirect_uri="https://lukas.example/oauth/belo/callback",
    )
    assert isinstance(banco, BeloMcpBanco)
    assert not banco.escritura_habilitada
    auth = banco._cliente._auth
    assert auth.context.client_metadata.scope == SCOPES_LECTURA
    assert "offline_access" in auth.context.client_metadata.scope  # habilita renovación
    assert not any(s.endswith(":write") or s == "swaps:execute" or s == "transfers:initiate"
                   for s in auth.context.client_metadata.scope.split())
    assert auth.context.storage._uid == 7


def test_banco_belo_api_no_aplica(monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "api")
    with pytest.raises(NotImplementedError):
        fabrica.obtener_banco_belo()
