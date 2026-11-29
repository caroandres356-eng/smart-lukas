"""Tablas SQLAlchemy del almacén. Dinero guardado como texto (Decimal), nunca float."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def ahora():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Usuario(Base):
    __tablename__ = "usuarios"
    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[str] = mapped_column(String(64), unique=True)
    nombre: Mapped[str] = mapped_column(String(120), default="")
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)


class TokenBelo(Base):
    __tablename__ = "tokens_belo"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), unique=True)
    token_cifrado: Mapped[str] = mapped_column(Text)
    actualizado: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)


class ConfigApp(Base):
    """Valores cifrados de la app (no de una persona), p. ej. el cliente OAuth registrado por DCR."""
    __tablename__ = "config_app"
    clave: Mapped[str] = mapped_column(String(64), primary_key=True)
    valor_cifrado: Mapped[str] = mapped_column(Text)
    actualizado: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)


class Politica(Base):
    __tablename__ = "politicas"
    __table_args__ = (UniqueConstraint("usuario_id", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    version: Mapped[int] = mapped_column(Integer)
    contenido_json: Mapped[str] = mapped_column(Text)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)


class CobroEsperado(Base):
    __tablename__ = "cobros_esperados"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    cliente: Mapped[str] = mapped_column(String(120))
    monto: Mapped[str] = mapped_column(String(40))
    activo: Mapped[str] = mapped_column(String(16))
    fecha_esperada: Mapped[str] = mapped_column(String(10))
    estado: Mapped[str] = mapped_column(String(20), default="esperado")  # esperado|recibido|cancelado


class Compromiso(Base):
    __tablename__ = "compromisos"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    descripcion: Mapped[str] = mapped_column(String(200))
    monto: Mapped[str] = mapped_column(String(40))
    activo: Mapped[str] = mapped_column(String(16))
    fecha_limite: Mapped[str] = mapped_column(String(10))
    estado: Mapped[str] = mapped_column(String(20), default="pendiente")  # pendiente|pagado|cancelado


class Meta(Base):
    __tablename__ = "metas"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    nombre: Mapped[str] = mapped_column(String(120))
    monto_objetivo: Mapped[str] = mapped_column(String(40))
    activo: Mapped[str] = mapped_column(String(16))
    estado: Mapped[str] = mapped_column(String(20), default="activa")


class Bitacora(Base):
    __tablename__ = "bitacora"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    evento: Mapped[str] = mapped_column(String(80))
    detalle_json: Mapped[str] = mapped_column(Text, default="{}")
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)


class AvisoEnviado(Base):
    __tablename__ = "avisos_enviados"
    __table_args__ = (UniqueConstraint("usuario_id", "clave"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    clave: Mapped[str] = mapped_column(String(160))  # evita avisar dos veces lo mismo
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)


class TokenWeb(Base):
    """Link mágico `/web`: solo se guarda el hash del token; de un solo uso y con vencimiento."""
    __tablename__ = "tokens_web"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    hash: Mapped[str] = mapped_column(String(64), unique=True)
    vence: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado: Mapped[bool] = mapped_column(default=False)
