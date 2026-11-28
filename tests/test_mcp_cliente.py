import asyncio

import pytest
from mcp.server.mcpserver import MCPServer
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from almacen.cifrado import generar_llave
from almacen.repositorio import crear_repositorio
from banco.mcp_cliente import (
    SCOPES_LECTURA,
    AlmacenTokensMcp,
    ClienteMcp,
    ErrorMcp,
    crear_autenticacion,
)


def _servidor():
    s = MCPServer("belo-falso")

    @s.tool()
    def belo_get_balances() -> dict:
        return {"balances": [{"asset": "USDC", "amount": "10.50"}]}

    @s.tool()
    def belo_falla() -> str:
        raise ValueError("boom")

    return s


def _repo():
    return crear_repositorio("sqlite:///:memory:", llave=generar_llave())


def test_listar_y_llamar_tool():
    c = ClienteMcp(servidor=_servidor())
    assert "belo_get_balances" in asyncio.run(c.listar_tools())
    r = c.llamar_tool_sync("belo_get_balances")
    assert r["balances"][0]["asset"] == "USDC"


def test_tool_con_error():
    with pytest.raises(ErrorMcp):
        ClienteMcp(servidor=_servidor()).llamar_tool_sync("belo_falla")


def test_almacen_tokens_roundtrip():
    repo = _repo()
    u = repo.obtener_o_crear_usuario("1")
    al = AlmacenTokensMcp(repo, u.id)
    assert asyncio.run(al.get_tokens()) is None
    asyncio.run(al.set_tokens(OAuthToken(access_token="acc-xyz", refresh_token="ref-1", expires_in=60)))
    asyncio.run(al.set_client_info(OAuthClientInformationFull(
        client_id="cid", redirect_uris=["http://localhost:8765/callback"],
        token_endpoint_auth_method="none")))
    t = asyncio.run(al.get_tokens())
    assert t.access_token == "acc-xyz" and t.refresh_token == "ref-1"
    assert asyncio.run(al.get_client_info()).client_id == "cid"


def test_autenticacion_cliente_publico_con_scopes_de_lectura():
    repo = _repo()
    u = repo.obtener_o_crear_usuario("1")

    async def nada(*_a):
        return None

    p = crear_autenticacion("https://ejemplo.invalido/mcp", AlmacenTokensMcp(repo, u.id),
                            redirect_handler=nada, callback_handler=nada)
    meta = p.context.client_metadata
    assert meta.token_endpoint_auth_method == "none"
    assert meta.scope == SCOPES_LECTURA and "write" not in meta.scope
