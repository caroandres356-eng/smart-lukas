import asyncio
from pathlib import Path

import pytest
from mcp.server.mcpserver import MCPServer
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from mcp.client.auth.exceptions import OAuthFlowError, OAuthTokenError

from almacen.cifrado import generar_llave
from almacen.repositorio import crear_repositorio
from banco.mcp_cliente import (
    SCOPES_LECTURA,
    AlmacenClientesOAuth,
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


def test_cliente_compartido_evita_registros_duplicados(tmp_path):
    """El DCR ocurre una vez: el segundo usuario reusa el cliente guardado (sin duplicados)."""
    repo = _repo()
    compartido = AlmacenClientesOAuth(tmp_path / "cliente.json")
    redirect = "http://127.0.0.1:8080/oauth/belo/callback"

    # Usuario 1 conecta: el SDK registra por DCR y persiste el cliente.
    u1 = repo.obtener_o_crear_usuario("1")
    a1 = AlmacenTokensMcp(repo, u1.id, redirect_uri=redirect, clientes=compartido)
    assert asyncio.run(a1.get_client_info()) is None  # Nada guardado -> el SDK haría DCR.
    asyncio.run(a1.set_client_info(OAuthClientInformationFull(
        client_id="cid-dcr-1", redirect_uris=[redirect], token_endpoint_auth_method="none")))

    # Usuario 2 reusa el guardado compartido, no registra otro.
    u2 = repo.obtener_o_crear_usuario("2")
    a2 = AlmacenTokensMcp(repo, u2.id, redirect_uri=redirect, clientes=compartido)
    assert asyncio.run(a2.get_client_info()).client_id == "cid-dcr-1"

    # Un reinicio (nueva instancia) también reusa el mismo archivo.
    a3 = AlmacenTokensMcp(repo, u1.id, redirect_uri=redirect, clientes=AlmacenClientesOAuth(
        tmp_path / "cliente.json"))
    assert asyncio.run(a3.get_client_info()).client_id == "cid-dcr-1"


def test_client_id_configurado_no_escribe_un_registro_dcr(tmp_path):
    """Un ID manual se usa en memoria; solo se persiste el metadata retornado por DCR."""
    repo = _repo()
    u = repo.obtener_o_crear_usuario("1")
    redirect = "http://127.0.0.1:8080/oauth/belo/callback"
    compartido = AlmacenClientesOAuth(tmp_path / "cliente.json")
    a = AlmacenTokensMcp(repo, u.id, client_id="cliente-ya-registrado", redirect_uri=redirect,
                         clientes=compartido)
    info = asyncio.run(a.get_client_info())
    assert info.client_id == "cliente-ya-registrado"
    assert not (tmp_path / "cliente.json").exists()
    b = AlmacenTokensMcp(repo, u.id, client_id="otro", redirect_uri=redirect, clientes=compartido)
    assert asyncio.run(b.get_client_info()).client_id == "otro"


def test_client_id_env_conflictivo_con_dcr_guardado_falla(tmp_path):
    repo = _repo()
    u = repo.obtener_o_crear_usuario("1")
    compartido = AlmacenClientesOAuth(tmp_path / "cliente.json")
    asyncio.run(AlmacenTokensMcp(repo, u.id, clientes=compartido).set_client_info(
        OAuthClientInformationFull(
            client_id="id-dcr", redirect_uris=["https://lukas.example/callback"],
            token_endpoint_auth_method="none")))
    a = AlmacenTokensMcp(repo, u.id, client_id="otro", redirect_uri="https://lukas.example/callback",
                         clientes=compartido)
    with pytest.raises(OAuthFlowError, match="no coincide"):
        asyncio.run(a.get_client_info())


def test_metadata_oauth_corrupto_falla_sin_reintentar_dcr(tmp_path):
    ruta = tmp_path / "cliente.json"
    ruta.write_text("{", encoding="utf-8")
    with pytest.raises(RuntimeError, match="evitar registrar clientes duplicados"):
        AlmacenClientesOAuth(ruta).leer()


def test_guardado_oauth_es_atomico_y_fuera_del_repo(tmp_path):
    from banco.mcp_cliente import RUTA_CLIENTE_POR_DEFECTO

    ruta_repo = Path(__file__).resolve().parent.parent
    assert not RUTA_CLIENTE_POR_DEFECTO.is_relative_to(ruta_repo)
    ruta = tmp_path / "cliente.json"
    AlmacenClientesOAuth(ruta).guardar(OAuthClientInformationFull(
        client_id="public-id", redirect_uris=["https://lukas.example/callback"],
        token_endpoint_auth_method="none"))
    assert AlmacenClientesOAuth(ruta).leer().client_id == "public-id"
    assert not list(tmp_path.glob("*.tmp"))


def test_redirect_distinto_al_registrado_falla_claro(tmp_path):
    """El cliente de VS Code (otros redirects) se detecta antes de golpear a Belo."""
    from mcp.client.auth.exceptions import OAuthFlowError as ErrorFlujo
    repo = _repo()
    u = repo.obtener_o_crear_usuario("1")
    compartido = AlmacenClientesOAuth(tmp_path / "cliente.json")
    asyncio.run(AlmacenTokensMcp(repo, u.id, clientes=compartido).set_client_info(
        OAuthClientInformationFull(
            client_id="vscode", redirect_uris=["http://127.0.0.1:33418",
                                               "https://vscode.dev/redirect"],
            token_endpoint_auth_method="none")))
    a = AlmacenTokensMcp(repo, u.id, redirect_uri="http://127.0.0.1:8080/oauth/belo/callback",
                         clientes=compartido)
    with pytest.raises(ErrorFlujo, match="redirect"):
        asyncio.run(a.get_client_info())


def test_flujo_sin_client_id_funciona_y_usa_almacen_compartido(tmp_path):
    """FlujoOAuthMcp con client_id=None: el storage ya trae el cliente compartido cableado."""
    repo = _repo()
    usuario = repo.obtener_o_crear_usuario("1")

    class ClienteFalso:
        def __init__(self, _url, *, auth):
            self.auth = auth

        async def listar_tools(self):
            await self.auth.context.redirect_handler("https://auth.example/authorize?state=sdk-state")
            resultado = await self.auth.context.callback_handler()
            assert resultado.code == "codigo-falso"
            return ["belo_get_balances"]

    flujo = FlujoOAuthMcp(repo, "https://mcp.example/mcp", None,
                          cliente_factory=ClienteFalso, ruta_clientes=tmp_path / "cliente.json")

    async def conectar():
        url = await flujo.iniciar(usuario.id, "st", "http://127.0.0.1:8080/oauth/belo/callback")
        assert "state=st" in url
        assert await flujo.completar("st", "codigo-falso") == ["belo_get_balances"]

    asyncio.run(conectar())


def _info(cid="cid-db"):
    return OAuthClientInformationFull(
        client_id=cid, redirect_uris=["https://lukas.example/callback"],
        token_endpoint_auth_method="none")


def test_cliente_oauth_en_base_guarda_lee_y_sobrevive_reinicio(tmp_path):
    repo = _repo()
    ruta = tmp_path / "cliente.json"
    AlmacenClientesOAuth(ruta, repo=repo).guardar(_info())
    assert not ruta.exists()  # con base no se escribe archivo
    assert AlmacenClientesOAuth(ruta, repo=repo).leer().client_id == "cid-db"  # "reinicio"
    from almacen.modelos_db import ConfigApp
    with repo._sesion() as s:
        assert "cid-db" not in s.get(ConfigApp, "oauth_cliente_belo").valor_cifrado


def test_cliente_oauth_importa_archivo_una_sola_vez(tmp_path):
    repo = _repo()
    ruta = tmp_path / "cliente.json"
    AlmacenClientesOAuth(ruta).guardar(_info("cid-archivo"))
    assert AlmacenClientesOAuth(ruta, repo=repo).leer().client_id == "cid-archivo"
    ruta.unlink()  # ya migrado: la base responde sin archivo
    assert AlmacenClientesOAuth(ruta, repo=repo).leer().client_id == "cid-archivo"
    AlmacenClientesOAuth(ruta).guardar(_info("otro"))  # la base manda sobre un archivo posterior
    assert AlmacenClientesOAuth(ruta, repo=repo).leer().client_id == "cid-archivo"


def test_dcr_con_repo_no_vuelve_a_registrar(tmp_path):
    repo = _repo()
    u = repo.obtener_o_crear_usuario("1")
    ruta = tmp_path / "cliente.json"
    a = AlmacenTokensMcp(repo, u.id, clientes=AlmacenClientesOAuth(ruta, repo=repo))
    assert asyncio.run(a.get_client_info()) is None
    asyncio.run(a.set_client_info(_info()))
    b = AlmacenTokensMcp(repo, u.id, clientes=AlmacenClientesOAuth(ruta, repo=repo))
    assert asyncio.run(b.get_client_info()).client_id == "cid-db"
