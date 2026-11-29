"""Tests de agente/herramientas.py (sin red: banco y almacén falsos/en memoria)."""
from datetime import date
from decimal import Decimal
from pathlib import Path

from agente.herramientas import Contexto, DEFINICIONES, Herramientas
from almacen.cifrado import generar_llave
from almacen.repositorio import crear_repositorio
from core.modelos import RedTransferencia, Saldo
from motor.cobrador import Deposito
from motor.verificador import Destinatario

HOY = date(2026, 6, 10)


class BancoFalso:
    def __init__(self, usdc="1000"):
        self.usdc = usdc

    def saldos(self):
        return [Saldo(moneda="USDC", monto=Decimal(self.usdc), fuente="simulado")]

    def movimientos(self):
        return []


def crear(tmp_path, usdc="1000", depositos=None):
    repo = crear_repositorio("sqlite:///:memory:", llave=generar_llave())
    u = repo.obtener_o_crear_usuario("1")
    ctx = Contexto(
        repo=repo, usuario_id=u.id, banco=BancoFalso(usdc), hoy=lambda: HOY,
        redes=[RedTransferencia(nombre="TRON", activo="USDT", comision=Decimal("1")),
               RedTransferencia(nombre="ETH", activo="USDT", comision=Decimal("5"))],
        conocidos=[Destinatario(nombre="Ana", direccion="0xA", red="TRON")],
        tasas_usd={"COP": Decimal("0.00025")},
        dir_reportes=tmp_path, depositos=(lambda: depositos or []))
    return Herramientas(ctx), repo, u


def test_cada_herramienta_tiene_schema():
    h = Herramientas(Contexto(repo=None, usuario_id=1, banco=None))
    nombres = {d["name"] for d in h.definiciones()}
    assert len(nombres) == 20 and nombres == set(DEFINICIONES)
    assert not any(n.startswith("belo_") for n in nombres)


def test_reportes_por_defecto_se_guardan_fuera_del_repo(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SMART_LUKAS_REPORTES_DIR", raising=False)
    h = Contexto(repo=None, usuario_id=1, banco=None)
    assert h.dir_reportes == Path.home() / ".local" / "share" / "smart-lukas" / "reportes"
    monkeypatch.setenv("SMART_LUKAS_REPORTES_DIR", str(tmp_path / "privado"))
    assert Contexto(repo=None, usuario_id=1, banco=None).dir_reportes == tmp_path / "privado"


def test_lecturas_y_bitacora(tmp_path):
    h, repo, u = crear(tmp_path)
    for n in ("ver_panorama", "ver_saldo_seguro", "ver_cobros", "ver_gastos", "ver_metas",
              "ver_reglas", "simular_escenario"):
        assert h.ejecutar(n)["ok"], n
    r = h.ejecutar("ver_saldo_seguro")
    assert Decimal(r["saldo_seguro"]["libre_usd"]) == 290
    assert h.ejecutar("ver_bitacora", {"limite": 3})["ok"]
    assert len(repo.listar_bitacora(u.id)) >= 8


def test_cobro_compromiso_meta_y_recordatorio(tmp_path):
    h, repo, u = crear(tmp_path)
    assert h.ejecutar("registrar_cobro", {"cliente": "Acme", "monto": "200", "fecha_esperada": "2026-06-01"})["ok"]
    assert h.ejecutar("registrar_compromiso", {"nombre": "Arriendo", "monto": "300", "fecha": "2026-06-20"})["ok"]
    assert h.ejecutar("crear_meta", {"nombre": "Viaje", "objetivo": "100"})["ok"]
    r = h.ejecutar("redactar_recordatorio", {"cliente": "acme"})
    assert r["ok"] and "Acme" in r["texto"]
    assert not h.ejecutar("redactar_recordatorio", {"cliente": "Nadie"})["ok"]
    m = h.ejecutar("ver_metas")
    assert m["metas"][0]["evaluacion"]["posible"] is False
    # el cobro esperado no suma al libre observado
    assert Decimal(h.ejecutar("ver_saldo_seguro")["saldo_seguro"]["libre_usd"]) == Decimal("-10")


def test_entradas_invalidas(tmp_path):
    h, _, _ = crear(tmp_path)
    assert not h.ejecutar("registrar_cobro", {"cliente": "A", "monto": "-1", "fecha_esperada": "2026-06-01"})["ok"]
    assert not h.ejecutar("registrar_cobro", {"cliente": "A", "monto": "5", "fecha_esperada": "ayer"})["ok"]
    assert not h.ejecutar("ver_reglas", {"extra": 1})["ok"]
    assert not h.ejecutar("belo_confirm_swap", {})["ok"]
    assert not h.ejecutar("preparar_pago", {"destinatario": "Ana"})["ok"]


def test_cambiar_regla_valida_y_versiona(tmp_path):
    h, repo, u = crear(tmp_path)
    r = h.ejecutar("cambiar_regla", {"campo": "colchon_usd", "valor": "350"})
    assert r["ok"] and r["estado"] == "pendiente_confirmacion"
    assert Decimal(h.ejecutar("ver_reglas")["reglas"]["colchon_usd"]) != 350  # la IA no aplica nada
    assert not h.ejecutar("cambiar_regla", {"campo": "colchon_usd", "valor": "-5"})["ok"]
    assert not h.ejecutar("cambiar_regla", {"campo": "gastos_fijos", "valor": "1"})["ok"]


def test_comparar_redes_y_reportes(tmp_path):
    h, _, _ = crear(tmp_path, depositos=[Deposito(id="d1", cliente="Acme", monto=Decimal("50"), fecha=HOY)])
    assert h.ejecutar("comparar_redes", {"activo": "USDT"})["eleccion"]["red"]["nombre"] == "TRON"
    for f, ext in (("excel", ".xlsx"), ("word", ".docx")):
        r = h.ejecutar("generar_reporte", {"formato": f, "periodo": "2026-06"})
        assert r["ok"] and r["ruta"].endswith(ext)
    assert not h.ejecutar("generar_reporte", {"formato": "pdf"})["ok"]


def test_preparar_pago_respeta_colchon_y_verificador(tmp_path):
    h, repo, u = crear(tmp_path)
    ok = h.ejecutar("preparar_pago", {"destinatario": "Ana", "direccion": "0xA", "monto": "100"})
    assert ok["ok"] and ok["estado"] == "requiere_aprobacion" and ok["ejecutada"] is False
    caro = h.ejecutar("preparar_pago", {"destinatario": "Ana", "direccion": "0xA", "monto": "900"})
    assert caro["estado"] == "bloqueada" and "colchón" in caro["motivo"]
    cambiada = h.ejecutar("preparar_pago", {"destinatario": "Ana", "direccion": "0xMALA", "monto": "10"})
    assert cambiada["estado"] == "bloqueada" and cambiada["verificacion"] == "BLOQUEADO"
    nuevo = h.ejecutar("preparar_pago", {"destinatario": "Luis", "direccion": "0xL", "monto": "10"})
    assert nuevo["verificacion"] == "SOSPECHOSO" and nuevo["estado"] == "requiere_aprobacion"


def test_preparar_conversion(tmp_path):
    h, _, _ = crear(tmp_path)
    r = h.ejecutar("preparar_conversion", {"desde": "USDC", "hacia": "COLt", "monto": "50"})
    assert r["ok"] and r["ejecutada"] is False
    assert h.ejecutar("preparar_conversion", {"desde": "USDC", "hacia": "COLt", "monto": "5000"})["estado"] == "bloqueada"
    assert not h.ejecutar("preparar_conversion", {"desde": "USDC", "hacia": "USDC", "monto": "5"})["ok"]
    assert h.ejecutar("preparar_conversion", {"desde": "COLt", "hacia": "USDC", "monto": "5"})["estado"] == "bloqueada"


def _con_direcciones(tmp_path, fn):
    h, _, _ = crear(tmp_path)
    h.ctx.direcciones = fn
    return h


def test_ver_direccion_deposito(tmp_path):
    resp = {"addresses": [{"currency": "USDT", "network": "TRON", "address": "TXYZ"},
                          {"currency": "USDT", "network": "ETH", "address": "0xE"}]}
    h = _con_direcciones(tmp_path, lambda activo: resp)
    r = h.ejecutar("ver_direccion_deposito", {"activo": "usdt"})
    assert r["ok"] and len(r["direcciones"]) == 2 and "red" in r["aviso"].lower()
    r = h.ejecutar("ver_direccion_deposito", {"activo": "USDT", "red": "tron"})
    assert [d["direccion"] for d in r["direcciones"]] == ["TXYZ"]
    assert not h.ejecutar("ver_direccion_deposito", {"activo": "USDT", "red": "SOL"})["ok"]


def test_ver_direccion_deposito_sin_fuente_o_con_error(tmp_path):
    h, _, _ = crear(tmp_path)
    assert not h.ejecutar("ver_direccion_deposito", {"activo": "USDT"})["ok"]

    def falla(_):
        raise RuntimeError("secreto interno")

    r = _con_direcciones(tmp_path, falla).ejecutar("ver_direccion_deposito", {"activo": "USDT"})
    assert not r["ok"] and "secreto" not in r["error"]
