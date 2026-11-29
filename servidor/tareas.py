"""Tareas diarias: avisos y conciliación de cobros. Funciones con dependencias inyectadas.

``enviar(chat_id, texto)`` es síncrona. Nada aquí mueve dinero.
"""
from __future__ import annotations

from typing import Callable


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
                  avisos_activos: Callable[[int], bool] = lambda uid: True) -> int:
    """Manda a cada persona (con avisos activos) los cobros vencidos/parciales, sin repetir."""
    enviados = 0
    for u in repo.listar_usuarios():
        if not avisos_activos(u.id):
            continue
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
            enviar(u.chat_id, f"Cobro {c['estado']}: {c.get('cliente')} te debe {c.get('pendiente')} "
                              f"(esperado {c.get('esperado')}, recibido {c.get('recibido')}). "
                              "¿Quieres que prepare un recordatorio?")
            enviados += 1
    return enviados
