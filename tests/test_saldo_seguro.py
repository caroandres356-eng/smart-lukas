from datetime import date
from decimal import Decimal as D

from core.modelos import CobroEsperado, Compromiso, GastoFijo
from motor.saldo_seguro import calcular_saldo_seguro

HOY = date(2026, 11, 1)


def _comp(monto, dia, activo="USDC"):
    return Compromiso(nombre="x", monto=D(monto), activo=activo, fecha=date(2026, 11, dia))


def _cobro(monto, dia):
    return CobroEsperado(cliente="c", monto=D(monto), fecha_esperada=date(2026, 11, dia))


def test_libre_basico_y_cobros_no_cuentan():
    r = calcular_saldo_seguro({"USDC": D("1000")}, [_comp("300", 10)], [_cobro("500", 5)], HOY,
                              colchon_usd=D("200"), impuestos_pct=D("10"))
    assert r.determinable and r.libre_usd == D("500.00")
    assert r.cobros_estimados_usd == D("450.00") and r.impuestos_reservados_usd == D("50.00")
    assert r.libre_si_cobran_usd == D("950.00") and r.cobertura_ok


def test_descubierto_por_fecha():
    r = calcular_saldo_seguro({"USDC": D("500")}, [_comp("400", 3), _comp("300", 8)], [], HOY, colchon_usd=D("100"))
    assert not r.cobertura_ok and r.primer_descubierto == date(2026, 11, 8)
    assert r.libre_usd == D("-300.00")


def test_atraso_saca_cobro_del_horizonte():
    r = calcular_saldo_seguro({"USDC": D("100")}, [], [_cobro("500", 28)], HOY, horizonte_dias=30, atraso_cobro_dias=5)
    assert r.cobros_estimados_usd == D("0.00")


def test_sin_tasa_no_se_puede_determinar():
    r = calcular_saldo_seguro({"COLt": D("1000000")}, [], [], HOY)
    assert not r.determinable and r.faltantes == ["COLt"]


def test_variacion_cambio_afecta_colt():
    base = calcular_saldo_seguro({"COLt": D("4000000")}, [], [], HOY, tasas_usd={"COLt": D("0.00025")})
    baja = calcular_saldo_seguro({"COLt": D("4000000")}, [], [], HOY, tasas_usd={"COLt": D("0.00025")},
                                 variacion_cambio_pct=D("-10"))
    assert base.libre_usd == D("1000.00") and baja.libre_usd == D("900.00")


def test_fuera_de_horizonte_se_ignora():
    r = calcular_saldo_seguro({"USDT": D("100")}, [_comp("90", 30)], [], HOY, horizonte_dias=10)
    assert r.comprometido_usd == D("0.00")


def test_gastos_fijos_se_reservan_en_sus_fechas():
    gastos = [
        GastoFijo(nombre="arriendo", monto_cop=D("1800000"), dia=5),
        GastoFijo(nombre="internet", monto_cop=D("120000"), dia=10),
    ]
    r = calcular_saldo_seguro(
        {"USDC": D("1000")}, [], [], HOY, colchon_usd=D("200"),
        tasas_usd={"COP": D("0.00025")}, gastos_fijos=gastos,
    )
    assert r.determinable
    assert r.comprometido_usd == D("480.00")
    assert r.libre_usd == D("320.00")
    assert [p.fecha for p in r.linea] == [date(2026, 11, 5), date(2026, 11, 10)]


def test_gastos_fijos_sin_tasa_cop_dejan_saldo_indeterminable():
    r = calcular_saldo_seguro(
        {"USDC": D("1000")}, [], [], HOY,
        gastos_fijos=[GastoFijo(nombre="arriendo", monto_cop=D("1800000"), dia=5)],
    )
    assert not r.determinable and r.faltantes == ["COP"]


def test_gastos_fijos_se_repite_cada_mes_en_el_horizonte():
    r = calcular_saldo_seguro(
        {"USDC": D("1000")}, [], [], HOY, horizonte_dias=40, tasas_usd={"COP": D("0.00025")},
        gastos_fijos=[GastoFijo(nombre="arriendo", monto_cop=D("1800000"), dia=5)],
    )
    assert r.comprometido_usd == D("900.00")
