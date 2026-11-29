"""Tests del ejecutor con BeloSimulado (sin red)."""
from datetime import date
from decimal import Decimal

from almacen.repositorio import crear_repositorio
from banco.belo_mcp import BeloMcpBanco
from banco.belo_simulado import BeloSimulado
from core.modelos import Operacion
from servidor.ejecutor import Ejecutor


def _op(monto="100"):
    return Operacion(tipo="conversion", desde="USDC", hacia="COLt", monto=Decimal(monto),
                     categoria="ahorro", fecha_programada=date(2026, 11, 28))


def _repo(tmp_path):
    return crear_repositorio(f"sqlite:///{tmp_path / 't.db'}", "a" * 43 + "=")


def _armar(tmp_path, escritura=True):
    sim = BeloSimulado()
    banco = BeloMcpBanco(cliente=sim, escritura=escritura)
    repo = _repo(tmp_path)
    return sim, Ejecutor(banco, repo, intentos=2, dormir=lambda s: None), repo


def _eventos(repo):
    return [b.evento for b in repo.listar_bitacora()]


def test_escritura_apagada_no_toca_belo(tmp_path):
    sim, ej, repo = _armar(tmp_path, escritura=False)
    r = ej.ejecutar(_op())
    assert not r.ok and "apagada" in r.mensaje
    assert sim.llamadas == [] and _eventos(repo) == ["ejecucion_bloqueada"]


def test_queda_pendiente_hasta_que_la_persona_aprueba(tmp_path):
    sim, ej, repo = _armar(tmp_path)
    op = _op()
    r = ej.ejecutar(op)
    assert not r.ok and "aprobación" in r.mensaje
    assert sim.saldo("USDC") == Decimal("1000")
    sim.aprobar(sim._orden[0])
    r2 = ej.ejecutar(op)  # mismo id: consulta estado, no repite
    assert r2.ok and len(sim._orden) == 1
    assert sim.saldo("USDC") == Decimal("900")
    assert "ejecucion_completada" in _eventos(repo)


def test_rechazada_en_belo(tmp_path):
    sim, ej, _ = _armar(tmp_path)
    op = _op()
    ej.ejecutar(op)
    sim.rechazar(sim._orden[0])
    assert "rejected" in ej.ejecutar(op).mensaje


def test_timeout_al_confirmar_consulta_estado_sin_reintentar(tmp_path):
    sim = BeloSimulado()
    conteo = {"confirm": 0}

    def caller(tool, args):
        if tool == "belo_confirm_swap":
            conteo["confirm"] += 1
            sim.llamar(tool, args)  # llegó a Belo pero se perdió la respuesta
            raise TimeoutError("timeout")
        return sim.llamar(tool, args)

    ej = Ejecutor(BeloMcpBanco(caller=caller, escritura=True), _repo(tmp_path), intentos=2, dormir=lambda s: None)
    r = ej.ejecutar(_op())
    assert conteo["confirm"] == 1 and not r.ok and "aprobación" in r.mensaje
    assert sim._tx[sim._orden[0]]["status"] == "awaiting_approval"


def test_saldo_insuficiente_no_confirma(tmp_path):
    sim, ej, repo = _armar(tmp_path)
    r = ej.ejecutar(_op("999999"))
    assert not r.ok and "No pude preparar" in r.mensaje
    assert "ejecucion_error" in _eventos(repo)


def test_pago_pix_y_sin_destino(tmp_path):
    sim, ej, _ = _armar(tmp_path)
    op = Operacion(tipo="pago", desde="USDT", monto=Decimal("50"), categoria="proveedor",
                   fecha_programada=date(2026, 11, 28))
    assert "destino" in ej.ejecutar(op).mensaje
    r = ej.ejecutar(op, {"tipo": "pix", "direccion": "lukas@pix.test"})
    assert not r.ok and len(sim._orden) == 1


# ---- aprobación → ejecutor (servidor/aprobacion.py)
def test_aprobar_operacion_guardada_no_repite(tmp_path):
    from servidor.aprobacion import aprobar_operacion, guardar_operacion, rechazar_operacion
    sim, ej, repo = _armar(tmp_path)
    op = _op()
    guardar_operacion(repo, 1, op)
    assert aprobar_operacion(repo, 1, "no-existe", ej.banco) is None
    assert not rechazar_operacion(repo, 1, "no-existe")
    ej1 = Ejecutor(ej.banco, repo, usuario_id=1, intentos=2, dormir=lambda s: None)
    assert aprobar_operacion(repo, 1, op.id, ej.banco, ejecutor=ej1)
    assert aprobar_operacion(repo, 1, op.id, ej.banco, ejecutor=ej1)
    assert [b.evento for b in repo.listar_bitacora(1, "ejecucion_preview")].__len__() == 1


def test_aprobar_con_escritura_apagada_solo_registra(tmp_path):
    from servidor.aprobacion import aprobar_operacion, guardar_operacion
    sim, ej, repo = _armar(tmp_path, escritura=False)
    op = _op()
    guardar_operacion(repo, 1, op)
    assert "apagada" in aprobar_operacion(repo, 1, op.id, ej.banco)
    assert sim.llamadas == []
