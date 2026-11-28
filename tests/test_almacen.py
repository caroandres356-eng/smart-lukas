from decimal import Decimal

import pytest
from sqlalchemy import select

from almacen.cifrado import CifradoError, generar_llave
from almacen.modelos_db import TokenBelo
from almacen.repositorio import crear_repositorio


@pytest.fixture
def repo():
    return crear_repositorio("sqlite:///:memory:", llave=generar_llave())


def test_usuario_idempotente(repo):
    a = repo.obtener_o_crear_usuario("1", "Ana")
    b = repo.obtener_o_crear_usuario("1")
    assert a.id == b.id and repo.usuario_por_chat("2") is None


def test_token_cifrado(repo):
    u = repo.obtener_o_crear_usuario("1")
    repo.guardar_token(u.id, "secreto-abc")
    with repo._sesion() as s:
        assert "secreto-abc" not in s.scalar(select(TokenBelo)).token_cifrado
    assert repo.leer_token(u.id) == "secreto-abc"
    repo.guardar_token(u.id, "otro")
    assert repo.leer_token(u.id) == "otro"
    repo.borrar_token(u.id)
    assert repo.leer_token(u.id) is None


def test_token_sin_llave(monkeypatch):
    monkeypatch.delenv("CIFRADO_LLAVE", raising=False)
    r = crear_repositorio("sqlite:///:memory:", llave="")
    u = r.obtener_o_crear_usuario("1")
    with pytest.raises(CifradoError):
        r.guardar_token(u.id, "x")


def test_token_llave_incorrecta():
    r = crear_repositorio("sqlite:///:memory:", llave=generar_llave())
    u = r.obtener_o_crear_usuario("1")
    r.guardar_token(u.id, "x")
    r._llave = generar_llave()
    with pytest.raises(CifradoError):
        r.leer_token(u.id)


def test_politicas_versionadas(repo):
    u = repo.obtener_o_crear_usuario("1")
    assert repo.politica_vigente(u.id) is None
    assert repo.guardar_politica(u.id, dict(a=1)) == 1
    assert repo.guardar_politica(u.id, dict(a=2)) == 2
    assert repo.politica_vigente(u.id) == (2, dict(a=2))
    assert [v for v, _ in repo.historial_politicas(u.id)] == [1, 2]


def test_crud_cobros_compromisos_metas(repo):
    u = repo.obtener_o_crear_usuario("1")
    c = repo.crear_cobro(u.id, "Acme", "100.50", "USDC", "2026-12-01")
    assert Decimal(repo.listar_cobros(u.id)[0].monto) == Decimal("100.50")
    assert repo.marcar_cobro(c, "recibido") and repo.listar_cobros(u.id, "esperado") == []
    assert repo.borrar_cobro(c) and not repo.borrar_cobro(c)
    k = repo.crear_compromiso(u.id, "Arriendo", "300", "COLt", "2026-12-05")
    assert repo.marcar_compromiso(k, "pagado") and repo.listar_compromisos(u.id, "pagado")
    m = repo.crear_meta(u.id, "Laptop", "1200", "USDT")
    assert repo.listar_metas(u.id)[0].nombre == "Laptop" and repo.borrar_meta(m)
    with pytest.raises(Exception):
        repo.crear_cobro(u.id, "X", "no-es-número", "USDC", "2026-12-01")


def test_bitacora_y_avisos(repo):
    u = repo.obtener_o_crear_usuario("1")
    repo.registrar("inicio", dict(ok=True), u.id)
    repo.registrar("otro")
    assert len(repo.listar_bitacora()) == 2 and len(repo.listar_bitacora(u.id, "inicio")) == 1
    assert repo.marcar_aviso(u.id, "k") is True
    assert repo.marcar_aviso(u.id, "k") is False
    assert repo.aviso_enviado(u.id, "k") and not repo.aviso_enviado(u.id, "z")
