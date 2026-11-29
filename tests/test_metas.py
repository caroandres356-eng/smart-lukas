from datetime import date
from decimal import Decimal

import pytest

from almacen.cifrado import generar_llave
from almacen.repositorio import crear_repositorio
from core.modelos import Compromiso, GastoFijo, Meta
from motor.metas import (
    Gasto, ReglaInvalida, cambiar_gastos_fijos, cambiar_regla, evaluar_meta, gastos_por_categoria,
)
from motor.politica import cargar_politica
from motor.saldo_seguro import calcular_saldo_seguro

HOY = date(2026, 6, 10)
TASAS = {"USDC": Decimal("1")}


def saldo(usdc="1000", colchon="200", comp=None):
    return calcular_saldo_seguro({"USDC": Decimal(usdc)}, comp or [], [], HOY,
                                 colchon_usd=Decimal(colchon), tasas_usd=TASAS)


def test_gastos_por_categoria():
    g = [Gasto(categoria="Comida", monto_usd=Decimal("60"), fecha=HOY),
         Gasto(categoria=" comida ", monto_usd=Decimal("40"), fecha=HOY),
         Gasto(categoria="Ocio", monto_usd=Decimal("30"), fecha=HOY)]
    assert gastos_por_categoria(g, meses=2) == {"comida": Decimal("50.00"), "ocio": Decimal("15.00")}


def test_meta_posible_con_saldo_libre():
    r = evaluar_meta(Meta(nombre="Viaje", objetivo=Decimal("500")), saldo(), {}, HOY)
    assert r.posible and r.origen == "saldo_libre"


def test_meta_no_rompe_compromisos():
    comp = [Compromiso(nombre="arriendo", monto=Decimal("700"), activo="USDC", fecha=date(2026, 6, 15))]
    r = evaluar_meta(Meta(nombre="Viaje", objetivo=Decimal("500")), saldo(comp=comp), {}, HOY)
    assert not r.posible and r.libre_usd == Decimal("100.00")


def test_meta_con_recortes():
    m = Meta(nombre="Laptop", objetivo=Decimal("1000"), fecha_limite=date(2026, 9, 10))
    r = evaluar_meta(m, saldo(), {"comida": Decimal("300"), "ocio": Decimal("200")}, HOY)
    # falta 1000, libre 800 -> 200 en 4 meses (92 días) = 50/mes
    assert r.posible and r.origen == "recortes" and r.aporte_mensual_usd == Decimal("50.00")
    assert sum(x.recorte_usd for x in r.recortes) == Decimal("50.00")


def test_meta_imposible():
    m = Meta(nombre="Casa", objetivo=Decimal("50000"), fecha_limite=date(2026, 9, 10))
    r = evaluar_meta(m, saldo(), {"comida": Decimal("300")}, HOY)
    assert not r.posible and "no alcanza" in r.motivo


def test_saldo_indeterminable():
    s = calcular_saldo_seguro({"COLt": Decimal("1")}, [], [], HOY)
    assert not evaluar_meta(Meta(nombre="x", objetivo=Decimal("1")), s, {}, HOY).posible


def test_cambiar_regla_valida_y_versiona():
    p = cargar_politica()
    repo = crear_repositorio("sqlite:///:memory:", llave=generar_llave())
    u = repo.obtener_o_crear_usuario("1")
    nueva, v1 = cambiar_regla(p, "colchon_usd", "350", almacen=repo, usuario_id=u.id)
    _, v2 = cambiar_regla(nueva, "impuestos_pct", 10, almacen=repo, usuario_id=u.id)
    assert nueva.colchon_usd == Decimal("350") and p.colchon_usd == Decimal("200")
    assert (v1, v2) == (1, 2) and len(repo.historial_politicas(u.id)) == 2


def test_cambiar_gastos_fijos_versiona_y_se_puede_recuperar():
    p = cargar_politica()
    gastos_originales = p.gastos_fijos.copy()
    repo = crear_repositorio("sqlite:///:memory:", llave=generar_llave())
    u = repo.obtener_o_crear_usuario("1")
    gasto = GastoFijo(nombre="arriendo", monto_cop=Decimal("1200000"), dia=5)
    nueva, version = cambiar_gastos_fijos(p, [gasto], almacen=repo, usuario_id=u.id)
    assert version == 1 and p.gastos_fijos == gastos_originales
    guardada = repo.politica_vigente(u.id)
    assert guardada[0] == 1
    assert guardada[1]["gastos_fijos"][0]["monto_cop"] == "1200000"
    assert nueva.gastos_fijos == [gasto]


@pytest.mark.parametrize("campo,valor", [("colchon_usd", "-5"), ("impuestos_pct", "150"),
                                         ("colchon_usd", "abc"), ("gastos_fijos", "1"),
                                         ("auto_max_usd_por_operacion", "9999")])
def test_regla_invalida(campo, valor):
    with pytest.raises(ReglaInvalida):
        cambiar_regla(cargar_politica(), campo, valor)
