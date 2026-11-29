"""Belo simulado: imita las 18 tools `belo_*` con el mismo formato de respuesta.

Se usa como `cliente` (tiene `llamar_tool_sync`) o `caller` de `BeloMcpBanco`, así el adaptador real
se prueba sin red. Todo es simulado (`fuente="simulado"`); nunca toca Belo.

Flujo de escritura: `preview_*` crea una transacción `preview` → `confirm_*` la pasa a
`awaiting_approval` → `aprobar(id)` (la persona en Belo) la deja `completed` y mueve saldos.
Confirmar dos veces es idempotente: no duplica ni mueve dinero extra.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal
from typing import Any, Callable

FUENTE = "simulado"
_NS = uuid.UUID("00000000-0000-4000-8000-000000000030")
_CERO = Decimal("0")

# Tasa: unidades de `hacia` por 1 de `desde`.
TASAS: dict[tuple[str, str], Decimal] = {
    ("USDC", "COLt"): Decimal("4000"),
    ("USDT", "COLt"): Decimal("3995"),
    ("USDC", "USDT"): Decimal("1"),
}
COMISION_SWAP = Decimal("0.002")
BRL_POR_USDT = Decimal("5.5")
COMISION_PIX_BRL = Decimal("1.5")

REDES: dict[str, list[dict[str, Any]]] = {
    "USDC": [("TRON", "1.00"), ("POLYGON", "0.10"), ("ETHEREUM", "5.00"), ("BASE", "0.05")],
    "USDT": [("TRON", "1.00"), ("POLYGON", "0.15"), ("ETHEREUM", "6.00")],
    "COLt": [("POLYGON", "400"), ("BASE", "200")],
}
REDES = {
    mon: [{"network": n, "addressType": n, "fee": f, "currency": mon, "minAmount": "1"} for n, f in lst]
    for mon, lst in REDES.items()
}

DIRECCIONES_PIX = {"lukas@pix.test": "Lukas Demo (PIX simulado)", "11122233344": "Proveedor Brasil Ltda"}


def _q(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.00000001"), rounding=ROUND_DOWN)


def _s(x: Decimal) -> str:
    texto = format(_q(x), "f")
    return texto.rstrip("0").rstrip(".") if "." in texto else texto


class BeloSimulado:
    """Servidor MCP falso en memoria con las 18 tools de Belo."""

    def __init__(
        self,
        saldos: dict[str, str | Decimal] | None = None,
        *,
        ahora: Callable[[], datetime] | None = None,
    ) -> None:
        base = {"USDC": "1000", "USDT": "500", "COLt": "2000000"} if saldos is None else saldos
        self._saldos: dict[str, Decimal] = {m: Decimal(str(v)) for m, v in base.items()}
        self._ahora = ahora or (lambda: datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc))
        self._tx: dict[str, dict[str, Any]] = {}
        self._orden: list[str] = []
        self._n = 0
        self.llamadas: list[tuple[str, dict]] = []
        self.terminos_pix_aceptados = False
        self._contactos = [
            {"id": "a1b2c3d4e5f6a1b2c3d4e5f6", "name": "Cliente Demo", "addressType": "BELOTAG", "address": "@cliente"},
            {"id": "b1b2c3d4e5f6a1b2c3d4e5f7", "name": "Proveedor Pix", "addressType": "PIX", "address": "lukas@pix.test"},
            {"id": "c1b2c3d4e5f6a1b2c3d4e5f8", "name": "Wallet propia", "addressType": "POLYGON", "address": "0xSIMULADA"},
        ]
        self._bovedas = [
            {"id": "1", "currencyCode": "USDC", "currency": "USDC", "annual_rate": "0.045", "name": "Bóveda USDC"},
            {"id": "2", "currencyCode": "USDT", "currency": "USDT", "annual_rate": "0.040", "name": "Bóveda USDT"},
        ]

    # ------------------------------------------------------------------ utilidades públicas

    def llamar_tool_sync(self, tool: str, argumentos: dict | None = None) -> Any:
        return self.llamar(tool, argumentos or {})

    def saldo(self, moneda: str) -> Decimal:
        return self._saldos.get(moneda, _CERO)

    def simular_deposito(self, moneda: str, monto: str | Decimal, descripcion: str = "Depósito de cliente") -> str:
        """Un cliente deposita (dinero observado): sube el saldo y queda un movimiento `deposit`."""
        monto = Decimal(str(monto))
        self._saldos[moneda] = self.saldo(moneda) + monto
        tx = self._nueva_tx("deposit", moneda, monto, descripcion, "completed")
        return tx["id"]

    def aprobar(self, transaccion_id: str) -> dict:
        """La persona aprueba en Belo: `awaiting_approval` → `completed` y se mueven los saldos."""
        tx = self._buscar(transaccion_id)
        if tx["status"] == "completed":
            return self._pub(tx)  # idempotente
        if tx["status"] != "awaiting_approval":
            raise ValueError(f"La transacción está en {tx['status']}; no se puede aprobar")
        debito = Decimal(tx["_debito"])
        if self.saldo(tx["_moneda_debito"]) < debito:
            tx["status"] = "failed"
            tx["message"] = "Saldo insuficiente al aprobar"
            return self._pub(tx)
        self._saldos[tx["_moneda_debito"]] = self.saldo(tx["_moneda_debito"]) - debito
        if tx.get("_moneda_credito"):
            self._saldos[tx["_moneda_credito"]] = self.saldo(tx["_moneda_credito"]) + Decimal(tx["_credito"])
        tx["status"] = "completed"
        return self._pub(tx)

    def rechazar(self, transaccion_id: str) -> dict:
        tx = self._buscar(transaccion_id)
        if tx["status"] in ("preview", "awaiting_approval"):
            tx["status"] = "rejected"
        return self._pub(tx)

    # ------------------------------------------------------------------ despacho

    def llamar(self, tool: str, args: dict) -> Any:
        self.llamadas.append((tool, dict(args)))
        metodo = getattr(self, "_" + tool, None) if tool.startswith("belo_") else None
        if metodo is None:
            raise ValueError(f"Tool desconocida: {tool}")
        return metodo(**args)

    # ------------------------------------------------------------------ lectura

    def _belo_get_balances(self) -> dict:
        balances = []
        for moneda, monto in self._saldos.items():
            saldo = {
                "currency": moneda,
                "amount": _s(monto),
                "currencyCode": moneda,
                "available": _s(monto),
            }
            boveda = next((v for v in self._bovedas if v["currencyCode"] == moneda), None)
            if boveda:
                saldo["yield"] = {"rate": boveda["annual_rate"]}
            balances.append(saldo)
        return {"balances": balances, "source": FUENTE}

    def _belo_get_deposit_addresses(self, currency: str | None = None) -> dict:
        mons = [currency] if currency else list(self._saldos)
        return {"addresses": [
            {"currency": m, "network": r["network"], "address": f"SIM-{m}-{r['network']}"}
            for m in mons for r in REDES.get(m, [])
        ]}

    def _belo_list_transactions(self, page: int = 1, limit: int = 50, type: str | None = None,
                                currency: str | None = None, **rango: Any) -> dict:
        items = [self._tx[i] for i in reversed(self._orden)]
        if type:
            items = [t for t in items if t["type"] == type]
        if currency:
            items = [t for t in items if t["currency"] == currency]
        if rango.get("from"):
            items = [t for t in items if t["date"] >= rango["from"]]
        if rango.get("to"):
            items = [t for t in items if t["date"] <= rango["to"]]
        ini = (page - 1) * limit
        return {"transactions": [self._pub(t) for t in items[ini:ini + limit]], "page": page}

    def _belo_get_transaction(self, transactionId: str) -> dict:
        return self._pub(self._buscar(transactionId))

    def _belo_get_transfer_networks(self, currency: str) -> dict:
        return {"networks": list(REDES.get(currency, []))}

    def _belo_list_contacts(self, addressType: str | None = None, search: str | None = None) -> dict:
        cs = self._contactos
        if addressType:
            cs = [c for c in cs if c["addressType"] == addressType]
        if search:
            cs = [c for c in cs if search.lower() in c["name"].lower()]
        return {"contacts": list(cs)}

    def _belo_get_contact(self, contactId: str) -> dict:
        for c in self._contactos:
            if c["id"] == contactId:
                return dict(c)
        raise ValueError("Contacto no encontrado")

    def _belo_list_vaults(self, currencyCode: str | None = None) -> dict:
        vs = [v for v in self._bovedas if not currencyCode or v["currencyCode"] == currencyCode]
        return {"yields": vs, "vaults": vs}

    def _belo_get_vault(self, vaultId: str) -> dict:
        for v in self._bovedas:
            if v["id"] == vaultId:
                return dict(v)
        raise ValueError("Bóveda no encontrada")

    def _belo_find_pix_recipient(self, address: str) -> dict:
        nombre = DIRECCIONES_PIX.get(address)
        return {"found": nombre is not None, "address": address, "name": nombre}

    def _belo_get_pix_payout_price(self, brlAmount: str | None = None) -> dict:
        brl = Decimal(brlAmount or "1")
        return {"brlAmount": _s(brl), "currency": "USDT", "rate": _s(BRL_POR_USDT), "fee": _s(COMISION_PIX_BRL / BRL_POR_USDT),
                "price": _s((brl + COMISION_PIX_BRL) / BRL_POR_USDT)}

    # ------------------------------------------------------------------ escritura simulada

    def _belo_preview_swap(self, pairCode: str, quoteAmount: str, quoteCurrency: str, type: str) -> dict:
        partes = pairCode.replace("-", "/").split("/")
        if len(partes) != 2 or quoteCurrency not in partes:
            raise ValueError("pairCode o quoteCurrency inválidos")
        desde = quoteCurrency
        hacia = partes[0] if partes[1] == desde else partes[1]
        tasa = self._tasa(desde, hacia)
        monto = Decimal(quoteAmount)
        recibe = _q(monto * tasa * (1 - COMISION_SWAP))
        self._exigir_saldo(desde, monto)
        tx = self._nueva_tx("swap", desde, monto, f"Swap {desde}→{hacia}", "preview")
        tx.update(_moneda_debito=desde, _debito=str(monto), _moneda_credito=hacia, _credito=str(recibe))
        tx["quote"] = {"from": desde, "to": hacia, "rate": _s(tasa), "spread": _s(COMISION_SWAP),
                       "date": tx["date"], "youReceive": _s(recibe), "side": type.upper()}
        return self._pub(tx)

    def _belo_preview_transfer(self, address: str, addressType: str, quoteAmount: str, currency: str,
                               quoteCurrency: str | None = None) -> dict:
        red = next((r for r in REDES.get(currency, []) if r["network"] == addressType), None)
        fee = Decimal(red["fee"]) if red else _CERO
        monto = Decimal(quoteAmount)
        total = monto + fee
        self._exigir_saldo(currency, total)
        tx = self._nueva_tx("transfer", currency, monto, f"Transferencia a {address}", "preview")
        tx.update(_moneda_debito=currency, _debito=str(total), fee=_s(fee), address=address, network=addressType)
        return self._pub(tx)

    def _belo_preview_pix_payout(self, address: str, amount: str) -> dict:
        if address not in DIRECCIONES_PIX:
            raise ValueError("Destinatario PIX no encontrado")
        brl = Decimal(amount)
        usdt = _q((brl + COMISION_PIX_BRL) / BRL_POR_USDT)
        self._exigir_saldo("USDT", usdt)
        tx = self._nueva_tx("pix_payout", "BRL", brl, f"PIX a {DIRECCIONES_PIX[address]}", "preview")
        tx.update(_moneda_debito="USDT", _debito=str(usdt), address=address, cost={"currency": "USDT", "amount": _s(usdt)})
        return self._pub(tx)

    def _confirmar(self, transactionId: str, tipo: str, waitForApproval: bool = False) -> dict:
        tx = self._buscar(transactionId)
        if tx["type"] != tipo:
            raise ValueError(f"La transacción es {tx['type']}, no {tipo}")
        if tx["status"] == "preview":
            tx["status"] = "awaiting_approval"
        elif tx["status"] not in ("awaiting_approval", "completed"):
            raise ValueError(f"No se puede confirmar una transacción {tx['status']}")
        return self._pub(tx)

    def _belo_confirm_swap(self, transactionId: str, waitForApproval: bool = False) -> dict:
        return self._confirmar(transactionId, "swap", waitForApproval)

    def _belo_confirm_transfer(self, transactionId: str, waitForApproval: bool = False) -> dict:
        return self._confirmar(transactionId, "transfer", waitForApproval)

    def _belo_confirm_pix_payout(self, transactionId: str, waitForApproval: bool = False) -> dict:
        return self._confirmar(transactionId, "pix_payout", waitForApproval)

    def _belo_accept_pix_payout_terms(self, acceptedTerms: bool, requestId: str | None = None,
                                      waitForApproval: bool = False) -> dict:
        """Simulado: en el producto real es un acto legal de la persona y no se automatiza."""
        if acceptedTerms is not True:
            raise ValueError("acceptedTerms debe ser true")
        self.terminos_pix_aceptados = True
        return {"accepted": True, "requestId": requestId, "status": "awaiting_approval"}

    # ------------------------------------------------------------------ internos

    def _tasa(self, desde: str, hacia: str) -> Decimal:
        if (desde, hacia) in TASAS:
            return TASAS[(desde, hacia)]
        if (hacia, desde) in TASAS:
            return Decimal("1") / TASAS[(hacia, desde)]
        raise ValueError(f"Par no soportado: {desde}/{hacia}")

    def _exigir_saldo(self, moneda: str, monto: Decimal) -> None:
        if self.saldo(moneda) < monto:
            raise ValueError(f"Saldo insuficiente de {moneda}")

    def _nueva_tx(self, tipo: str, moneda: str, monto: Decimal, desc: str, estado: str) -> dict:
        self._n += 1
        tid = str(uuid.uuid5(_NS, f"tx-{self._n}"))
        tx = {"id": tid, "type": tipo, "status": estado, "currency": moneda, "amount": _s(monto),
              "date": self._ahora().isoformat().replace("+00:00", "Z"), "description": desc, "source": FUENTE}
        self._tx[tid] = tx
        self._orden.append(tid)
        return tx

    def _buscar(self, tid: str) -> dict:
        if tid not in self._tx:
            raise ValueError("Transacción no encontrada")
        return self._tx[tid]

    @staticmethod
    def _pub(tx: dict) -> dict:
        return {k: v for k, v in tx.items() if not k.startswith("_")}
