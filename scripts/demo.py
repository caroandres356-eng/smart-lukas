"""Demo del caso Laura: datos de ejemplo (todo SIMULADO) y guion que recorre las herramientas del agente.

Sin red ni credenciales: repositorio en memoria, banco falso con activos reales de Belo (USDT/USDC/COLt)
etiquetados `fuente="simulado"`. Uso: `python scripts/demo.py`.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from agente.herramientas import Contexto, Herramientas  # noqa: E402
from almacen.cifrado import generar_llave  # noqa: E402
from almacen.repositorio import crear_repositorio  # noqa: E402
from core.modelos import RedTransferencia, Saldo  # noqa: E402
from motor.verificador import Destinatario  # noqa: E402

HOY = date(2026, 6, 10)  # el día en que a Laura le llega el pago
DIR_PROVEEDOR = "0xDEMO-PROVEEDOR"  # dirección ficticia


class BancoDemo:
    """Banco falso de la demo: saldos de Laura, siempre etiquetados como simulados."""

    def saldos(self):
        return [Saldo(moneda="USDC", monto=Decimal("1200.00"), fuente="simulado"),
                Saldo(moneda="USDT", monto=Decimal("800.00"), fuente="simulado"),
                Saldo(moneda="COLt", monto=Decimal("2000000.00"), fuente="simulado")]

    def movimientos(self):
        return []


CLIENTES = [("Estudio Andes", "1500.00", "2026-06-10", "USDC"),
            ("Agencia Norte", "800.00", "2026-06-25", "USDT"),
            ("Tienda Sol", "400.00", "2026-05-30", "USDC")]  # vencido
COMPROMISOS = [("Arriendo", "700.00", "2026-06-30", "USDC"),
               ("Internet y servicios", "90.00", "2026-06-15", "USDC")]
METAS = [("Fondo de emergencia", "3000.00", "USDC")]


def crear_herramientas() -> tuple[Herramientas, object, int]:
    repo = crear_repositorio("sqlite:///:memory:", llave=generar_llave())
    u = repo.obtener_o_crear_usuario("demo-laura", "Laura (demo)")
    for cliente, monto, fecha, activo in CLIENTES:
        repo.crear_cobro(u.id, cliente, Decimal(monto), activo, date.fromisoformat(fecha))
    for nombre, monto, fecha, activo in COMPROMISOS:
        repo.crear_compromiso(u.id, nombre, Decimal(monto), activo, date.fromisoformat(fecha))
    for nombre, objetivo, activo in METAS:
        repo.crear_meta(u.id, nombre, Decimal(objetivo), activo)
    ctx = Contexto(repo=repo, usuario_id=u.id, banco=BancoDemo(), hoy=lambda: HOY,
                   tasas_usd={"COLt": Decimal("0.00025"), "COP": Decimal("0.00025")},
                   redes=[RedTransferencia(nombre="TRON", activo="USDT", comision=Decimal("1"), fuente="simulado"),
                          RedTransferencia(nombre="POLYGON", activo="USDT", comision=Decimal("0.1"),
                                          fuente="simulado")],
                   conocidos=[Destinatario(nombre="Proveedor", direccion=DIR_PROVEEDOR, red="TRON")])
    return Herramientas(ctx), repo, u.id


GUION: list[tuple[str, str, dict]] = [
    ("¿Cómo voy hoy?", "ver_panorama", {}),
    ("¿Cuánto puedo gastar sin riesgo?", "ver_saldo_seguro", {}),
    ("¿Quién me debe?", "ver_cobros", {}),
    ("¿Y si el cobro se atrasa 15 días?", "simular_escenario", {"atraso_cobro_dias": 15}),
    ("¿Qué red es más barata para USDT?", "comparar_redes", {"activo": "USDT"}),
    ("Paga 100 USDT al proveedor", "preparar_pago",
     {"destinatario": "Proveedor", "direccion": DIR_PROVEEDOR, "red": "TRON", "monto": "100", "activo": "USDT"}),
    ("Paga a una dirección nueva (debe frenarse)", "preparar_pago",
     {"destinatario": "Proveedor", "direccion": "0xOTRA", "red": "TRON", "monto": "100", "activo": "USDT"}),
    ("¿Qué quedó registrado?", "ver_bitacora", {"limite": 5}),
]


def correr(imprimir=print) -> list[tuple[str, str, dict]]:
    """Recorre el guion y devuelve (pregunta, herramienta, resultado)."""
    h, _, _ = crear_herramientas()
    imprimir("DEMO Smart Lukas · caso Laura · datos SIMULADOS (nada se mueve en Belo)")
    salida = []
    for pregunta, herramienta, args in GUION:
        res = h.ejecutar(herramienta, args)
        salida.append((pregunta, herramienta, res))
        imprimir(f"\n> {pregunta}  [{herramienta}]")
        imprimir(json.dumps(res, ensure_ascii=False, default=str)[:400])
    return salida


if __name__ == "__main__":
    correr()
