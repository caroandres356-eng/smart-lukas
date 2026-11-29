"""Tareas diarias: avisos y conciliación de cobros. Funciones con dependencias inyectadas.

``enviar(chat_id, texto)`` es síncrona. Nada aquí mueve dinero.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Callable

UMBRAL_QUIETO_USD = Decimal("500")  # libre por encima de esto se considera "dinero quieto"


def avisos_activos(repo, usuario_id: int) -> bool:
    """Activos por defecto; manda el último ``/avisos on|off`` de la persona.

    Solo cuentan ``avisos:on`` y ``avisos:off``: otros eventos (p. ej. ``avisos:error``) no cambian la
    preferencia, para que un fallo de envío no apague los avisos en silencio.
    """
    eventos = [b.evento for b in repo.listar_bitacora(usuario_id) if b.evento in ("avisos:on", "avisos:off")]
    return not eventos or eventos[-1] == "avisos:on"


def _cobros(res: dict) -> list[dict]:
    return (res.get("cobros") or []) if res.get("ok") else []


def conciliar_cobros(repo, crear_herramientas: Callable[[int], object]) -> dict[int, int]:
    """Por persona: concilia cobros con depósitos y marca como cobrados los pagados por completo.

    Devuelve ``{usuario_id: cobros_marcados}``. Un error en una persona no frena a las demás.
    """
    marcados: dict[int, int] = {}
    for u in repo.listar_usuarios():
        try:
            res = crear_herramientas(u.id).ejecutar("ver_cobros", {})
        except Exception as e:  # noqa: BLE001
            repo.registrar("conciliacion:error", {"error": str(e)}, u.id)
            continue
        n = 0
        for c in _cobros(res):
            if c.get("estado") in ("total", "excedente") and str(c.get("cobro_id", "")).isdigit():
                if repo.marcar_cobro(int(c["cobro_id"]), "cobrado"):
                    n += 1
        marcados[u.id] = n
        if n:
            repo.registrar("conciliacion:marcados", {"cobros": n}, u.id)
    return marcados


def enviar_avisos(repo, crear_herramientas: Callable[[int], object], enviar: Callable[[str, str], object],
                  avisos_activos: Callable[[int], bool] = lambda uid: True, hoy: date | None = None) -> int:
    """Manda a cada persona (con avisos activos) cobros vencidos/parciales, compromisos y dinero quieto
    (``motor/avisos.py``, con tope semanal) y presupuesto, sin repetir."""
    enviados = 0
    from canales.enviador import es_chat_telegram

    for u in repo.listar_usuarios():
        if not es_chat_telegram(u.chat_id) or not avisos_activos(u.id):
            continue  # perfiles locales (p. ej. "web-local") no reciben mensajes
        try:
            res = crear_herramientas(u.id).ejecutar("ver_cobros", {})
        except Exception as e:  # noqa: BLE001
            repo.registrar("avisos:error", {"error": str(e)}, u.id)
            continue
        for c in _cobros(res):
            if c.get("estado") not in ("vencido", "parcial"):
                continue
            if not repo.marcar_aviso(u.id, f"cobro_{c['estado']}:{c.get('cobro_id')}"):
                continue
            ok = enviar(u.chat_id, f"Cobro {c['estado']}: {c.get('cliente')} te debe {c.get('pendiente')} "
                                   f"(esperado {c.get('esperado')}, recibido {c.get('recibido')}). "
                                   "¿Quieres que prepare un recordatorio?")
            if ok is False:  # Telegram no lo aceptó: queda en bitácora, no cuenta como enviado
                repo.registrar("avisos:fallo_envio", {"cobro_id": c.get("cobro_id")}, u.id)
                continue
            enviados += 1
        enviados += _avisar_motor(repo, u, crear_herramientas, enviar, hoy or date.today())
        enviados += _avisar_presupuesto(repo, u, crear_herramientas, enviar)
    return enviados


def _avisar_presupuesto(repo, u, crear_herramientas, enviar) -> int:
    """Avisa al 80 % y al 100 % del presupuesto mensual, una vez por mes y umbral."""
    from motor import presupuesto as pres

    try:
        res = crear_herramientas(u.id).ejecutar("ver_presupuesto", {})
    except Exception as e:  # noqa: BLE001
        repo.registrar("avisos:error", {"error": str(e)}, u.id)
        return 0
    if not res.get("ok") or not res.get("presupuesto"):
        return 0
    est = pres.EstadoPresupuesto.model_validate(res["presupuesto"])
    umbral = pres.umbral_alcanzado(est)
    if umbral is None or not repo.marcar_aviso(u.id, f"presupuesto_{umbral}:{est.mes}"):
        return 0
    if enviar(u.chat_id, pres.texto_aviso(est, umbral)) is False:
        repo.registrar("avisos:fallo_envio", {"presupuesto": est.mes}, u.id)
        return 0
    return 1


def _avisar_motor(repo, u, crear_herramientas, enviar, hoy: date) -> int:
    """Compromisos por vencer y dinero quieto vía ``motor.avisos`` (tope semanal, sin repetir)."""
    from core.modelos import Compromiso
    from motor import avisos as motor_avisos
    from motor.saldo_seguro import SaldoSeguro

    try:
        res = crear_herramientas(u.id).ejecutar("ver_panorama", {})
        if not res.get("ok") or not res.get("saldo_seguro"):
            return 0
        saldo =SaldoSeguro.model_validate(res["saldo_seguro"])
        compromisos = [Compromiso.model_validate(c) for c in res.get("compromisos") or []]
        nuevos = motor_avisos.generar_avisos(
            hoy, compromisos=compromisos, saldo=saldo, ya_enviados=repo.avisos_enviados(u.id),
            umbral_quieto_usd=UMBRAL_QUIETO_USD)
    except Exception as e:  # noqa: BLE001
        repo.registrar("avisos:error", {"error": str(e)}, u.id)
        return 0
    n = 0
    for a in nuevos:
        if not repo.marcar_aviso(u.id, a.clave):
            continue
        if enviar(u.chat_id, a.texto + "\n(Fuente: " + a.fuente + ")") is False:
            repo.registrar("avisos:fallo_envio", {"clave": a.clave}, u.id)
            continue
        n += 1
    return n
