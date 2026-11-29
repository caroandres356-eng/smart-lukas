"""Verificador de destinatarios: APTO / SOSPECHOSO / BLOQUEADO con motivo.

Compara contra los destinatarios conocidos de la persona. Sin red. Nunca mueve dinero.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel

Resultado = Literal["APTO", "SOSPECHOSO", "BLOQUEADO"]


class Destinatario(BaseModel):
    """Destinatario conocido (o candidato): nombre, dirección y red."""

    nombre: str
    direccion: str
    red: str = ""


class Verificacion(BaseModel):
    resultado: Resultado
    motivo: str


def _norm(s: str) -> str:
    return s.strip().lower()


def verificar_destinatario(
    candidato: Destinatario,
    conocidos: list[Destinatario],
    bloqueados: Optional[list[str]] = None,
) -> Verificacion:
    """Conocido y misma dirección → APTO; nuevo → SOSPECHOSO; dirección cambiada o en lista negra → BLOQUEADO."""
    dir_c = _norm(candidato.direccion)
    if dir_c in {_norm(b) for b in (bloqueados or [])}:
        return Verificacion(resultado="BLOQUEADO", motivo="La dirección está en tu lista de bloqueados.")
    if not dir_c:
        return Verificacion(resultado="BLOQUEADO", motivo="Falta la dirección del destinatario.")
    mismo_nombre = [k for k in conocidos if _norm(k.nombre) == _norm(candidato.nombre)]
    if mismo_nombre:
        if any(_norm(k.direccion) == dir_c for k in mismo_nombre):
            return Verificacion(resultado="APTO", motivo=f"{candidato.nombre} ya es un destinatario conocido con la misma dirección.")
        return Verificacion(
            resultado="BLOQUEADO",
            motivo=f"La dirección de {candidato.nombre} cambió respecto a la que conocemos. Confírmala por otro canal antes de enviar.",
        )
    otro = [k for k in conocidos if _norm(k.direccion) == dir_c]
    if otro:
        return Verificacion(
            resultado="SOSPECHOSO",
            motivo=f"Esa dirección ya pertenece a {otro[0].nombre}, no a {candidato.nombre}.",
        )
    return Verificacion(resultado="SOSPECHOSO", motivo=f"{candidato.nombre} es un destinatario nuevo: revísalo antes de enviar.")
