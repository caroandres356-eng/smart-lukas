"""Repositorio con CRUD sobre el almacén. Montos entran/salen como Decimal."""
import hashlib
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from almacen import cifrado
from almacen.modelos_db import (AvisoEnviado, Base, Bitacora, CobroEsperado, Compromiso, ConfigApp, Meta,
                                Politica, TokenBelo, TokenWeb, Usuario)

URL_POR_DEFECTO = "sqlite:///almacen/lukas.db"


def _monto(v) -> str:
    return str(Decimal(str(v)))  # valida; rechaza basura


def normalizar_url(url: str) -> str:
    """postgres:// y postgresql:// → postgresql+psycopg:// (driver psycopg 3)."""
    for prefijo in ("postgres://", "postgresql://"):
        if url.startswith(prefijo):
            return "postgresql+psycopg://" + url[len(prefijo):]
    return url


def crear_engine(url: str):
    """Engine de SQLAlchemy; Postgres lleva pool_pre_ping. No se conecta hasta usarlo."""
    url = normalizar_url(url)
    if url.startswith("sqlite"):
        return create_engine(url)
    return create_engine(url, pool_pre_ping=True)


class Repositorio:
    def __init__(self, url: str | None = None, llave: str | None = None):
        self.url = normalizar_url(url or os.getenv("DATABASE_URL") or URL_POR_DEFECTO)
        self._llave = llave
        if self.url.startswith("sqlite:///") and ":memory:" not in self.url:
            Path(self.url[len("sqlite:///"):]).parent.mkdir(parents=True, exist_ok=True)
        self.engine = crear_engine(self.url)
        Base.metadata.create_all(self.engine)
        self._Sesion = sessionmaker(self.engine, expire_on_commit=False)

    def _sesion(self) -> Session:
        return self._Sesion()

    # --- usuarios ---
    def obtener_o_crear_usuario(self, chat_id: str, nombre: str = "") -> Usuario:
        with self._sesion() as s:
            u = s.scalar(select(Usuario).where(Usuario.chat_id == str(chat_id)))
            if u is None:
                u = Usuario(chat_id=str(chat_id), nombre=nombre)
                s.add(u)
                s.commit()
            return u

    def listar_usuarios(self) -> list[Usuario]:
        with self._sesion() as s:
            return list(s.scalars(select(Usuario).order_by(Usuario.id)).all())

    def usuario_por_chat(self, chat_id: str) -> Usuario | None:
        with self._sesion() as s:
            return s.scalar(select(Usuario).where(Usuario.chat_id == str(chat_id)))

    # --- tokens (cifrados) ---
    def guardar_token(self, usuario_id: int, token: str) -> None:
        enc = cifrado.cifrar(token, self._llave)
        with self._sesion() as s:
            t = s.scalar(select(TokenBelo).where(TokenBelo.usuario_id == usuario_id))
            if t is None:
                s.add(TokenBelo(usuario_id=usuario_id, token_cifrado=enc))
            else:
                t.token_cifrado = enc
            s.commit()

    def leer_token(self, usuario_id: int) -> str | None:
        with self._sesion() as s:
            t = s.scalar(select(TokenBelo).where(TokenBelo.usuario_id == usuario_id))
            return cifrado.descifrar(t.token_cifrado, self._llave) if t else None

    def borrar_token(self, usuario_id: int) -> None:
        with self._sesion() as s:
            t = s.scalar(select(TokenBelo).where(TokenBelo.usuario_id == usuario_id))
            if t:
                s.delete(t)
                s.commit()

    # --- configuración de la app (cifrada) ---
    def guardar_config(self, clave: str, valor: str) -> None:
        enc = cifrado.cifrar(valor, self._llave)
        with self._sesion() as s:
            c = s.get(ConfigApp, clave)
            if c is None:
                s.add(ConfigApp(clave=clave, valor_cifrado=enc))
            else:
                c.valor_cifrado = enc
            s.commit()

    def leer_config(self, clave: str) -> str | None:
        with self._sesion() as s:
            c = s.get(ConfigApp, clave)
            return cifrado.descifrar(c.valor_cifrado, self._llave) if c else None

    # --- políticas versionadas ---
    def guardar_politica(self, usuario_id: int, contenido: dict) -> int:
        """Crea una versión nueva (nunca sobrescribe). Devuelve el número de versión."""
        with self._sesion() as s:
            ultima = s.scalars(select(Politica.version).where(Politica.usuario_id == usuario_id)
                               .order_by(Politica.version.desc())).first() or 0
            s.add(Politica(usuario_id=usuario_id, version=ultima + 1,
                           contenido_json=json.dumps(contenido, ensure_ascii=False)))
            s.commit()
            return ultima + 1

    def politica_vigente(self, usuario_id: int) -> tuple[int, dict] | None:
        with self._sesion() as s:
            p = s.scalars(select(Politica).where(Politica.usuario_id == usuario_id)
                          .order_by(Politica.version.desc())).first()
            return (p.version, json.loads(p.contenido_json)) if p else None

    def historial_politicas(self, usuario_id: int) -> list[tuple[int, dict]]:
        with self._sesion() as s:
            ps = s.scalars(select(Politica).where(Politica.usuario_id == usuario_id)
                           .order_by(Politica.version)).all()
            return [(p.version, json.loads(p.contenido_json)) for p in ps]

    # --- CRUD genérico de cobros, compromisos y metas ---
    def _crear(self, modelo, **campos) -> int:
        for k in ("monto", "monto_objetivo"):
            if k in campos:
                campos[k] = _monto(campos[k])
        with self._sesion() as s:
            o = modelo(**campos)
            s.add(o)
            s.commit()
            return o.id

    def _listar(self, modelo, usuario_id: int, estado: str | None = None) -> list:
        q = select(modelo).where(modelo.usuario_id == usuario_id)
        if estado:
            q = q.where(modelo.estado == estado)
        with self._sesion() as s:
            return list(s.scalars(q.order_by(modelo.id)).all())

    def _estado(self, modelo, id_: int, estado: str) -> bool:
        with self._sesion() as s:
            o = s.get(modelo, id_)
            if o is None:
                return False
            o.estado = estado
            s.commit()
            return True

    def _borrar(self, modelo, id_: int) -> bool:
        with self._sesion() as s:
            o = s.get(modelo, id_)
            if o is None:
                return False
            s.delete(o)
            s.commit()
            return True

    def crear_cobro(self, usuario_id, cliente, monto, activo, fecha_esperada) -> int:
        return self._crear(CobroEsperado, usuario_id=usuario_id, cliente=cliente, monto=monto,
                           activo=activo, fecha_esperada=str(fecha_esperada))

    def listar_cobros(self, usuario_id, estado=None):
        return self._listar(CobroEsperado, usuario_id, estado)

    def marcar_cobro(self, id_, estado) -> bool:
        return self._estado(CobroEsperado, id_, estado)

    def borrar_cobro(self, id_) -> bool:
        return self._borrar(CobroEsperado, id_)

    def crear_compromiso(self, usuario_id, descripcion, monto, activo, fecha_limite) -> int:
        return self._crear(Compromiso, usuario_id=usuario_id, descripcion=descripcion, monto=monto,
                           activo=activo, fecha_limite=str(fecha_limite))

    def listar_compromisos(self, usuario_id, estado=None):
        return self._listar(Compromiso, usuario_id, estado)

    def marcar_compromiso(self, id_, estado) -> bool:
        return self._estado(Compromiso, id_, estado)

    def borrar_compromiso(self, id_) -> bool:
        return self._borrar(Compromiso, id_)

    def crear_meta(self, usuario_id, nombre, monto_objetivo, activo) -> int:
        return self._crear(Meta, usuario_id=usuario_id, nombre=nombre,
                           monto_objetivo=monto_objetivo, activo=activo)

    def listar_metas(self, usuario_id, estado=None):
        return self._listar(Meta, usuario_id, estado)

    def marcar_meta(self, id_, estado) -> bool:
        return self._estado(Meta, id_, estado)

    def borrar_meta(self, id_) -> bool:
        return self._borrar(Meta, id_)

    # --- bitácora ---
    def registrar(self, evento: str, detalle: dict | None = None, usuario_id: int | None = None) -> int:
        return self._crear(Bitacora, usuario_id=usuario_id, evento=evento,
                           detalle_json=json.dumps(detalle or {}, ensure_ascii=False, default=str))

    def listar_bitacora(self, usuario_id: int | None = None, evento: str | None = None) -> list:
        q = select(Bitacora)
        if usuario_id is not None:
            q = q.where(Bitacora.usuario_id == usuario_id)
        if evento:
            q = q.where(Bitacora.evento == evento)
        with self._sesion() as s:
            return list(s.scalars(q.order_by(Bitacora.id)).all())

    # --- avisos ---
    def marcar_aviso(self, usuario_id: int, clave: str) -> bool:
        """True si es la primera vez (se debe avisar); False si ya se había enviado."""
        with self._sesion() as s:
            s.add(AvisoEnviado(usuario_id=usuario_id, clave=clave))
            try:
                s.commit()
                return True
            except IntegrityError:
                s.rollback()
                return False

    def avisos_enviados(self, usuario_id: int) -> dict:
        """Clave -> fecha (date) de cada aviso ya enviado a la persona."""
        with self._sesion() as s:
            filas = s.scalars(select(AvisoEnviado).where(AvisoEnviado.usuario_id == usuario_id)).all()
            return {f.clave: f.creado.date() for f in filas}

    def aviso_enviado(self, usuario_id: int, clave: str) -> bool:
        with self._sesion() as s:
            return s.scalar(select(AvisoEnviado).where(AvisoEnviado.usuario_id == usuario_id,
                                                       AvisoEnviado.clave == clave)) is not None

    # --- link mágico de la web (/web) ---
    @staticmethod
    def _hash_web(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def crear_token_web(self, usuario_id: int, minutos: int = 10) -> str:
        """Token aleatorio de un solo uso; en la base solo queda su hash."""
        token = secrets.token_urlsafe(32)
        with self._sesion() as s:
            s.add(TokenWeb(usuario_id=usuario_id, hash=self._hash_web(token),
                           vence=datetime.now(timezone.utc) + timedelta(minutes=minutos)))
            s.commit()
        return token

    def canjear_token_web(self, token: str) -> int | None:
        """Devuelve el usuario_id y invalida el token; None si es inválido, usado o vencido."""
        if not token:
            return None
        with self._sesion() as s:
            t = s.scalar(select(TokenWeb).where(TokenWeb.hash == self._hash_web(token)))
            if t is None or t.usado:
                return None
            vence = t.vence if t.vence.tzinfo else t.vence.replace(tzinfo=timezone.utc)
            t.usado = True  # se quema aunque esté vencido
            s.commit()
            return t.usuario_id if vence > datetime.now(timezone.utc) else None


def crear_repositorio(url: str | None = None, llave: str | None = None) -> Repositorio:
    return Repositorio(url, llave)
