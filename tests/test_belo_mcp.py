"""Tests de `BeloMcpBanco` con respuestas sintéticas (sin red) y nombres `belo_*` reales."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from banco.belo_mcp import (
    TOOLS_ESCRITURA,
    TOOLS_LECTURA,
    TOOLS_POR_DEFECTO,
    BeloMcpBanco,
    EscrituraDeshabilitada,
)

SCHEMAS = json.loads(Path("docs/belo/belo-mcp-input-schemas.json").read_text(encoding="utf-8"))["schemas"]
PROPS = dict((t["name"], set(t["inputSchema"].get("properties", {}))) for t in SCHEMAS)


class Grabador:
    """Caller falso: registra llamadas y devuelve respuestas por tool."""

    def __init__(self, respuestas=None):
        self.llamadas = []
        self.respuestas = respuestas or {}

    def __call__(self, nombre, args):
        self.llamadas.append((nombre, args))
        r = self.respuestas.get(nombre, {})
        if isinstance(r, Exception):
            raise r
        return r


def _banco(respuestas=None, **kw):
    g = Grabador(respuestas)
    return BeloMcpBanco(caller=g, **kw), g


def test_nombres_existen_en_schemas_y_clasificados():
    assert set(TOOLS_POR_DEFECTO.values()) <= set(PROPS)
    assert len(TOOLS_LECTURA) == 11
    assert TOOLS_LECTURA.isdisjoint(TOOLS_ESCRITURA)
    assert "belo_accept_pix_payout_terms" not in TOOLS_LECTURA | TOOLS_ESCRITURA


def test_saldos_decimal_y_fuente():
    b, g = _banco({"belo_get_balances": {"balances": [{"currency": "USDT", "amount": "10.50"}]}})
    s = b.saldos()
    assert s[0].monto == Decimal("10.50") and s[0].moneda == "USDT" and s[0].fuente == "belo"
    assert g.llamadas == [("belo_get_balances", {})]


def test_saldos_formato_observado_de_belo():
    b, _ = _banco({
        "belo_get_balances": {
            "data": [
                {"currencyCode": "USDC", "available": "12.34", "earned": {"total": "0.12"},
                 "yield": {"rate": "0.05"}},
                {"currencyCode": "COLt", "available": "0"},
            ]
        }
    })
    assert [(s.moneda, s.monto, s.fuente) for s in b.saldos()] == [
        ("USDC", Decimal("12.34"), "belo"),
        ("COLt", Decimal("0"), "belo"),
    ]


def test_movimientos_y_rendimiento():
    b, g = _banco(
        {
            "belo_list_transactions": {"transactions": []},
            "belo_get_balances": {
                "data": [{"currencyCode": "USDT", "available": "10", "yield": {"rate": "0.05"}}]
            },
        }
    )
    assert b.movimientos(limit=5) == []
    assert g.llamadas[0] == ("belo_list_transactions", {"limit": 5})
    assert b.rendimiento("USDT").tasa_anual == Decimal("0.05")
    assert g.llamadas[1] == ("belo_get_balances", {})


def test_movimientos_formato_paginado_y_rendimiento_observado():
    b, g = _banco({
        "belo_list_transactions": {
            "data": [],
            "pagination": {"total": 0, "limit": 20, "currentPage": 1, "nextPage": None, "prevPage": None},
        },
        "belo_get_balances": {
            "data": [{"currencyCode": "USDC", "available": "10", "yield": {"rate": "0.05"}}]
        },
    })
    assert b.movimientos() == []
    assert b.rendimiento("USDC").tasa_anual == Decimal("0.05")
    assert g.llamadas == [
        ("belo_list_transactions", {}),
        ("belo_get_balances", {}),
    ]


def test_rendimiento_porcentaje_textual_se_convierte_a_fraccion():
    b, _ = _banco({
        "belo_get_balances": {
            "data": [{"currencyCode": "USDC", "available": "10", "yield": {"rate": "35.00%"}}]
        }
    })
    assert b.rendimiento("USDC").tasa_anual == Decimal("0.35")


def test_respuesta_sin_coleccion_de_saldos_no_se_interpreta_como_cero():
    b, _ = _banco({"belo_get_balances": {"unexpected": []}})
    from banco.belo_mcp import ErrorConsultaBelo

    with pytest.raises(ErrorConsultaBelo, match="no se asumió saldo cero"):
        b.saldos()


def test_lecturas_usan_argumentos_exactos():
    b, g = _banco()
    b.transaccion("t1")
    b.direcciones_deposito("USDT")
    b.redes_transferencia("USDT")
    b.contactos(tipo="crypto", buscar="ana")
    b.contacto("c1")
    b.bovedas()
    b.boveda("v1")
    b.buscar_destinatario_pix("a@b.com")
    b.precio_pix(Decimal("100.5"))
    assert len(g.llamadas) == 9
    for nombre, args in g.llamadas:
        assert nombre in TOOLS_LECTURA
        assert set(args) <= PROPS[nombre]
    assert g.llamadas[-1][1] == {"brlAmount": "100.5"}


def test_escritura_apagada_por_defecto(monkeypatch):
    monkeypatch.delenv("BELO_ESCRITURA_HABILITADA", raising=False)
    b, g = _banco()
    with pytest.raises(EscrituraDeshabilitada):
        b.preview_swap("USDC-COLt", "10", "USDC", "sell")
    with pytest.raises(EscrituraDeshabilitada):
        b.confirmar("swap", "t1")
    with pytest.raises(EscrituraDeshabilitada):
        b.cotizacion("USDC", "COLt")
    assert g.llamadas == []


def test_bandera_por_entorno(monkeypatch):
    monkeypatch.setenv("BELO_ESCRITURA_HABILITADA", "true")
    assert BeloMcpBanco(caller=Grabador()).escritura_habilitada is True


def test_escritura_habilitada_args_exactos():
    b, g = _banco(escritura=True)
    b.preview_swap("USDC-COLt", Decimal("10"), "USDC", "sell")
    b.preview_transfer("0xabc", "crypto", "5", "USDT")
    b.preview_pix("a@b.com", "20")
    b.confirmar("swap", "t1")
    b.confirmar("transfer", "t2", esperar_aprobacion=True)
    b.confirmar("pix", "t3")
    assert [n for n, _ in g.llamadas] == [
        "belo_preview_swap", "belo_preview_transfer", "belo_preview_pix_payout",
        "belo_confirm_swap", "belo_confirm_transfer", "belo_confirm_pix_payout",
    ]
    for nombre, args in g.llamadas:
        assert set(args) <= PROPS[nombre]
    assert g.llamadas[4][1] == {"transactionId": "t2", "waitForApproval": True}
    with pytest.raises(ValueError):
        b.confirmar("otro", "x")


def test_timeout_en_confirmacion_consulta_estado():
    b, g = _banco(
        {"belo_confirm_swap": TimeoutError("lento"), "belo_get_transaction": {"status": "awaiting_approval"}},
        escritura=True,
    )
    r = b.confirmar("swap", "t1")
    assert r == {"status": "awaiting_approval"}
    assert [n for n, _ in g.llamadas] == ["belo_confirm_swap", "belo_get_transaction"]


def test_tool_no_permitida():
    b, _ = _banco(escritura=True)
    with pytest.raises(ValueError):
        b._llamar_tool("belo_accept_pix_payout_terms", {"acceptedTerms": True})


def test_usa_cliente_inyectado():
    class Fake:
        def llamar_tool_sync(self, nombre, args):
            return {"balances": []}

    assert BeloMcpBanco(cliente=Fake()).saldos() == []
