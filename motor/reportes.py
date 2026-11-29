"""Reportes: Excel (openpyxl) y Word (python-docx) del periodo. Determinista, sin red.

Solo formatea datos ya calculados (ingresos, gastos, comisiones, metas). Montos en `Decimal`;
en Excel se guardan como número con formato de 2 decimales. Lo estimado se etiqueta como tal.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from docx import Document
from openpyxl import Workbook
from openpyxl.styles import Font
from pydantic import BaseModel, Field

from core.modelos import Meta
from motor.redes import ComisionDeMas

CENT = Decimal("0.01")
FORMATO = "#,##0.00"


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def _falta(m: Meta) -> Decimal:
    return max(Decimal("0"), m.objetivo - m.apartado)


class DatosReporte(BaseModel):
    """Insumos del reporte; todo en USD salvo las metas (su propio activo)."""

    periodo: str
    ingresos_por_cliente: dict[str, Decimal] = Field(default_factory=dict)
    gastos_por_categoria: dict[str, Decimal] = Field(default_factory=dict)
    comisiones: list[ComisionDeMas] = Field(default_factory=list)
    metas: list[Meta] = Field(default_factory=list)
    saldo_libre_usd: Decimal | None = None


def totales(d: DatosReporte) -> dict[str, Decimal]:
    ing = sum(d.ingresos_por_cliente.values(), Decimal("0"))
    gas = sum(d.gastos_por_categoria.values(), Decimal("0"))
    return {"ingresos": _q(ing), "gastos": _q(gas), "neto": _q(ing - gas)}


def _orden(m: dict[str, Decimal]) -> list[list]:
    return [[k, v] for k, v in sorted(m.items(), key=lambda kv: -kv[1])]


def _hoja(wb: Workbook, titulo: str, encabezado: list[str], filas: list[list], primera: bool = False):
    ws = wb.active if primera else wb.create_sheet()
    ws.title = titulo
    ws.append(encabezado)
    for c in ws[1]:
        c.font = Font(bold=True)
    for f in filas:
        ws.append(f)
    for fila in ws.iter_rows(min_row=2):
        for c in fila:
            if isinstance(c.value, Decimal):
                c.value = float(_q(c.value))
                c.number_format = FORMATO
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = 24
    return ws


def generar_excel(d: DatosReporte, ruta: str | Path) -> Path:
    """Libro con hojas Resumen, Ingresos por cliente, Gastos, Comisiones y Metas."""
    ruta = Path(ruta)
    t = totales(d)
    wb = Workbook()
    resumen = [["Periodo", d.periodo], ["Ingresos (USD)", t["ingresos"]], ["Gastos (USD)", t["gastos"]],
               ["Neto (USD)", t["neto"]]]
    if d.saldo_libre_usd is not None:
        resumen.append(["Saldo libre observado (USD)", d.saldo_libre_usd])
    _hoja(wb, "Resumen", ["Concepto", "Valor"], resumen, primera=True)
    _hoja(wb, "Ingresos por cliente", ["Cliente", "Monto USD"], _orden(d.ingresos_por_cliente))
    _hoja(wb, "Gastos", ["Categoría", "Monto USD"], _orden(d.gastos_por_categoria))
    _hoja(wb, "Comisiones", ["Activo", "Pagado de más", "Envíos con exceso", "Tipo"],
          [[c.activo, c.total, c.envios_con_exceso, "estimado"] for c in d.comisiones])
    _hoja(wb, "Metas", ["Meta", "Activo", "Objetivo", "Apartado", "Falta", "Fecha límite"],
          [[m.nombre, m.activo, m.objetivo, m.apartado, _falta(m),
            m.fecha_limite.isoformat() if m.fecha_limite else ""] for m in d.metas])
    wb.save(ruta)
    return ruta


def generar_word(d: DatosReporte, ruta: str | Path) -> Path:
    """Resumen narrativo en lenguaje simple."""
    ruta = Path(ruta)
    t = totales(d)
    doc = Document()
    doc.add_heading(f"Tu resumen de {d.periodo}", level=1)
    doc.add_paragraph(f"Entraron {t['ingresos']} USD y salieron {t['gastos']} USD. "
                      f"Te quedó {t['neto']} USD de diferencia.")
    if d.saldo_libre_usd is not None:
        doc.add_paragraph(f"Saldo libre observado en Belo: {_q(d.saldo_libre_usd)} USD.")
    if d.ingresos_por_cliente:
        doc.add_heading("Quién te pagó", level=2)
        for k, v in _orden(d.ingresos_por_cliente):
            doc.add_paragraph(f"{k}: {_q(v)} USD", style="List Bullet")
    if d.gastos_por_categoria:
        doc.add_heading("En qué se fue la plata", level=2)
        for k, v in _orden(d.gastos_por_categoria):
            doc.add_paragraph(f"{k}: {_q(v)} USD", style="List Bullet")
    if d.comisiones:
        doc.add_heading("Comisiones", level=2)
        for c in d.comisiones:
            doc.add_paragraph(f"En {c.activo} pagaste {_q(c.total)} de más (estimado) en "
                              f"{c.envios_con_exceso} envíos.", style="List Bullet")
    if d.metas:
        doc.add_heading("Tus metas", level=2)
        for m in d.metas:
            doc.add_paragraph(f"{m.nombre}: llevas {_q(m.apartado)} de {_q(m.objetivo)} {m.activo}; "
                              f"faltan {_q(_falta(m))}.", style="List Bullet")
    doc.save(ruta)
    return ruta
