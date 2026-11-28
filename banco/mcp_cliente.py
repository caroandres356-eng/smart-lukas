"""Cliente MCP de Belo con OAuth 2.1 (PKCE S256, cliente público, refresh token).

Usa el SDK oficial `mcp` (Streamable HTTP). Los tokens y el registro del cliente se guardan
cifrados en `almacen/` (un solo JSON por usuario). Scopes de lectura por defecto: las escrituras
requieren pedir scopes adicionales de forma explícita.

No se prueba contra Belo real (ver PENDIENTES.md): los tests inyectan un servidor MCP falso.
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any, Awaitable, Callable

import httpx2
from mcp import Client
from mcp.client.auth import OAuthClientProvider
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.auth import OAuthClientInformationFull, OAuthClientMetadata, OAuthToken

SCOPES_LECTURA = (
    "account:read transactions:read contacts:read deposits:read transfers:read vaults:read"
)
REDIRECT_URI_POR_DEFECTO = "http://localhost:8765/callback"


class ErrorMcp(RuntimeError):
    """La tool respondió con error."""


class AlmacenTokensMcp:
    """`TokenStorage` del SDK respaldado por `Repositorio` (tokens cifrados)."""

    def __init__(self, repo: Any, usuario_id: int):
        self._repo = repo
        self._uid = usuario_id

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
        d = self._leer().get("client_info")
        return OAuthClientInformationFull.model_validate(d) if d else None

    async def set_client_info(self, info: OAuthClientInformationFull) -> None:
        self._escribir("client_info", info.model_dump(mode="json", exclude_none=True))


def crear_autenticacion(
    url: str,
    almacen_tokens: AlmacenTokensMcp,
    *,
    redirect_handler: Callable[[str], Awaitable[None]],
    callback_handler: Callable[[], Awaitable[Any]],
    scopes: str = SCOPES_LECTURA,
    redirect_uri: str = REDIRECT_URI_POR_DEFECTO,
) -> OAuthClientProvider:
    """Proveedor OAuth para httpx: cliente público (sin secreto), PKCE y refresh automáticos."""
    meta = OAuthClientMetadata(
        client_name="Smart Lukas",
        redirect_uris=[redirect_uri],
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        token_endpoint_auth_method="none",
        scope=scopes,
    )
    return OAuthClientProvider(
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
        return asyncio.run(self.llamar_tool(nombre, argumentos))
