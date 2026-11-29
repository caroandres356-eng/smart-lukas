"""Almacén: persistencia con SQLAlchemy (SQLite por defecto)."""
from almacen.repositorio import Repositorio, crear_repositorio

__all__ = ["Repositorio", "crear_repositorio"]
