from datetime import date, timedelta
from decimal import Decimal

from core.modelos import Compromiso
from motor.avisos import generar_avisos
from motor.cobrador import Conciliacion
from motor.redes import ComisionDeMas
from motor.saldo_seguro import SaldoSeguro

HOY = date(2026, 11, 28)


def conc(i="c1"):
    return Conciliacion(cobro_id=i, cliente="Ana", estado="vencido", esperado=Decimal("100"),
                        recibido=Decimal("0"), pendiente=Decimal("100"), excedente=Decimal("0"),
                        dias_atraso=5)


def saldo(ok=True, libre="500"):
    return SaldoSeguro(determinable=True, horizonte_hasta=HOY + timedelta(days=30),
                       libre_usd=Decimal(libre), cobertura_ok=ok)


def comp():
    return Compromiso(id="k1", nombre="Arriendo", monto=Decimal("300"), activo="USDC",
                      fecha=HOY + timedelta(days=3))


def test_todas_las_reglas_con_fuente():
    extra = ComisionDeMas(total=Decimal("4"), activo="USDC", envios_con_exceso=2)
    av = generar_avisos(HOY, [conc()], [comp()], saldo(ok=False), extra, max_por_semana=10,
                        umbral_quieto_usd=Decimal("200"), rendimiento_boveda_pct=Decimal("4"))
    assert {a.tipo for a in av} == {"cobro_vencido", "compromiso", "dinero_quieto", "comision_de_mas"}
    assert all(a.fuente for a in av)
    assert av[0].tipo == "cobro_vencido"
    assert any("NO lo cubre" in a.texto for a in av)


def test_compromiso_cubierto():
    av = generar_avisos(HOY, compromisos=[comp()], saldo=saldo(ok=True))
    assert "está cubierto" in av[0].texto


def test_no_repite_y_respeta_tope():
    cs = [conc("a"), conc("b"), conc("c")]
    primero = generar_avisos(HOY, cs, max_por_semana=2)
    assert len(primero) == 2
    previos = {a.clave: HOY for a in primero}
    assert generar_avisos(HOY + timedelta(days=1), cs, ya_enviados=previos, max_por_semana=2) == []
    tercero = generar_avisos(HOY + timedelta(days=8), cs, ya_enviados=previos, max_por_semana=2)
    assert [a.clave for a in tercero] == ["cobro_vencido:c"]


def test_sin_datos_no_avisa():
    assert generar_avisos(HOY) == []
    assert generar_avisos(HOY, saldo=saldo(libre="50"), umbral_quieto_usd=Decimal("200")) == []
