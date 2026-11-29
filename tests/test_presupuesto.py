"""Presupuesto mensual en USD: motor, herramienta, aviso sin repetir y advertencia en preparar_pago."""
from datetime import date
from decimal import Decimal

import pytest

import canales.enviador as env
from core.modelos import Movimiento
from motor import metas as motor_metas
from motor.metas import Gasto
from motor.politica import cargar_politica
from motor.presupuesto import estado_presupuesto, excede, umbral_alcanzado
from servidor.tareas import enviar_avisos
from tests.test_herramientas import HOY, crear


def g(m, f=HOY):
    return Gasto(categoria="x", monto_usd=Decimal(m), fecha=f)


def test_estado_y_umbrales():
    gs = [g("50"), g("30"), g("999", date(2026, 5, 1))]
    e = estado_presupuesto(Decimal("100"), gs, HOY)
    assert (e.gastado_usd, e.restante_usd, e.porcentaje) == (Decimal("80.00"), Decimal("20.00"), Decimal("80.0"))
    assert umbral_alcanzado(e) == 80
    assert umbral_alcanzado(estado_presupuesto(Decimal("100"), [g("120")], HOY)) == 100
    assert umbral_alcanzado(estado_presupuesto(Decimal("100"), [g("10")], HOY)) is None
    assert not estado_presupuesto(None, gs, HOY).definido
    assert not estado_presupuesto(Decimal("0"), gs, HOY).definido
    assert excede(e, Decimal("21")) and not excede(e, Decimal("20"))


def test_campo_editable_y_validado():
    nueva, _ = motor_metas.cambiar_regla(cargar_politica(), "presupuesto_mensual_usd", "500")
    assert nueva.presupuesto_mensual_usd == Decimal("500")
    with pytest.raises(motor_metas.ReglaInvalida):
        motor_metas.cambiar_regla(cargar_politica(), "presupuesto_mensual_usd", "-1")


def _con_gastos(h, monto):
    saldos = h.ctx.banco.saldos()

    class B:
        def saldos(self):
            return saldos

        def movimientos(self):
            return [Movimiento(id="m1", tipo="pago", monto=Decimal(monto), moneda="USDC", fecha=HOY,
                               descripcion="Hosting")]
    h.ctx.banco = B()


def _fijar(repo, u, valor):
    pol, _ = motor_metas.cambiar_regla(cargar_politica(), "presupuesto_mensual_usd", valor)
    repo.guardar_politica(u.id, pol.model_dump(mode="json"))


def test_ver_presupuesto_y_advertencia_en_pago(tmp_path):
    h, repo, u = crear(tmp_path)
    assert h.ejecutar("ver_presupuesto", {})["presupuesto"]["definido"] is False
    _fijar(repo, u, "100")
    _con_gastos(h, "90")
    r = h.ejecutar("ver_presupuesto", {})
    assert r["ok"] and r["presupuesto"]["gastado_usd"] == "90.00"
    p = h.ejecutar("preparar_pago", {"destinatario": "Ana", "direccion": "0xA", "red": "TRON", "monto": "20"})
    assert "presupuesto" in p["aviso_presupuesto"]
    p2 = h.ejecutar("preparar_pago", {"destinatario": "Ana", "direccion": "0xA", "red": "TRON", "monto": "5"})
    assert "aviso_presupuesto" not in p2


def test_avisos_al_80_y_100_sin_repetir(tmp_path, monkeypatch):
    h, repo, u = crear(tmp_path)
    _fijar(repo, u, "100")
    _con_gastos(h, "85")
    enviados = []
    monkeypatch.setattr(env, "es_chat_telegram", lambda c: True)
    envio = lambda c, t: enviados.append(t)  # noqa: E731
    assert enviar_avisos(repo, lambda uid: h, envio) == 1
    assert enviar_avisos(repo, lambda uid: h, envio) == 0
    _con_gastos(h, "105")
    assert enviar_avisos(repo, lambda uid: h, envio) == 1
    assert enviar_avisos(repo, lambda uid: h, envio) == 0
    assert "85.0 %" in enviados[0] and "Superaste" in enviados[1]
