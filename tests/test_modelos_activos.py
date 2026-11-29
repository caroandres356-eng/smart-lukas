"""Tests de los modelos del copiloto (tarea 0.3)."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError

from core.modelos import (
    CobroEsperado, Compromiso, ContactoBelo, CotizacionBelo, EstadoTransaccion,
    Meta, RedTransferencia, Saldo,
)


def test_activos_validos_y_moneda_vieja_intacta():
    c = CobroEsperado(cliente="A", monto=Decimal("10"), activo="COLt",
                      fecha_esperada=date(2026, 12, 1))
    assert c.activo == "COLt"
    assert Saldo(moneda="COP", monto=Decimal("1"), fuente="simulado").moneda == "COP"


@pytest.mark.parametrize("malo", ["", "US DC", "1USD", "USD$"])
def test_activo_invalido(malo):
    with pytest.raises(ValidationError):
        Meta(nombre="x", objetivo=Decimal("5"), activo=malo)


def test_cobro_es_estimado_por_defecto_y_monto_positivo():
    c = CobroEsperado(cliente="A", monto=Decimal("5"), fecha_esperada=date(2026, 12, 1))
    assert c.origen == "estimado" and c.estado == "esperado"
    with pytest.raises(ValidationError):
        CobroEsperado(cliente="A", monto=Decimal("0"), fecha_esperada=date(2026, 12, 1))


def test_compromiso_meta_contacto_red():
    assert Compromiso(nombre="Arriendo", monto=Decimal("1000000"),
                      fecha=date(2026, 12, 5)).activo == "COLt"
    assert Meta(nombre="Viaje", objetivo=Decimal("100")).apartado == Decimal("0")
    assert ContactoBelo(id="c1", nombre="Ana").verificado is False
    assert RedTransferencia(nombre="Tron", activo="USDT").comision == Decimal("0")


def test_cotizacion_vence():
    ahora = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)
    q = CotizacionBelo(id="q1", activo_origen="USDC", activo_destino="COLt",
                       monto_origen=Decimal("10"), monto_destino=Decimal("40000"),
                       vence_en=datetime(2026, 11, 28, 12, 1))
    assert not q.vencida(ahora)
    assert q.vencida(ahora + timedelta(minutes=2))


def test_estado_transaccion():
    assert EstadoTransaccion(id="t1", estado="pendiente").fuente == "belo"
    with pytest.raises(ValidationError):
        EstadoTransaccion(id="t1", estado="raro")
