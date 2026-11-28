"""Tests del Belo simulado y su uso a través de `BeloMcpBanco` (sin red)."""

from decimal import Decimal

import pytest

from banco.belo_mcp import BeloMcpBanco
from banco.belo_simulado import BeloSimulado


@pytest.fixture
def sim():
    return BeloSimulado()


@pytest.fixture
def banco(sim):
    return BeloMcpBanco(cliente=sim, escritura=True)


def test_lecturas_via_adaptador(banco, sim):
    saldos = {s.moneda: s.monto for s in banco.saldos()}
    assert saldos["USDC"] == Decimal("1000") and saldos["COLt"] == Decimal("2000000")
    assert banco.rendimiento("USDC").tasa_anual == Decimal("0.045")
    assert len(banco.contactos()["contacts"]) == 3
    assert banco.contactos(tipo="PIX")["contacts"][0]["address"] == "lukas@pix.test"
    cid = banco.contactos(buscar="cliente")["contacts"][0]["id"]
    assert banco.contacto(cid)["name"] == "Cliente Demo"
    assert banco.boveda("1")["currencyCode"] == "USDC"
    assert banco.direcciones_deposito("USDC")["addresses"]


def test_redes_con_comisiones_distintas(banco):
    fees = {r["network"]: Decimal(r["fee"]) for r in banco.redes_transferencia("USDC")["networks"]}
    assert len(set(fees.values())) == len(fees) and fees["POLYGON"] < fees["ETHEREUM"]


def test_pix_destinatario_y_precio(banco):
    assert banco.buscar_destinatario_pix("lukas@pix.test")["found"] is True
    assert banco.buscar_destinatario_pix("nadie")["found"] is False
    assert Decimal(banco.precio_pix("55")["price"]) == Decimal("10.27272727")


def test_deposito_entrante_aparece_en_movimientos(banco, sim):
    sim.simular_deposito("USDC", "250", "Pago cliente X")
    movs = banco.movimientos(type="deposit")
    assert len(movs) == 1 and movs[0].monto == Decimal("250")
    assert sim.saldo("USDC") == Decimal("1250")


def test_swap_flujo_completo_y_idempotencia(banco, sim):
    pv = banco.preview_swap("USDC/COLt", "100", "USDC", "sell")
    assert pv["status"] == "preview" and sim.saldo("USDC") == Decimal("1000")
    c1 = banco.confirmar("swap", pv["id"])
    c2 = banco.confirmar("swap", pv["id"])
    assert c1["status"] == c2["status"] == "awaiting_approval"
    assert sim.saldo("USDC") == Decimal("1000")  # nada se mueve sin aprobación
    sim.aprobar(pv["id"])
    sim.aprobar(pv["id"])  # idempotente
    assert sim.saldo("USDC") == Decimal("900")
    assert sim.saldo("COLt") == Decimal("2000000") + Decimal("399200")
    assert banco.transaccion(pv["id"])["status"] == "completed"
    assert banco.confirmar("swap", pv["id"])["status"] == "completed"  # no retrocede


def test_transfer_cobra_comision_de_red(banco, sim):
    pv = banco.preview_transfer("0xSIMULADA", "POLYGON", "10", "USDC")
    banco.confirmar("transfer", pv["id"])
    sim.aprobar(pv["id"])
    assert sim.saldo("USDC") == Decimal("1000") - Decimal("10.10")


def test_pix_flujo(banco, sim):
    pv = banco.preview_pix("lukas@pix.test", "55")
    banco.confirmar("pix", pv["id"])
    sim.aprobar(pv["id"])
    assert sim.saldo("USDT") == Decimal("500") - Decimal("10.27272727")


def test_errores(banco, sim):
    with pytest.raises(ValueError):
        banco.preview_swap("USDC/COLt", "99999", "USDC", "SELL")
    with pytest.raises(ValueError):
        banco.preview_pix("desconocido", "10")
    pv = banco.preview_swap("USDC/COLt", "1", "USDC", "SELL")
    with pytest.raises(ValueError):
        sim.llamar("belo_confirm_transfer", {"transactionId": pv["id"]})
    with pytest.raises(ValueError):
        sim.aprobar(pv["id"])  # sin confirmar no se aprueba
    with pytest.raises(ValueError):
        sim.llamar("belo_otra", {})


def test_rechazo_no_mueve_saldo(banco, sim):
    pv = banco.preview_swap("USDC/COLt", "100", "USDC", "SELL")
    banco.confirmar("swap", pv["id"])
    assert sim.rechazar(pv["id"])["status"] == "rejected"
    assert sim.saldo("USDC") == Decimal("1000")


def test_escritura_apagada_sigue_protegida(sim):
    from banco.belo_mcp import EscrituraDeshabilitada

    with pytest.raises(EscrituraDeshabilitada):
        BeloMcpBanco(cliente=sim, escritura=False).preview_pix("lukas@pix.test", "10")


def test_dieciocho_tools(sim):
    import json
    from pathlib import Path

    nombres = [s["name"] for s in json.loads(Path("docs/belo/belo-mcp-input-schemas.json").read_text("utf-8"))["schemas"]]
    assert len(nombres) == 18 and all(hasattr(sim, "_" + n) for n in nombres)
