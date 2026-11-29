"""Selector de adaptadores según BANCO_MODO en el .env (Persona 1).

    BANCO_MODO=fakes      -> fakes (funciona hoy, por defecto)
    BANCO_MODO=simulado   -> banco.simulado + banco.mercado + banco.reloj (Persona 1)
    BANCO_MODO=api        -> banco.belo_api (cuando lleguen credenciales)
    BANCO_MODO=mcp        -> banco.belo_mcp (cuando lleguen credenciales)

El resto del código solo llama a estas tres funciones; nunca importa un adaptador directo.
"""

from __future__ import annotations

import os
from datetime import date

from core.puertos import BancoPort, MercadoPort, Reloj

MODOS = ("fakes", "simulado", "api", "mcp")
_FECHA_INICIO_SIMULADO = date(2026, 11, 1)
_SQLITE_POR_DEFECTO = "banco/datos/registro.sqlite"


def _validar_modo(modo: str) -> str:
    modo = modo.strip().lower() or "fakes"
    if modo not in MODOS:
        raise ValueError(f"BANCO_MODO='{modo}' no es válido. Opciones: {', '.join(MODOS)}")
    return modo


def modo_actual() -> str:
    return _validar_modo(os.getenv("BANCO_MODO", "fakes"))


def _pendiente(modo: str, que: str) -> NotImplementedError:
    quien = "Persona 1 (banco)" if modo == "simulado" else "Persona 1 (banco) - pendiente credenciales de Belo"
    return NotImplementedError(f"{quien}: {que} para BANCO_MODO={modo}")


def obtener_reloj(modo: str | None = None) -> Reloj:
    modo = modo_actual() if modo is None else _validar_modo(modo)
    if modo == "fakes":
        from fakes.fakes import RelojFalso

        return RelojFalso()

    if modo in ("api", "mcp"):
        from banco.reloj import RelojReal

        return RelojReal()

    from banco.reloj import RelojSimulado

    return RelojSimulado(_FECHA_INICIO_SIMULADO)


def obtener_mercado(modo: str | None = None) -> MercadoPort:
    modo = modo_actual() if modo is None else _validar_modo(modo)
    if modo == "fakes":
        from fakes.fakes import MercadoFalso

        return MercadoFalso()

    from banco.mercado import MercadoSocrata

    return MercadoSocrata()


def obtener_banco(reloj: Reloj | None = None, *, modo: str | None = None) -> BancoPort:
    modo = modo_actual() if modo is None else _validar_modo(modo)
    if modo == "fakes":
        from fakes.fakes import BancoFalso

        return BancoFalso()

    if modo == "simulado":
        from banco.registro import Registro
        from banco.simulado import BancoSimulado

        ruta_sqlite = (os.getenv("BANCO_SQLITE_PATH") or _SQLITE_POR_DEFECTO).strip() or _SQLITE_POR_DEFECTO
        return BancoSimulado(
            reloj or obtener_reloj(modo),
            mercado=obtener_mercado(modo),
            registro=Registro(ruta_sqlite),
        )

    if modo == "api":
        from banco.belo_api import BeloApiBanco

        banco = BeloApiBanco()
        if banco.esta_configurado():
            return banco
        raise _pendiente("api", "obtener_banco")

    from banco.belo_mcp import BeloMcpBanco

    banco = BeloMcpBanco()
    if banco.esta_configurado():
        return banco
    raise _pendiente("mcp", "obtener_banco")


def obtener_banco_belo(reloj: Reloj | None = None):
    """Adaptador `BeloMcpBanco` (las 18 tools de Belo) según BANCO_MODO.

    - `simulado`/`fakes`: BeloMcpBanco sobre `BeloSimulado` en memoria (escritura habilitada, sin red).
    - `mcp`: BeloMcpBanco real (URL de `BELO_MCP_URL`; escritura según `BELO_ESCRITURA_HABILITADA`).
    - `api`: no aplica (no hay API REST para este adaptador).
    """
    modo = modo_actual()
    from banco.belo_mcp import BeloMcpBanco

    if modo in ("fakes", "simulado"):
        from banco.belo_simulado import BeloSimulado

        reloj = reloj or obtener_reloj()
        sim = BeloSimulado(ahora=reloj.ahora)
        return BeloMcpBanco(caller=sim.llamar, escritura=True)

    if modo == "mcp":
        banco = BeloMcpBanco()
        if banco.esta_configurado():
            return banco
        raise _pendiente("mcp", "obtener_banco_belo")

    raise _pendiente("api", "obtener_banco_belo (usa BANCO_MODO=mcp)")


def obtener_banco_mcp_usuario(repo, usuario_id: int, *, client_id: str | None = None,
                              redirect_uri: str = "", modo: str | None = None,
                              url_mcp: str | None = None, ruta_clientes: str | None = None):
    """Crea un adaptador MCP de solo lectura con OAuth aislado por usuario.

    ``client_id`` es opcional: vacío -> DCR automático del SDK en el primer consentimiento
    (cliente compartido persistente, sin duplicados). Con valor -> usa ese cliente registrado.
    """
    modo = modo_actual() if modo is None else _validar_modo(modo)
    if modo != "mcp":
        raise _pendiente(modo, "obtener_banco_mcp_usuario (requiere BANCO_MODO=mcp)")

    from banco.belo_mcp import BeloMcpBanco
    from banco.mcp_cliente import AlmacenClientesOAuth, AlmacenTokensMcp, ClienteMcp, crear_autenticacion

    url = url_mcp or os.getenv("BELO_MCP_URL", "https://b2b.belo.app/mcp")
    almacenamiento = AlmacenTokensMcp(
        repo, usuario_id, client_id=client_id, redirect_uri=redirect_uri,
        clientes=AlmacenClientesOAuth(ruta_clientes, repo=repo),
    )
    auth = crear_autenticacion(url, almacenamiento, redirect_uri=redirect_uri)
    cliente = ClienteMcp(url, auth=auth)
    return BeloMcpBanco(cliente=cliente, escritura=False)
