"""Avisos: reglas deterministas que generan avisos con datos y fuente.

Sin red ni IA. Tope configurable por semana y sin repetir (por `clave`). Cada aviso cita su fuente.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from core.modelos import Compromiso
from motor.cobrador import Conciliacion
from motor.redes import ComisionDeMas
from motor.saldo_seguro import SaldoSeguro


class Aviso(BaseModel):
    clave: str  # identifica el aviso para no repetirlo
    tipo: str
    prioridad: int  # menor = más urgente
    texto: str
    fuente: str


def _cobros_vencidos(concs: list[Conciliacion]) -> list[Aviso]:
    return [Aviso(
        clave=f"cobro_vencido:{c.cobro_id}", tipo="cobro_vencido", prioridad=1,
        texto=f"{c.cliente} te debe {c.pendiente} y lleva {c.dias_atraso} día(s) de atraso.",
        fuente="conciliación de cobros esperados vs depósitos (estimado)")
        for c in concs if c.estado == "vencido"]


def _compromisos(compromisos: list[Compromiso], saldo: Optional[SaldoSeguro], hoy: date,
                 dias: int) -> list[Aviso]:
    out: list[Aviso] = []
    if saldo is None or not saldo.determinable:
        return out
    for c in compromisos:
        if not (0 <= (c.fecha - hoy).days <= dias):
            continue
        cubierto = saldo.cobertura_ok
        texto = f"{c.nombre} ({c.monto} {c.activo}) vence el {c.fecha}: "
        texto += "está cubierto con tu saldo." if cubierto else "hoy tu saldo NO lo cubre completo."
        out.append(Aviso(
            clave=f"compromiso:{c.id}:{'ok' if cubierto else 'falta'}", tipo="compromiso",
            prioridad=4 if cubierto else 2, texto=texto,
            fuente="saldo seguro con saldos observados y compromisos confirmados"))
    return out


def _quieto(saldo: Optional[SaldoSeguro], umbral: Optional[Decimal], rend_pct: Optional[Decimal],
            hoy: date) -> list[Aviso]:
    if saldo is None or not saldo.determinable or umbral is None or saldo.libre_usd < umbral:
        return []
    extra = f" La bóveda rinde {rend_pct} % (dato de Belo)." if rend_pct is not None else ""
    anio, semana, _ = hoy.isocalendar()
    return [Aviso(
        clave=f"quieto:{anio}-{semana}", tipo="dinero_quieto", prioridad=3,
        texto=f"Tienes {saldo.libre_usd} USD libres quietos.{extra} Puedes moverlos a la bóveda si quieres.",
        fuente="saldo libre observado y rendimiento reportado por Belo")]


def _comisiones(extra: Optional[ComisionDeMas], minimo: Decimal) -> list[Aviso]:
    if extra is None or extra.total < minimo:
        return []
    return [Aviso(
        clave=f"comision:{extra.activo}:{extra.total}", tipo="comision_de_mas", prioridad=5,
        texto=(f"Pagaste {extra.total} {extra.activo} de más en comisiones "
               f"({extra.envios_con_exceso} envío(s)) por no usar la red más barata."),
        fuente="historial de envíos vs redes de Belo (estimado)")]


def generar_avisos(
    hoy: date,
    conciliaciones: Optional[list[Conciliacion]] = None,
    compromisos: Optional[list[Compromiso]] = None,
    saldo: Optional[SaldoSeguro] = None,
    comision_extra: Optional[ComisionDeMas] = None,
    ya_enviados: Optional[dict[str, date]] = None,
    max_por_semana: int = 3,
    dias_compromiso: int = 7,
    umbral_quieto_usd: Optional[Decimal] = None,
    rendimiento_boveda_pct: Optional[Decimal] = None,
    comision_minima: Decimal = Decimal("1"),
) -> list[Aviso]:
    """Avisos nuevos, por prioridad, sin repetir claves ya enviadas y respetando el tope semanal.

    `ya_enviados`: clave -> fecha de envío. El tope cuenta los enviados en los últimos 7 días.
    """
    enviados = ya_enviados or {}
    en_semana = sum(1 for f in enviados.values() if 0 <= (hoy - f).days < 7)
    cupo = max(0, max_por_semana - en_semana)
    candidatos = (_cobros_vencidos(conciliaciones or [])
                  + _compromisos(compromisos or [], saldo, hoy, dias_compromiso)
                  + _quieto(saldo, umbral_quieto_usd, rendimiento_boveda_pct, hoy)
                  + _comisiones(comision_extra, comision_minima))
    nuevos = sorted((a for a in candidatos if a.clave not in enviados),
                    key=lambda a: (a.prioridad, a.clave))
    return nuevos[:cupo]


def avisos_activos(repo, usuario_id: int) -> bool:
    """Activos por defecto; manda el último ``/avisos on|off`` de la persona.

    Solo cuentan ``avisos:on`` y ``avisos:off``: otros eventos (p. ej. ``avisos:error``) no cambian la
    preferencia, para que un fallo de envío no apague los avisos en silencio.
    """
    eventos = [b.evento for b in repo.listar_bitacora(usuario_id) if b.evento in ("avisos:on", "avisos:off")]
    return not eventos or eventos[-1] == "avisos:on"
