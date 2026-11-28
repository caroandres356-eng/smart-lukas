from datetime import date
from decimal import Decimal

from motor.cobrador import Deposito, conciliar, redactar_recordatorio, registrar_cobro

HOY = date(2026, 6, 10)


def dep(i, cli, monto, f=date(2026, 6, 5), activo="USDC"):
    return Deposito(id=i, cliente=cli, monto=Decimal(monto), activo=activo, fecha=f)


def test_registrar_es_estimado():
    c = registrar_cobro(" Acme ", "100", date(2026, 6, 15))
    assert c.origen == "estimado" and c.cliente == "Acme" and c.monto == Decimal("100")


def test_total():
    c = registrar_cobro("Acme", "100", date(2026, 6, 15))
    r = conciliar([c], [dep("d1", "acme", "100")], HOY)[0]
    assert r.estado == "total" and r.pendiente == 0 and r.origen == "observado"
    assert redactar_recordatorio(r) is None


def test_parcial_a_tiempo_y_vencido():
    c = registrar_cobro("Acme", "100", date(2026, 6, 15))
    r = conciliar([c], [dep("d1", "Acme", "40")], HOY)[0]
    assert r.estado == "parcial" and r.pendiente == Decimal("60.00")
    assert "60" in redactar_recordatorio(r)
    c2 = registrar_cobro("Acme", "100", date(2026, 6, 5))
    r2 = conciliar([c2], [dep("d1", "Acme", "40")], HOY)[0]
    assert r2.estado == "vencido" and r2.dias_atraso == 5
    assert "venció hace 5" in redactar_recordatorio(r2)


def test_excedente():
    c = registrar_cobro("Acme", "100", date(2026, 6, 15))
    r = conciliar([c], [dep("d1", "Acme", "130")], HOY)[0]
    assert r.estado == "excedente" and r.excedente == Decimal("30.00")


def test_pendiente_y_vencido_sin_pago():
    a = registrar_cobro("A", "10", date(2026, 6, 20))
    b = registrar_cobro("B", "10", date(2026, 6, 1))
    ra, rb = conciliar([a, b], [], HOY)
    assert ra.estado == "pendiente" and rb.estado == "vencido" and rb.origen == "estimado"


def test_deposito_no_se_usa_dos_veces_ni_activo_distinto():
    c1 = registrar_cobro("Acme", "50", date(2026, 6, 1))
    c2 = registrar_cobro("Acme", "50", date(2026, 6, 8))
    r = conciliar([c1, c2], [dep("d1", "Acme", "50"), dep("x", "Acme", "50", activo="USDT")], HOY)
    assert [x.estado for x in r] == ["total", "vencido"]
    assert r[0].depositos == ["d1"]
