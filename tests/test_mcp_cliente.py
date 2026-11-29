import asyncio

import pytest
from mcp.server.mcpserver import MCPServer
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from mcp.client.auth.exceptions import OAuthFlowError, OAuthTokenError

from almacen.cifrado import generar_llave
from almacen.repositorio import crear_repositorio
from banco.mcp_cliente import (
    SCOPES_LECTURA,
    AlmacenTokensMcp,
    ClienteMcp,
    ErrorMcp,
    FlujoOAuthMcp,
    crear_autenticacion,
    _validar_scopes_lectura,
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


def test_scopes_del_servidor_no_amplian_el_consentimiento():
    repo = _repo()
    u = repo.obtener_o_crear_usuario("1")

    async def nada(*_a):
        return None

    p = crear_autenticacion("https://ejemplo.invalido/mcp", AlmacenTokensMcp(repo, u.id),
                            redirect_handler=nada, callback_handler=nada)
    p.context.client_metadata.scope = "account:read payments:write offline_access"
    assert p.context.client_metadata.scope == SCOPES_LECTURA
    with pytest.raises(OAuthTokenError, match="solo lectura"):
        _validar_scopes_lectura("account:read transfers:initiate")


def test_cliente_oauth_configurado_usa_el_id_y_redirect_registrados():
    repo = _repo()
    u = repo.obtener_o_crear_usuario("1")
    almacenamiento = AlmacenTokensMcp(
        repo, u.id, client_id="client-publico", redirect_uri="https://lukas.example/oauth/belo/callback"
    )
    info = asyncio.run(almacenamiento.get_client_info())
    assert info.client_id == "client-publico"
    assert str(info.redirect_uris[0]) == "https://lukas.example/oauth/belo/callback"
    assert info.token_endpoint_auth_method == "none"


def test_flujo_oauth_web_ata_callback_al_state_de_smart_lukas():
    repo = _repo()
    usuario = repo.obtener_o_crear_usuario("1")

    class ClienteFalso:
        def __init__(self, _url, *, auth):
            self.auth = auth

        async def listar_tools(self):
            await self.auth.context.redirect_handler("https://auth.example/authorize?state=sdk-state")
            resultado = await self.auth.context.callback_handler()
            assert resultado.code == "codigo-falso"
            assert resultado.state == "sdk-state"
            return ["belo_get_balances"]

    flujo = FlujoOAuthMcp(
        repo, "https://mcp.example/mcp", "client-id", cliente_factory=ClienteFalso
    )

    async def conectar():
        url = await flujo.iniciar(
            usuario.id, "state-smart-lukas", "https://lukas.example/oauth/belo/callback"
        )
        assert "state=state-smart-lukas" in url
        assert await flujo.completar("state-smart-lukas", "codigo-falso") == ["belo_get_balances"]

    asyncio.run(conectar())


@pytest.mark.parametrize("callback", [{"error": "access_denied"}, {"code": ""}])
def test_flujo_oauth_cancelado_limpia_la_tarea(callback):
    repo = _repo()
    usuario = repo.obtener_o_crear_usuario("cancelado")
    clientes = []

    class ClientePendiente:
        def __init__(self, _url, *, auth):
            self.auth = auth
            self.cancelado = False

        async def listar_tools(self):
            await self.auth.context.redirect_handler("https://auth.example/authorize?state=sdk")
            try:
                await self.auth.context.callback_handler()
            except asyncio.CancelledError:
                self.cancelado = True
                raise

    def crear_cliente(*args, **kwargs):
        cliente = ClientePendiente(*args, **kwargs)
        clientes.append(cliente)
        return cliente

    flujo = FlujoOAuthMcp(
        repo, "https://mcp.example/mcp", "client-id", cliente_factory=crear_cliente
    )

    async def conectar():
        await flujo.iniciar(usuario.id, "cancelar", "https://lukas.example/callback")
        assert await flujo.completar("cancelar", **callback) == []
        assert clientes[0].cancelado
        with pytest.raises(OAuthFlowError, match="no existe o venció"):
            await flujo.completar("cancelar", code="codigo")

    asyncio.run(conectar())


def test_flujo_oauth_expirado_cancela_la_tarea():
    repo = _repo()
    usuario = repo.obtener_o_crear_usuario("expirado")
    ahora = [100.0]
    clientes = []

    class ClientePendiente:
        def __init__(self, _url, *, auth):
            self.auth = auth
            self.cancelado = False

        async def listar_tools(self):
            await self.auth.context.redirect_handler("https://auth.example/authorize?state=sdk")
            try:
                await self.auth.context.callback_handler()
            except asyncio.CancelledError:
                self.cancelado = True
                raise

    def crear_cliente(*args, **kwargs):
        cliente = ClientePendiente(*args, **kwargs)
        clientes.append(cliente)
        return cliente

    flujo = FlujoOAuthMcp(
        repo, "https://mcp.example/mcp", "client-id", cliente_factory=crear_cliente,
        reloj=lambda: ahora[0], ttl=10,
    )

    async def conectar():
        await flujo.iniciar(usuario.id, "expirar", "https://lukas.example/callback")
        ahora[0] = 110.0
        with pytest.raises(OAuthFlowError, match="no existe o venció"):
            await flujo.completar("expirar", code="codigo")
        assert clientes[0].cancelado

    asyncio.run(conectar())
