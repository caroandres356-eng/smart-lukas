from datetime import date
from decimal import Decimal

from docx import Document
from openpyxl import load_workbook

from core.modelos import Meta
from motor.redes import ComisionDeMas
from motor.reportes import DatosReporte, generar_excel, generar_word, totales


def _datos():
    return DatosReporte(
        periodo="noviembre 2026",
        ingresos_por_cliente={"Acme": Decimal("1500.50"), "Beta": Decimal("300")},
        gastos_por_categoria={"Software": Decimal("120.25"), "Comida": Decimal("400")},
        comisiones=[ComisionDeMas(total=Decimal("3.40"), activo="USDC", envios_con_exceso=2)],
        metas=[Meta(nombre="Laptop", objetivo=Decimal("1000"), apartado=Decimal("250"),
                    fecha_limite=date(2027, 3, 1))],
        saldo_libre_usd=Decimal("900"),
    )


def test_totales():
    assert totales(_datos()) == {"ingresos": Decimal("1800.50"), "gastos": Decimal("520.25"),
                                 "neto": Decimal("1280.25")}


def test_excel(tmp_path):
    p = generar_excel(_datos(), tmp_path / "r.xlsx")
    wb = load_workbook(p)
    assert wb.sheetnames == ["Resumen", "Ingresos por cliente", "Gastos", "Comisiones", "Metas"]
    assert wb["Resumen"]["B5"].value == 1280.25
    assert wb["Ingresos por cliente"]["A2"].value == "Acme"
    assert wb["Gastos"]["A2"].value == "Comida"
    assert wb["Comisiones"]["B2"].value == 3.4
    assert wb["Metas"]["E2"].value == 750.0


def test_word(tmp_path):
    p = generar_word(_datos(), tmp_path / "r.docx")
    texto = "\n".join(x.text for x in Document(p).paragraphs)
    assert "noviembre 2026" in texto
    assert "1800.50 USD" in texto and "1280.25" in texto
    assert "Acme: 1500.50 USD" in texto
    assert "faltan 750.00" in texto
    assert "estimado" in texto


def test_vacio(tmp_path):
    d = DatosReporte(periodo="x")
    assert generar_excel(d, tmp_path / "a.xlsx").exists()
    assert generar_word(d, tmp_path / "a.docx").exists()
