"""Adaptador del MCP de Belo sobre `banco.mcp_cliente` cumpliendo `BancoPort`.

Usa los nombres `belo_*` exactos de `docs/belo/belo-mcp-input-schemas.json`.
- Lectura: las 11 tools de lectura, siempre disponibles.
- Escritura (preview/confirm): implementada pero apagada; se activa con
  `BELO_ESCRITURA_HABILITADA=true`. Nunca se llama `belo_accept_pix_payout_terms`
  (acto legal de la persona). Tras un timeout se consulta `belo_get_transaction`.

Todo lo que devuelve lleva `fuente="belo"`; el dinero pasa a `Decimal` desde string.
"""

from __future__ import annotations

import os
from decimal import Decimal
from typing import Any, Callable

import httpx2
from mcp.client.auth.exceptions import OAuthFlowError

from banco.belo_api import (
    PENDIENTE,
    _limpiar,
    _parsear_movimientos,
    _parsear_rendimiento,
    _parsear_saldos,
)
from banco.mcp_cliente import ErrorMcp
from core.modelos import Cotizacion, Moneda, Movimiento, Operacion, Rendimiento, Resultado, Saldo

# Método Python → herramienta MCP real.
TOOLS_POR_DEFECTO: dict[str, str] = {
    "saldos": "belo_get_balances",
    "rendimiento": "belo_list_vaults",
    "movimientos": "belo_list_transactions",
    "transaccion": "belo_get_transaction",
    "direcciones_deposito": "belo_get_deposit_addresses",
    "redes": "belo_get_transfer_networks",
    "contactos": "belo_list_contacts",
    "contacto": "belo_get_contact",
    "bovedas": "belo_list_vaults",
    "boveda": "belo_get_vault",
    "destinatario_pix": "belo_find_pix_recipient",
    "precio_pix": "belo_get_pix_payout_price",
    # Escritura (protegidas por bandera):
    "preview_swap": "belo_preview_swap",
    "preview_transfer": "belo_preview_transfer",
    "preview_pix": "belo_preview_pix_payout",
    "confirm_swap": "belo_confirm_swap",
    "confirm_transfer": "belo_confirm_transfer",
    "confirm_pix": "belo_confirm_pix_payout",
}

TOOLS_LECTURA = frozenset(
    {
        "belo_get_balances", "belo_get_deposit_addresses", "belo_list_transactions",
        "belo_get_transaction", "belo_get_transfer_networks", "belo_list_contacts",
        "belo_get_contact", "belo_list_vaults", "belo_get_vault",
        "belo_find_pix_recipient", "belo_get_pix_payout_price",
    }
)
TOOLS_ESCRITURA = frozenset(
    {
        "belo_preview_swap", "belo_preview_transfer", "belo_preview_pix_payout",
        "belo_confirm_swap", "belo_confirm_transfer", "belo_confirm_pix_payout",
    }
)


class EscrituraDeshabilitada(RuntimeError):
    """Se intentó una tool de escritura con `BELO_ESCRITURA_HABILITADA` apagada."""


class ErrorConsultaBelo(RuntimeError):
    """No se pudo completar o interpretar una consulta de Belo."""


def _bandera(valor: str | None) -> bool:
    return (valor or "").strip().lower() in ("1", "true", "yes", "si", "sí")


def _limpio(args: dict) -> dict:
    return dict((k, v) for k, v in args.items() if v is not None)


class BeloMcpBanco:
    """Adaptador del MCP de Belo.

    Parámetros:
        url:        URL del MCP (por defecto `BELO_MCP_URL`).
        cliente:    `ClienteMcp` ya armado (con OAuth) o un fake con `llamar_tool_sync`.
        caller:     función `(tool, argumentos) -> Any`; tiene prioridad sobre `cliente`.
        escritura:  fuerza la bandera de escritura (por defecto `BELO_ESCRITURA_HABILITADA`).
    """

    def __init__(
        self,
        url: str | None = None,
        *,
        cliente: Any = None,
        caller: Callable[[str, dict], Any] | None = None,
        escritura: bool | None = None,
    ) -> None:
        self.url: str | None = _limpiar(os.getenv("BELO_MCP_URL") if url is None else url, quitar_barra=True)
        self._cliente = cliente
        self._caller = caller
        self.escritura_habilitada = (
            _bandera(os.getenv("BELO_ESCRITURA_HABILITADA")) if escritura is None else escritura
        )

    def esta_configurado(self) -> bool:
        """`True` si hay URL, cliente o caller."""
        return bool(self.url or self._cliente is not None or self._caller is not None)

    # ---------------------------------------------------------------------- interno

    def _llamar_tool(self, nombre_tool: str, argumentos: dict) -> Any:
        if nombre_tool not in TOOLS_LECTURA and nombre_tool not in TOOLS_ESCRITURA:
            raise ValueError(f"Tool no permitida: {nombre_tool}")
        if nombre_tool in TOOLS_ESCRITURA and not self.escritura_habilitada:
            raise EscrituraDeshabilitada(
                f"{nombre_tool}: escritura apagada (BELO_ESCRITURA_HABILITADA=false)"
            )
        if not self.esta_configurado():
            raise NotImplementedError(PENDIENTE)
        try:
            if self._caller is not None:
                return self._caller(nombre_tool, argumentos)
            if self._cliente is None:
                from banco.mcp_cliente import ClienteMcp

                self._cliente = ClienteMcp(self.url)
            return self._cliente.llamar_tool_sync(nombre_tool, argumentos)
        except httpx2.TimeoutException as exc:
            raise TimeoutError("La consulta MCP de Belo agotó el tiempo de espera.") from exc
        except (ErrorMcp, OAuthFlowError, httpx2.HTTPError) as exc:
            raise ErrorConsultaBelo("No se pudo consultar Belo. Revisa la conexión y la autorización.") from exc

    def _t(self, clave: str, **args: Any) -> Any:
        return self._llamar_tool(TOOLS_POR_DEFECTO[clave], _limpio(args))

    # ---------------------------------------------------------------------- lectura

    def saldos(self) -> list[Saldo]:
        try:
            return _parsear_saldos(self._t("saldos"))
        except (KeyError, TypeError, ValueError) as exc:
            raise ErrorConsultaBelo("Belo devolvió un formato de saldos no reconocido; no se asumió saldo cero.") from exc

    def rendimiento(self, moneda: Moneda) -> Rendimiento:
        """Rendimiento asociado al activo en `belo_get_balances`."""
        try:
            return _parsear_rendimiento(self._t("saldos"), moneda=moneda)
        except (KeyError, TypeError, ValueError) as exc:
            raise ErrorConsultaBelo(f"No se pudo leer el rendimiento de {moneda} desde Belo.") from exc

    def movimientos(self, **filtros: Any) -> list[Movimiento]:
        try:
            return _parsear_movimientos(self._t("movimientos", **filtros))
        except (KeyError, TypeError, ValueError) as exc:
            raise ErrorConsultaBelo("Belo devolvió movimientos con un formato no reconocido.") from exc

    def transaccion(self, transaccion_id: str) -> Any:
        return self._t("transaccion", transactionId=transaccion_id)

    def direcciones_deposito(self, moneda: Moneda | None = None) -> Any:
        return self._t("direcciones_deposito", currency=moneda)

    def redes_transferencia(self, moneda: Moneda) -> Any:
        return self._t("redes", currency=moneda)

    def contactos(self, tipo: str | None = None, buscar: str | None = None) -> Any:
        return self._t("contactos", addressType=tipo, search=buscar)

    def contacto(self, contacto_id: str) -> Any:
        return self._t("contacto", contactId=contacto_id)

    def bovedas(self, moneda: Moneda | None = None) -> Any:
        return self._t("bovedas", currencyCode=moneda)

    def boveda(self, boveda_id: str) -> Any:
        return self._t("boveda", vaultId=boveda_id)

    def buscar_destinatario_pix(self, direccion: str) -> Any:
        return self._t("destinatario_pix", address=direccion)

    def precio_pix(self, monto_brl: str | Decimal) -> Any:
        return self._t("precio_pix", brlAmount=str(monto_brl))

    # ---------------------------------------------------------------------- escritura (protegida)

    def preview_swap(self, par: str, monto: str | Decimal, moneda_monto: Moneda, tipo: str) -> Any:
        return self._t(
            "preview_swap", pairCode=par, quoteAmount=str(monto), quoteCurrency=moneda_monto, type=tipo
        )

    def preview_transfer(
        self,
        direccion: str,
        tipo_direccion: str | None,
        monto: str | Decimal,
        moneda: Moneda,
        moneda_monto: Moneda | None = None,
    ) -> Any:
        return self._t(
            "preview_transfer", address=direccion, addressType=tipo_direccion,
            quoteAmount=str(monto), currency=moneda, quoteCurrency=moneda_monto,
        )

    def preview_pix(self, direccion: str, monto: str | Decimal) -> Any:
        return self._t("preview_pix", address=direccion, amount=str(monto))

    def confirmar(self, tipo: str, transaccion_id: str, esperar_aprobacion: bool = False) -> Any:
        """Confirma un preview (`swap`, `transfer` o `pix`); la aprobación final es de la persona en Belo."""
        claves = {"swap": "confirm_swap", "transfer": "confirm_transfer", "pix": "confirm_pix"}
        if tipo not in claves:
            raise ValueError(f"Tipo de confirmación desconocido: {tipo}")
        try:
            return self._t(claves[tipo], transactionId=transaccion_id, waitForApproval=esperar_aprobacion)
        except (TimeoutError, OSError):
            # Nunca reintentar a ciegas: consultar el estado primero.
            return self.transaccion(transaccion_id)

    # ---------------------------------------------------------------------- BancoPort

    def cotizacion(self, desde: Moneda, hacia: Moneda) -> Cotizacion:
        """No usa preview: en Belo MCP una cotización crea una orden y requiere permiso de escritura."""
        if not self.escritura_habilitada:
            raise EscrituraDeshabilitada("La cotización MCP requiere una acción explícita de escritura.")
        raise NotImplementedError(
            f"No hay cotización de solo lectura para {desde}/{hacia}; no se invoca belo_preview_swap."
        )

    def ejecutar(self, op: Operacion) -> Resultado:
        """La ejecución real es preview → confirmar con aprobación de la persona; no hay atajo."""
        raise NotImplementedError("Usa preview_*/confirmar con aprobación de la persona en Belo")
