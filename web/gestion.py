"""Pantallas editables: Cobros, Compromisos y metas, Reglas y Bitácora (todas sobre el almacén)."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal, InvalidOperation

import streamlit as st

from core.modelos import GastoFijo
from motor.metas import CAMPOS_EDITABLES, ReglaInvalida, cambiar_gastos_fijos, cambiar_regla
from web import componentes, datos
from web.estado import MODOS_SIMULADOS, es_simulado  # noqa: F401 (MODOS_SIMULADOS se reexporta)


def _encabezado(titulo: str, subtitulo: str = "") -> None:
    """Mismo encabezado que el resto de pantallas; la insignia "Datos simulados" solo si el banco no es real."""
    componentes.encabezado(titulo, subtitulo, simulado=es_simulado())


def _form_monto(clave: str, etiqueta: str):
    """Campos comunes: texto, monto, activo y fecha. Devuelve (texto, monto, activo, fecha, enviado)."""
    with st.form(clave, clear_on_submit=True):
        texto = st.text_input(etiqueta)
        monto = st.text_input("Monto", value="100")
        activo = st.selectbox("Activo", datos.ACTIVOS)
        fecha = st.date_input("Fecha", value=st.session_state["reloj"].hoy() + timedelta(days=7))
        return texto, monto, activo, fecha, st.form_submit_button("Agregar")


def render_cobros() -> None:
    repo, uid = datos.repo_sesion()
    _encabezado("Cobros", "Lo que esperas recibir. Es estimado hasta que llegue a Belo.")
    texto, monto, activo, fecha, ok = _form_monto("f_cobro", "Cliente")
    if ok:
        try:
            datos.agregar_cobro(repo, uid, texto, monto, activo, fecha)
            st.success("Cobro agregado.")
        except ValueError as e:
            st.error(str(e))
    for r in repo.listar_cobros(uid):
        a, b, c = st.columns([5, 1, 1])
        a.write(f"**{r.cliente}** · {r.monto} {r.activo} · {r.fecha_esperada} · {r.estado}")
        if r.estado == "esperado" and b.button("Recibido", key=f"rc{r.id}"):
            repo.marcar_cobro(r.id, "recibido")
            st.rerun()
        if c.button("Borrar", key=f"bc{r.id}"):
            repo.borrar_cobro(r.id)
            st.rerun()


def render_compromisos() -> None:
    repo, uid = datos.repo_sesion()
    _encabezado("Compromisos y metas", "Lo que ya tienes comprometido y lo que quieres apartar.")
    t1, t2 = st.tabs(["Compromisos", "Metas"])
    with t1:
        texto, monto, activo, fecha, ok = _form_monto("f_comp", "Descripción")
        if ok:
            try:
                datos.agregar_compromiso(repo, uid, texto, monto, activo, fecha)
                st.success("Compromiso agregado.")
            except ValueError as e:
                st.error(str(e))
        for r in repo.listar_compromisos(uid):
            a, b, c = st.columns([5, 1, 1])
            a.write(f"**{r.descripcion}** · {r.monto} {r.activo} · {r.fecha_limite} · {r.estado}")
            if r.estado == "pendiente" and b.button("Pagado", key=f"pc{r.id}"):
                repo.marcar_compromiso(r.id, "pagado")
                st.rerun()
            if c.button("Borrar", key=f"bm{r.id}"):
                repo.borrar_compromiso(r.id)
                st.rerun()
    with t2:
        with st.form("f_meta", clear_on_submit=True):
            nombre = st.text_input("Nombre de la meta")
            obj = st.text_input("Objetivo", value="1000")
            act = st.selectbox("Activo", datos.ACTIVOS, key="act_meta")
            if st.form_submit_button("Agregar meta"):
                try:
                    datos.agregar_meta(repo, uid, nombre, obj, act)
                    st.success("Meta agregada.")
                except ValueError as e:
                    st.error(str(e))
        for r in repo.listar_metas(uid):
            a, b = st.columns([6, 1])
            a.write(f"**{r.nombre}** · objetivo {r.monto_objetivo} {r.activo} · {r.estado}")
            if b.button("Borrar", key=f"bt{r.id}"):
                repo.borrar_meta(r.id)
                st.rerun()


def render_reglas() -> None:
    repo, uid = datos.repo_sesion()
    _encabezado("Reglas", "Las mismas reglas y la misma validación que en el bot. Cada cambio guarda una versión nueva.")
    pol = st.session_state["politica"]
    campo = st.selectbox("Regla", sorted(CAMPOS_EDITABLES), format_func=lambda c: f"{c} (hoy: {getattr(pol, c)})")
    valor = st.text_input("Valor nuevo")
    if st.button("Guardar regla"):
        try:
            nueva, version = cambiar_regla(pol, campo, valor, almacen=repo, usuario_id=uid)
            st.session_state["politica"] = nueva
            repo.registrar("regla_cambiada", {"campo": campo, "valor": valor, "version": version}, uid)
            st.success(f"Listo, regla guardada (versión {version}).")
        except ReglaInvalida as e:
            st.error(str(e))
    with st.expander("Política vigente"):
        st.json(st.session_state["politica"].model_dump(mode="json"))
    with st.expander("Historial de versiones"):
        for v, _contenido in repo.historial_politicas(uid):
            st.write(f"Versión {v}")

    st.subheader("Gastos fijos mensuales")
    with st.form("f_gasto_fijo", clear_on_submit=True):
        nombre = st.text_input("Nombre del gasto fijo")
        monto = st.text_input("Monto mensual en COP")
        dia = st.number_input("Día de vencimiento", min_value=1, max_value=31, value=1, step=1)
        agregar = st.form_submit_button("Agregar gasto fijo")
    if agregar:
        try:
            if not nombre.strip():
                raise ReglaInvalida("Escribe el nombre del gasto fijo.")
            monto_cop = Decimal(monto.strip().replace(",", "."))
            if not monto_cop.is_finite() or monto_cop < 0:
                raise ReglaInvalida("El monto debe ser un número válido mayor o igual a cero.")
            gasto = GastoFijo(nombre=nombre.strip(), monto_cop=monto_cop, dia=int(dia))
            nueva, version = cambiar_gastos_fijos(
                st.session_state["politica"], [*st.session_state["politica"].gastos_fijos, gasto],
                almacen=repo, usuario_id=uid,
            )
            st.session_state["politica"] = nueva
            repo.registrar("gasto_fijo_agregado", {
                "nombre": gasto.nombre, "monto_cop": str(gasto.monto_cop),
                "dia": gasto.dia, "version": version,
            }, uid)
            st.success(f"Gasto fijo guardado (versión {version}).")
        except (InvalidOperation, ReglaInvalida, ValueError) as e:
            st.error(str(e))

    for indice, gasto in enumerate(st.session_state["politica"].gastos_fijos):
        a, b = st.columns([5, 1])
        a.write(f"**{gasto.nombre}** · COP {gasto.monto_cop} · día {gasto.dia}")
        if b.button("Quitar", key=f"gasto_fijo_{indice}"):
            nueva, version = cambiar_gastos_fijos(
                st.session_state["politica"],
                [g for i, g in enumerate(st.session_state["politica"].gastos_fijos) if i != indice],
                almacen=repo, usuario_id=uid,
            )
            st.session_state["politica"] = nueva
            repo.registrar("gasto_fijo_quitado", {"nombre": gasto.nombre, "version": version}, uid)


def render_bitacora() -> None:
    repo, uid = datos.repo_sesion()
    _encabezado("Bitácora", "Lo que hiciste tú y lo que preparó el agente, del más reciente al más antiguo.")
    filas = repo.listar_bitacora(uid)  # solo la actividad de quien mira, nunca la de otros usuarios
    if not filas:
        st.info("Aún no hay actividad registrada.")
        return
    st.dataframe([{"Cuándo": str(b.creado)[:19], "Evento": b.evento,
                   "Detalle": json.dumps(json.loads(b.detalle_json), ensure_ascii=False)} for b in reversed(filas)],
                 hide_index=True)
