"""Cablea la conexión con Belo para la app y el bot (única fuente de verdad del cableado).

Con ``BANCO_MODO=mcp`` arma el flujo OAuth real de solo lectura:
- ``BELO_OAUTH_CLIENT_ID`` vacío -> el SDK registra el cliente público por DCR en el primer
  ``/conectar``, con el redirect de Smart Lukas (``<PUBLIC_BASE_URL>/oauth/belo/callback``),
  y lo persiste fuera del repositorio (un solo cliente para todos).
- Con ``BELO_OAUTH_CLIENT_ID`` -> usa ese cliente; Belo valida que el redirect registrado coincida.

En otros modos entrega las herramientas con el banco simulado/fakes. ``armar_conexion_belo``
la usan ``scripts/arrancar.py`` y ``servidor/principal.py`` para no duplicar lógica.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Callable

URL_MCP_DEFECTO = "https://b2b.belo.app/mcp"


@dataclass
class ConexionBelo:
    iniciar_oauth: Callable[[int, str], Any] | None
    completar_oauth: Callable[[str, str, str, str], Any] | None
    crear_herramientas: Callable[[int], Any]
    redirect_uri: str
    public_base_url: str

    @property
    def oauth_activo(self) -> bool:
        return self.iniciar_oauth is not None

    @property
    def oauth_manual(self) -> bool:
        """True si Belo devuelve a una dirección local (loopback) y la persona debe pegarla en el bot."""
        return bool(self.redirect_uri) and not self.redirect_uri.startswith(self.public_base_url or "\0")


def _cargar_tasas_usd(banco: Any = None, modo: str = "simulado") -> dict[str, Decimal]:
    """Obtiene la tasa COP/COLt -> USD usando el banco (simulado) o MercadoSocrata (mcp)."""
    if banco is not None and modo != "mcp":
        try:
            c = banco.cotizacion("USD", "COP")
            if c and c.tasa > 0:
                t = Decimal("1") / Decimal(c.tasa)
                return {"COP": t, "COLt": t}
        except Exception:
            pass
    try:
        from banco.mercado import MercadoSocrata

        serie = MercadoSocrata().historico("USD", "COP", 1)
        if serie and serie[-1].tasa > 0:
            t = Decimal("1") / Decimal(serie[-1].tasa)
            return {"COP": t, "COLt": t}
    except Exception:
        pass
    return {}


ACTIVOS_REDES = ("USDC", "USDT", "COLt")
TTL_REDES_S = 120.0
_CACHE_REDES: dict = {}


def _cargar_redes_y_conocidos(banco: Any, uid: int, fuente: str, ahora: Callable[[], float] = time.monotonic):
    """Redes (``belo_get_transfer_networks``) y contactos (``belo_list_contacts``), con caché corta por usuario.

    Si Belo falla devuelve listas vacías (el verificador queda sin conocidos, no inventa datos).
    """
    from agente.herramientas import RedTransferencia
    from motor.verificador import Destinatario

    clave = (uid, fuente)
    hit = _CACHE_REDES.get(clave)
    if hit and ahora() - hit[0] < TTL_REDES_S:
        return list(hit[1][0]), list(hit[1][1])
    redes: list = []
    conocidos: list = []
    for activo in ACTIVOS_REDES:
        try:
            for r in (banco.redes_transferencia(activo) or {}).get("networks", []):
                redes.append(RedTransferencia(
                    nombre=str(r["network"]), activo=activo,
                    comision=Decimal(str(r.get("fee", "0"))), fuente=fuente))
        except Exception:
            continue
    try:
        for c in (banco.contactos() or {}).get("contacts", []):
            conocidos.append(Destinatario(
                nombre=str(c["name"]), direccion=str(c["address"]), red=str(c.get("addressType", ""))))
    except Exception:
        pass
    if redes or conocidos:
        _CACHE_REDES[clave] = (ahora(), (redes, conocidos))
    return list(redes), list(conocidos)


def _direcciones(banco: Any):
    """Función `activo -> direcciones` sobre `belo_get_deposit_addresses` (solo lectura)."""
    return lambda activo=None: banco.direcciones_deposito(activo)


def _belo_simulado_lectura() -> Any:
    """Belo simulado (solo lectura) para redes y contactos cuando el banco no los expone."""
    from banco.belo_mcp import BeloMcpBanco
    from banco.belo_simulado import BeloSimulado

    return BeloMcpBanco(caller=BeloSimulado().llamar, escritura=False)


def armar_conexion_belo(env: dict, repo) -> ConexionBelo:
    """Devuelve el cableado según ``BANCO_MODO`` (mcp real o simulado/fakes)."""
    from agente.herramientas import Contexto, Herramientas
    from banco.fabrica import obtener_banco, obtener_banco_mcp_usuario

    modo = (env.get("BANCO_MODO") or "simulado").strip().lower()
    publico = (env.get("PUBLIC_BASE_URL") or "").rstrip("/")

    if modo == "api":
        raise ValueError("Smart Lukas usa el MCP de Belo; BANCO_MODO=api no está soportado.")

    if modo != "mcp":
        banco = obtener_banco(modo=modo)
        fuente = "simulado" if modo in ("fakes", "simulado") else "belo"

        def crear_herramientas(uid: int, _banco=banco, _fuente=fuente) -> Herramientas:
            origen = _banco if hasattr(_banco, "redes_transferencia") else _belo_simulado_lectura()
            redes, conocidos = _cargar_redes_y_conocidos(origen, uid, _fuente)
            return Herramientas(Contexto(
                repo=repo, usuario_id=uid, banco=_banco, fuente_datos=_fuente,
                tasas_usd=_cargar_tasas_usd(_banco, modo), redes=redes, conocidos=conocidos,
                direcciones=_direcciones(origen),
            ))

        return ConexionBelo(None, None, crear_herramientas, "", publico)

    if not publico:
        raise ValueError(
            "BANCO_MODO=mcp necesita PUBLIC_BASE_URL (ej. http://127.0.0.1:8080) para el "
            "callback /oauth/belo/callback."
        )

    # Belo solo acepta redirect http de loopback o https de hosts en su lista permitida. Si el host del
    # servidor no está permitido, BELO_REDIRECT_URI=http://127.0.0.1:<puerto>/callback activa el modo
    # manual: la persona pega en el bot la dirección a la que la devolvió Belo.
    redirect_uri = (env.get("BELO_REDIRECT_URI") or "").strip() or publico + "/oauth/belo/callback"
    client_id = (env.get("BELO_OAUTH_CLIENT_ID") or "").strip() or None
    from banco.mcp_cliente import FlujoOAuthMcp

    url_mcp = env.get("BELO_MCP_URL") or URL_MCP_DEFECTO
    ruta_clientes = env.get("BELO_OAUTH_CLIENTE_RUTA") or None
    flujo = FlujoOAuthMcp(repo, url_mcp, client_id, ruta_clientes=ruta_clientes)

    async def iniciar_oauth(usuario_id: int, state: str) -> str:
        return await flujo.iniciar(usuario_id, state, redirect_uri)

    async def completar_oauth(state: str, code: str, error: str, issuer: str) -> list[str]:
        return await flujo.completar(state, code, error, issuer)

    def crear_herramientas(uid: int) -> Herramientas:
        banco_usuario = obtener_banco_mcp_usuario(
            repo, uid, client_id=client_id, redirect_uri=redirect_uri, modo=modo,
            url_mcp=url_mcp, ruta_clientes=ruta_clientes,
        )
        redes, conocidos = _cargar_redes_y_conocidos(banco_usuario, uid, "belo")
        return Herramientas(Contexto(
            repo=repo, usuario_id=uid, banco=banco_usuario, fuente_datos="belo",
            tasas_usd=_cargar_tasas_usd(banco_usuario, modo), redes=redes, conocidos=conocidos,
            direcciones=_direcciones(banco_usuario),
        ))

    return ConexionBelo(iniciar_oauth, completar_oauth, crear_herramientas, redirect_uri, publico)
