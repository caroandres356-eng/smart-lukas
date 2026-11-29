"""Cliente MCP de Belo con OAuth 2.1 (PKCE S256, cliente público, refresh token).

Usa el SDK oficial `mcp` (Streamable HTTP). Los tokens se guardan cifrados en `almacen/` (uno por
usuario). El registro del cliente OAuth es **de la app, no del usuario**: si no hay
`BELO_OAUTH_CLIENT_ID`, el SDK lo registra con Dynamic Client Registration (DCR) usando el
redirect de Smart Lukas y se persiste una sola vez en `banco/datos/oauth_cliente.json` para no
crear clientes duplicados. Scopes de lectura por defecto: las escrituras requieren pedir scopes
adicionales de forma explícita.

No se prueba contra Belo real (ver PENDIENTES.md): los tests inyectan un servidor MCP falso.
"""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx2
from mcp import Client
from mcp.client.auth import OAuthClientProvider
from mcp.client.auth.exceptions import OAuthFlowError, OAuthTokenError
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.auth import (
    AuthorizationCodeResult,
    OAuthClientInformationFull,
    OAuthClientMetadata,
    OAuthToken,
)
from pydantic import ConfigDict, field_validator

# `offline_access` solo habilita el refresh token (no da acceso a datos); sin él la renovación
# depende de que Belo entregue refresh tokens sin pedirse. Si el servidor lo ignora, el flujo
# degrada a reconectar cuando el token expira (fail-closed, ver _handle_refresh_response).
SCOPES_LECTURA = (
    "account:read transactions:read contacts:read deposits:read transfers:read vaults:read"
    " offline_access"
)
_SCOPES_LECTURA = frozenset(SCOPES_LECTURA.split())
REDIRECT_URI_POR_DEFECTO = "http://localhost:8765/callback"
RUTA_CLIENTE_POR_DEFECTO = Path.home() / ".smart-lukas" / "oauth_cliente.json"
CLAVE_CLIENTE_OAUTH = "oauth_cliente_belo"


class AlmacenClientesOAuth:
    """Registro del cliente OAuth **de la app**, compartido entre usuarios y ejecuciones.

    El registro público se persiste fuera del repositorio (se puede elegir otra ruta con
    `BELO_OAUTH_CLIENTE_RUTA`). Los tokens de cada persona sí van cifrados al repositorio.
    """

    def __init__(self, ruta: str | Path | None = None, repo: Any = None):
        self._ruta = Path(ruta or os.getenv("BELO_OAUTH_CLIENTE_RUTA") or RUTA_CLIENTE_POR_DEFECTO)
        self._repo = repo

    def leer(self) -> OAuthClientInformationFull | None:
        """Con ``repo`` la fuente es la base (cifrada); el archivo solo se importa una vez."""
        if self._repo is None:
            return self._leer_archivo()
        crudo = self._repo.leer_config(CLAVE_CLIENTE_OAUTH)
        if crudo:
            return OAuthClientInformationFull.model_validate(json.loads(crudo))
        info = self._leer_archivo()
        if info is not None:
            self.guardar(info)  # migración única archivo -> base
        return info

    def _leer_archivo(self) -> OAuthClientInformationFull | None:
        if not self._ruta.exists():
            return None
        try:
            return OAuthClientInformationFull.model_validate(
                json.loads(self._ruta.read_text(encoding="utf-8"))
            )
        except (OSError, ValueError) as exc:
            raise RuntimeError(
                f"No se pudo leer el registro OAuth guardado en {self._ruta}; "
                "se detuvo el inicio para evitar registrar clientes duplicados."
            ) from exc

    def guardar(self, info: OAuthClientInformationFull) -> None:
        if info.client_secret or info.token_endpoint_auth_method not in (None, "none"):
            raise ValueError("Smart Lukas solo admite clientes OAuth públicos sin secreto.")
        if self._repo is not None:
            self._repo.guardar_config(
                CLAVE_CLIENTE_OAUTH, json.dumps(info.model_dump(mode="json", exclude_none=True)))
            return
        self._ruta.parent.mkdir(parents=True, exist_ok=True)
        fd, temporal = tempfile.mkstemp(
            prefix=f".{self._ruta.name}.", suffix=".tmp", dir=self._ruta.parent
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as archivo:
                json.dump(info.model_dump(mode="json", exclude_none=True), archivo, indent=2)
            os.chmod(temporal, 0o600)
            os.replace(temporal, self._ruta)
        finally:
            try:
                os.unlink(temporal)
            except FileNotFoundError:
                pass


class ErrorMcp(RuntimeError):
    """La tool respondió con error."""


class MetadatosOAuthLectura(OAuthClientMetadata):
    """Impide que el SDK amplíe los scopes solicitados con los publicados por Belo."""

    model_config = ConfigDict(validate_assignment=True)

    @field_validator("scope", mode="before")
    @classmethod
    def limitar_scopes(cls, _valor: str | None) -> str:
        return SCOPES_LECTURA


class ProveedorOAuthLectura(OAuthClientProvider):
    """Proveedor SDK que solo acepta tokens con scopes de consulta."""

    async def _initialize(self) -> None:
        await super()._initialize()
        if self.context.current_tokens:
            _validar_scopes_lectura(self.context.current_tokens.scope)

    async def _handle_token_response(self, response) -> None:
        if response.status_code in {200, 201}:
            datos = json.loads(await response.aread())
            _validar_scopes_lectura(datos.get("scope", self.context.client_metadata.scope))
        await super()._handle_token_response(response)

    async def _handle_refresh_response(self, response) -> bool:
        if response.status_code == 200:
            datos = json.loads(await response.aread())
            scope = datos.get("scope")
            if scope is None and self.context.current_tokens:
                scope = self.context.current_tokens.scope
            _validar_scopes_lectura(scope)
        return await super()._handle_refresh_response(response)


def _validar_scopes_lectura(scopes: str | None) -> None:
    """Rechaza permisos adicionales, incluidos los de escritura, en tokens OAuth."""
    adicionales = set((scopes or "").split()) - _SCOPES_LECTURA
    if adicionales:
        raise OAuthTokenError("Belo devolvió permisos fuera del alcance de solo lectura.")


class AlmacenTokensMcp:
    """`TokenStorage` del SDK respaldado por `Repositorio` (tokens cifrados).

    Los tokens son por usuario. El ``client_info`` es de la app: con ``clientes`` (recomendado)
    se guarda una sola vez en ``AlmacenClientesOAuth`` para todos los usuarios; sin ``clientes``
    se guarda por usuario (compatibilidad con tests). Si ``client_id`` trae un cliente ya
    registrado (``BELO_OAUTH_CLIENT_ID``), se siembra en el almacén compartido; si no hay nada,
    el SDK hace DCR y lo persiste con ``set_client_info``.
    """

    def __init__(self, repo: Any, usuario_id: int, *, client_id: str | None = None,
                 redirect_uri: str | None = None,
                 clientes: AlmacenClientesOAuth | None = None):
        self._repo = repo
        self._uid = usuario_id
        self._client_id = client_id
        self._redirect_uri = redirect_uri
        self._clientes = clientes

    def _leer(self) -> dict:
        crudo = self._repo.leer_token(self._uid)
        return json.loads(crudo) if crudo else {}

    def _escribir(self, clave: str, valor: dict) -> None:
        datos = self._leer()
        datos[clave] = valor
        self._repo.guardar_token(self._uid, json.dumps(datos))

    async def get_tokens(self) -> OAuthToken | None:
        d = self._leer().get("tokens")
        return OAuthToken.model_validate(d) if d else None

    async def set_tokens(self, tokens: OAuthToken) -> None:
        self._escribir("tokens", tokens.model_dump(mode="json", exclude_none=True))

    async def get_client_info(self) -> OAuthClientInformationFull | None:
        if self._clientes is not None:
            info = self._clientes.leer()
            if info is not None:
                if self._client_id and info.client_id != self._client_id:
                    raise OAuthFlowError(
                        "BELO_OAUTH_CLIENT_ID no coincide con el cliente OAuth persistido. "
                        "Deja la variable vacía para reutilizarlo o elimina el archivo "
                        "BELO_OAUTH_CLIENTE_RUTA para registrar otro."
                    )
                self._validar_redirect(info)
                return info
            if self._client_id:
                return OAuthClientInformationFull(
                    client_id=self._client_id,
                    client_name="Smart Lukas",
                    redirect_uris=[self._redirect_uri or REDIRECT_URI_POR_DEFECTO],
                    token_endpoint_auth_method="none",
                    scope=SCOPES_LECTURA,
                )
            return None
        d = self._leer().get("client_info")
        if d:
            return OAuthClientInformationFull.model_validate(d)
        if self._client_id:
            return OAuthClientInformationFull(
                client_id=self._client_id,
                client_name="Smart Lukas",
                redirect_uris=[self._redirect_uri or REDIRECT_URI_POR_DEFECTO],
                token_endpoint_auth_method="none",
                scope=SCOPES_LECTURA,
            )
        return None

    async def set_client_info(self, info: OAuthClientInformationFull) -> None:
        if self._clientes is not None:
            # El DCR del SDK llega aquí: se guarda una sola vez para toda la app.
            self._clientes.guardar(info)
            return
        self._escribir("client_info", info.model_dump(mode="json", exclude_none=True))

    def _validar_redirect(self, info: OAuthClientInformationFull) -> None:
        """Falla temprano si el redirect actual difiere del registro DCR persistido."""
        if not self._redirect_uri:
            return
        registrados = {str(u) for u in (info.redirect_uris or [])}
        if self._redirect_uri not in registrados:
            raise OAuthFlowError(
                "El cliente OAuth registrado no incluye el redirect de esta app "
                f"({self._redirect_uri}); tiene {sorted(registrados)}. Borra el archivo del "
                "cliente (BELO_OAUTH_CLIENTE_RUTA) o deja BELO_OAUTH_CLIENT_ID vacío para "
                "registrar de nuevo por DCR."
            )


@dataclass
class _AutorizacionPendiente:
    url: asyncio.Future[str]
    respuesta: asyncio.Future[AuthorizationCodeResult]
    tarea: asyncio.Task[list[str]] | None = None
    state_sdk: str | None = None
    vence: float = 0


class FlujoOAuthMcp:
    """Coordina el consentimiento OAuth del SDK con los endpoints web de Smart Lukas.

    ``client_id`` es opcional: vacío -> el SDK registra el cliente por DCR con el redirect de
    Smart Lukas (persistido en ``AlmacenClientesOAuth``); con valor -> usa ese cliente
    registrado (p. ej. uno creado a mano) y valida que su redirect coincida.
    """

    def __init__(self, repo: Any, url_mcp: str, client_id: str | None = None, *,
                 cliente_factory: Callable[..., Any] | None = None,
                 reloj: Callable[[], float] = time.monotonic, ttl: int = 600,
                 ruta_clientes: str | Path | None = None):
        self._repo = repo
        self._url_mcp = url_mcp
        self._client_id = client_id
        self._cliente_factory = cliente_factory or ClienteMcp
        self._reloj = reloj
        self._ttl = ttl
        self._pendientes: dict[str, _AutorizacionPendiente] = {}
        self._clientes = AlmacenClientesOAuth(ruta_clientes, repo=repo)
        self._inicio_lock = asyncio.Lock()

    @staticmethod
    async def _cancelar(pendiente: _AutorizacionPendiente) -> None:
        if not pendiente.respuesta.done():
            pendiente.respuesta.cancel()
        tarea = pendiente.tarea
        if tarea is not None and not tarea.done():
            tarea.cancel()
            try:
                await tarea
            except asyncio.CancelledError:
                pass

    async def iniciar(self, usuario_id: int, state: str, redirect_uri: str) -> str:
        """Inicia el handshake SDK y devuelve la URL para redirigir a Belo."""
        async with self._inicio_lock:
            return await self._iniciar(usuario_id, state, redirect_uri)

    async def _iniciar(self, usuario_id: int, state: str, redirect_uri: str) -> str:
        if state in self._pendientes:
            raise OAuthFlowError("Ya hay una autorización iniciada con este state.")

        loop = asyncio.get_running_loop()
        url: asyncio.Future[str] = loop.create_future()
        respuesta: asyncio.Future[AuthorizationCodeResult] = loop.create_future()
        pendiente = _AutorizacionPendiente(url=url, respuesta=respuesta,
                                           vence=self._reloj() + self._ttl)

        async def redirect_handler(auth_url: str) -> None:
            partes = urlsplit(auth_url)
            parametros = parse_qsl(partes.query, keep_blank_values=True)
            pendiente.state_sdk = next((v for k, v in parametros if k == "state"), None)
            if not pendiente.state_sdk:
                raise OAuthFlowError("El servidor OAuth no generó un state.")
            parametros = [(k, v) for k, v in parametros if k != "state"]
            parametros.append(("state", state))
            url.set_result(urlunsplit(partes._replace(query=urlencode(parametros))))

        async def callback_handler() -> AuthorizationCodeResult:
            r = await respuesta
            if pendiente.state_sdk is None:
                raise OAuthFlowError("No se pudo validar el state de OAuth.")
            return AuthorizationCodeResult(code=r.code, state=pendiente.state_sdk, iss=r.iss)

        almacenamiento = AlmacenTokensMcp(
            self._repo, usuario_id, client_id=self._client_id, redirect_uri=redirect_uri,
            clientes=self._clientes,
        )
        auth = crear_autenticacion(
            self._url_mcp,
            almacenamiento,
            redirect_handler=redirect_handler,
            callback_handler=callback_handler,
            redirect_uri=redirect_uri,
        )
        cliente = self._cliente_factory(self._url_mcp, auth=auth)
        tarea = asyncio.create_task(cliente.listar_tools())
        pendiente.tarea = tarea
        self._pendientes[state] = pendiente

        try:
            terminados, _ = await asyncio.wait(
                (url, tarea), return_when=asyncio.FIRST_COMPLETED
            )
            if tarea in terminados and not url.done():
                tarea.result()
                raise OAuthFlowError("El servidor MCP no inició la autorización OAuth.")
            return url.result()
        except asyncio.CancelledError:
            self._pendientes.pop(state, None)
            await self._cancelar(pendiente)
            raise
        except Exception:
            self._pendientes.pop(state, None)
            await self._cancelar(pendiente)
            raise

    async def completar(self, state: str, code: str = "", error: str = "", issuer: str = "") -> list[str]:
        """Entrega el callback al SDK, que intercambia el código y cifra los tokens."""
        pendiente = self._pendientes.pop(state, None)
        if pendiente is None:
            raise OAuthFlowError("El enlace de autorización no existe o venció.")
        if pendiente.vence <= self._reloj():
            await self._cancelar(pendiente)
            raise OAuthFlowError("El enlace de autorización no existe o venció.")
        if pendiente.tarea is None:
            raise OAuthFlowError("No hay una autorización MCP activa.")
        if error or not code:
            await self._cancelar(pendiente)
            return []

        pendiente.respuesta.set_result(
            AuthorizationCodeResult(code=code, state=state, iss=issuer or None)
        )
        tarea = pendiente.tarea
        if tarea is None:
            raise OAuthFlowError("No hay una autorización MCP activa.")
        return await tarea


def crear_autenticacion(
    url: str,
    almacen_tokens: AlmacenTokensMcp,
    *,
    redirect_handler: Callable[[str], Awaitable[None]] | None = None,
    callback_handler: Callable[[], Awaitable[Any]] | None = None,
    scopes: str = SCOPES_LECTURA,
    redirect_uri: str = REDIRECT_URI_POR_DEFECTO,
) -> ProveedorOAuthLectura:
    """Proveedor OAuth para httpx: cliente público (sin secreto), PKCE y refresh automáticos."""
    es_remoto = not redirect_uri.startswith(("http://localhost", "http://127.0.0.1"))
    meta = MetadatosOAuthLectura(
        client_name="Smart Lukas",
        redirect_uris=[redirect_uri],
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        token_endpoint_auth_method="none",
        scope=scopes,
        application_type="web" if es_remoto else "native",
    )
    return ProveedorOAuthLectura(
        server_url=url,
        client_metadata=meta,
        storage=almacen_tokens,
        redirect_handler=redirect_handler,
        callback_handler=callback_handler,
    )


class ClienteMcp:
    """Llama herramientas del MCP. `servidor` permite inyectar un servidor falso en memoria."""

    def __init__(self, url: str | None = None, *, auth: Any = None, servidor: Any = None):
        self.url = url or os.getenv("BELO_MCP_URL", "")
        self._auth = auth
        self._servidor = servidor

    def _destino(self):
        if self._servidor is not None:
            return self._servidor
        http = httpx2.AsyncClient(auth=self._auth, follow_redirects=False, timeout=30)
        return streamable_http_client(self.url, http_client=http)

    async def listar_tools(self) -> list[str]:
        async with Client(self._destino()) as c:
            return [t.name for t in (await c.list_tools()).tools]

    async def llamar_tool(self, nombre: str, argumentos: dict | None = None) -> Any:
        """Devuelve el JSON estructurado (o el texto parseado); lanza `ErrorMcp` si `isError`."""
        async with Client(self._destino()) as c:
            r = await c.call_tool(nombre, argumentos or {})
        if r.is_error:
            texto = " ".join(getattr(b, "text", "") for b in r.content)
            raise ErrorMcp(f"{nombre}: {texto}".strip())
        if r.structured_content is not None:
            return r.structured_content
        texto = "".join(getattr(b, "text", "") for b in r.content)
        try:
            return json.loads(texto)
        except ValueError:
            return texto

    def llamar_tool_sync(self, nombre: str, argumentos: dict | None = None) -> Any:
        """Versión síncrona: sirve como `caller` de `BeloMcpBanco`."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.llamar_tool(nombre, argumentos))
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, self.llamar_tool(nombre, argumentos)).result()
