"""Pantalla Reportes y ajustes: descargas Excel/Word, avisos y estado de conexión Belo/Telegram."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import streamlit as st

from motor.reportes import DatosReporte, generar_excel, generar_word
from web import datos, estado


def _bytes(fn, nombre: str, d: DatosReporte) -> bytes:
    with tempfile.TemporaryDirectory() as t:
        return fn(d, Path(t) / nombre).read_bytes()


def render() -> None:
    s = st.session_state
    repo, uid = datos.repo_sesion()
    st.title("Reportes y ajustes")
    if estado.es_simulado():
        estado.etiqueta_fuente("simulado")
    t1, t2 = st.tabs(["Reportes", "Conexiones y avisos"])
    with t1:
        ss = datos.saldo_seguro_sesion(repo, uid, s["banco"], s["reloj"].hoy(), s["politica"])
        d = DatosReporte(periodo=f"{s['reloj'].hoy():%Y-%m}", metas=datos.metas(repo, uid),
                         saldo_libre_usd=ss.libre_usd)
        st.download_button("Descargar Excel", _bytes(generar_excel, "reporte.xlsx", d), "reporte.xlsx")
        st.download_button("Descargar Word", _bytes(generar_word, "reporte.docx", d), "reporte.docx")
    with t2:
        st.write("**Belo:** " + (f"modo {s['modo']} (conexión real)" if not estado.es_simulado()
                                  else f"modo {s['modo']} (sin conexión real)"))
        hay_token = os.getenv("TELEGRAM_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
        st.write("**Telegram:** " + ("token configurado" if hay_token else "sin token: llena `.env` y reinicia"))
        st.caption("Para conectar Belo se usa el enlace de OAuth del servidor; la conexión real la prueba una persona.")
        st.toggle("Avisos diarios de cobros y compromisos", value=True, key="avisos_on")
