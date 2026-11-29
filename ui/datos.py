"""Acceso de la UI al almacén y conversión a modelos del contrato (lógica sin Streamlit, testeable)."""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal, InvalidOperation

from core.modelos import CobroEsperado, Compromiso, Meta, RedTransferencia

CHAT_LOCAL = "web-local"
ACTIVOS = ["USDC", "USDT", "COLt"]
# Redes de ejemplo (fuente="simulado") cuando el banco no las expone.
REDES_EJEMPLO = [
    RedTransferencia(nombre="Polygon", activo="USDC", comision=Decimal("0.10"), fuente="simulado"),
    RedTransferencia(nombre="Tron", activo="USDC", comision=Decimal("1.00"), fuente="simulado"),
    RedTransferencia(nombre="Ethereum", activo="USDC", comision=Decimal("4.50"), fuente="simulado"),
    RedTransferencia(nombre="Tron", activo="USDT", comision=Decimal("1.00"), fuente="simulado"),
    RedTransferencia(nombre="Polygon", activo="USDT", comision=Decimal("0.12"), fuente="simulado"),
]


def monto_valido(texto: str) -> Decimal:
    """Convierte texto a Decimal positivo; ValueError con mensaje claro si no sirve."""
    try:
        v = Decimal(str(texto).strip().replace(",", "."))
    except InvalidOperation as e:
        raise ValueError(f"'{texto}' no es un monto válido.") from e
    if not v.is_finite() or v <= 0:
        raise ValueError("El monto debe ser mayor que cero.")
    return v


def usuario_id(repo, identificador_sesion: str = CHAT_LOCAL) -> int:
    return repo.obtener_o_crear_usuario(identificador_sesion, "Local").id


def cobros(repo, uid: int, estado: str | None = "esperado") -> list[CobroEsperado]:
    return [CobroEsperado(cliente=r.cliente, monto=Decimal(r.monto), activo=r.activo,
                          fecha_esperada=date.fromisoformat(r.fecha_esperada), estado=r.estado)
            for r in repo.listar_cobros(uid, estado)]


def compromisos(repo, uid: int, estado: str | None = "pendiente") -> list[Compromiso]:
    return [Compromiso(nombre=r.descripcion, monto=Decimal(r.monto), activo=r.activo,
                       fecha=date.fromisoformat(r.fecha_limite), origen="confirmado")
            for r in repo.listar_compromisos(uid, estado)]


def metas(repo, uid: int) -> list[Meta]:
    return [Meta(nombre=r.nombre, objetivo=Decimal(r.monto_objetivo), activo=r.activo)
            for r in repo.listar_metas(uid, "activa")]


def agregar_cobro(repo, uid: int, cliente: str, monto: str, activo: str, fecha: date) -> int:
    if not cliente.strip():
        raise ValueError("Falta el nombre del cliente.")
    return repo.crear_cobro(uid, cliente.strip(), monto_valido(monto), activo, fecha.isoformat())


def agregar_compromiso(repo, uid: int, descripcion: str, monto: str, activo: str, fecha: date) -> int:
    if not descripcion.strip():
        raise ValueError("Falta la descripción.")
    return repo.crear_compromiso(uid, descripcion.strip(), monto_valido(monto), activo, fecha.isoformat())


def agregar_meta(repo, uid: int, nombre: str, objetivo: str, activo: str) -> int:
    if not nombre.strip():
        raise ValueError("Falta el nombre de la meta.")
    return repo.crear_meta(uid, nombre.strip(), monto_valido(objetivo), activo)


def saldos_dict(banco) -> dict[str, Decimal]:
    return {s.moneda: Decimal(s.monto) for s in banco.saldos()}


def repo_compartido():
    """Repositorio de la sesión (se crea una vez); mismo almacén que usa el bot."""
    import streamlit as st

    if "repo" not in st.session_state:
        from almacen.repositorio import crear_repositorio

        st.session_state["repo"] = crear_repositorio()
    return st.session_state["repo"]


def repo_sesion():
    """(repositorio, usuario_id) guardados en la sesión de Streamlit."""
    import streamlit as st

    repo_compartido()
    if "uid" not in st.session_state:  # identificado por /web: el uid ya viene fijado
        st.session_state["identificador_web"] = CHAT_LOCAL
        st.session_state["uid"] = usuario_id(st.session_state["repo"], CHAT_LOCAL)
    return st.session_state["repo"], st.session_state["uid"]


def saldo_seguro_sesion(repo, uid: int, banco, hoy: date, politica, **extra):
    """Saldo seguro con lo guardado en el almacén y los saldos del banco."""
    from motor.saldo_seguro import calcular_saldo_seguro

    return calcular_saldo_seguro(saldos_dict(banco), compromisos(repo, uid), cobros(repo, uid), hoy,
                                 colchon_usd=politica.colchon_usd, impuestos_pct=politica.impuestos_pct,
                                 tasas_usd=tasas_usd(banco), gastos_fijos=politica.gastos_fijos, **extra)


def tasas_usd(banco) -> dict[str, Decimal]:
    """Devuelve conversión COP/USD solo cuando el modo permite cotizar sin tools de escritura."""
    if (os.getenv("BANCO_MODO") or "fakes").strip().lower() == "mcp":
        return {}
    try:
        c = banco.cotizacion("USD", "COP")
    except NotImplementedError:
        return {}
    return {"COP": Decimal("1") / Decimal(c.tasa)}
