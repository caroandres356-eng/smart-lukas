"""Contrato de datos compartido por todo el equipo.

REGLAS DEL CONTRATO (nadie las rompe sin avisar):
- Solo se AGREGAN campos. Nunca se borran ni se renombran.
- El dinero SIEMPRE es Decimal (nunca float).
- Toda fecha/hora es UTC. Los datetime sin zona horaria se asumen UTC.
- Todo dato que venga de un banco o mercado dice de dónde viene (campo `fuente`).
- Los porcentajes tienen dos formatos, documentados en cada campo:
    * fracción (0.01 = 1 %): spread, tasa_anual
    * puntos porcentuales (15 = 15 %): Politica.impuestos_pct
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
import re
from typing import Annotated, Literal, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

Moneda = Literal[  # Monedas soportadas por Belo (ampliadas para cubrir respuestas reales del MCP)
    "USD", "COP",           # Fiat
    "USDT", "USDC",         # Stablecoins USD
    "COLt", "CLPt", "BOLt", "PERt",  # Fiat tokens Belo
    "BTC", "ETH",           # Cripto
]
Fuente = Literal["simulado", "belo"]

_PATRON_ACTIVO = re.compile(r"^[A-Za-z][A-Za-z0-9]{1,11}$")


def _validar_activo(valor: str) -> str:
    valor = valor.strip()
    if not _PATRON_ACTIVO.match(valor):
        raise ValueError(f"Activo inválido: {valor!r} (ej. USDC, USDT, COLt)")
    return valor


# Activo real de Belo como texto validado (USDC, USDT, COLt, ...). Respeta mayúsculas.
Activo = Annotated[str, AfterValidator(_validar_activo)]


def nuevo_id() -> str:
    """Id único corto (uuid4 en hex, 12 caracteres)."""
    return uuid.uuid4().hex[:12]


def _a_utc(valor: datetime) -> datetime:
    if valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --------------------------------------------------------------------------- banco


class Saldo(_Base):
    moneda: Moneda
    monto: Decimal
    fuente: Fuente


class Cotizacion(_Base):
    desde: Moneda
    hacia: Moneda
    tasa: Decimal = Field(gt=0, description="Tasa de mercado SIN spread (ej. TRM).")
    spread: Decimal = Field(ge=0, lt=1, description="Fracción: 0.01 = 1 %.")
    fecha: date
    fuente: Fuente


class Rendimiento(_Base):
    moneda: Moneda
    tasa_anual: Decimal = Field(ge=0, description="Fracción: 0.10 = 10 % anual.")
    fuente: Fuente


class Movimiento(_Base):
    id: str = Field(default_factory=nuevo_id)
    fecha: date
    tipo: Literal["ingreso", "conversion", "pago", "rendimiento"]
    moneda: Moneda
    monto: Decimal
    descripcion: str = ""


class Operacion(_Base):
    """Una orden que el agente quiere ejecutar en el banco.

    `id` sirve para idempotencia: ejecutar dos veces el mismo id no repite la operación.
    `monto` está expresado en la moneda `desde`.
    """

    id: str = Field(default_factory=nuevo_id)
    tipo: Literal["conversion", "pago"]
    desde: Moneda
    hacia: Optional[Moneda] = None
    monto: Decimal = Field(gt=0)
    categoria: str = Field(description='"arriendo", "internet", "ahorro", "impuestos", ...')
    fecha_programada: date
    mandato_id: Optional[str] = Field(default=None, description="Id del mandato AP2 asociado (opcional).")
    mandato_firma: Optional[str] = Field(default=None, description="Firma criptográfica del mandato (opcional).")


class Resultado(_Base):
    operacion_id: str
    ok: bool
    mensaje: str = ""
    mandato_id: Optional[str] = Field(default=None, description="Id del mandato verificado al ejecutar (opcional).")
    mandato_verificado: Optional[bool] = Field(default=None, description="Resultado de verificar el mandato AP2 (opcional).")


# --------------------------------------------------------------------------- motor


class Ruta(_Base):
    nombre: str
    descripcion: str
    operaciones: list[Operacion] = Field(default_factory=list)
    cop_final: Decimal
    valida: bool = True
    nota: str | None = None


class Veredicto(_Base):
    operacion: Operacion
    estado: Literal["auto", "requiere_aprobacion", "bloqueada"]
    motivo: str = Field(description="Siempre dice la regla y los números.")


class Propuesta(_Base):
    id: str = Field(default_factory=nuevo_id)
    ingreso: Movimiento
    rutas: list[Ruta]
    elegida: str = Field(description="Nombre de la ruta elegida.")
    veredictos: list[Veredicto] = Field(default_factory=list)
    ahorro_cop: Decimal = Field(
        description='cop_final(elegida) - cop_final("Todo hoy").'
    )

    def ruta_elegida(self) -> Ruta:
        for ruta in self.rutas:
            if ruta.nombre == self.elegida:
                return ruta
        raise ValueError(f"La ruta elegida '{self.elegida}' no está en rutas")


# --------------------------------------------------------------------------- aprobaciones


class Solicitud(_Base):
    id: str = Field(default_factory=nuevo_id)
    operacion: Operacion
    motivo: str
    creada: datetime
    vence: datetime
    estado: Literal["pendiente", "en_cola", "aprobada", "rechazada", "vencida"]
    mandato_id: Optional[str] = Field(default=None, description="Id del mandato AP2 emitido al aprobar (opcional).")

    @field_validator("creada", "vence")
    @classmethod
    def _utc(cls, valor: datetime) -> datetime:
        return _a_utc(valor)


class CambioPolitica(_Base):
    """Lo que aprende el agente cuando el usuario responde "Siempre" o "Nunca"."""

    accion: Literal["permitir_hasta", "bloquear"]
    tipo: Literal["conversion", "pago"]
    categoria: str
    monto_max_usd: Optional[Decimal] = Field(default=None, ge=0)


# --------------------------------------------------------------------------- política


class GastoFijo(_Base):
    nombre: str
    monto_cop: Decimal = Field(ge=0)
    dia: int = Field(ge=1, le=31)


class Politica(_Base):
    auto_max_usd_por_operacion: Decimal = Field(ge=0)
    auto_max_usd_por_dia: Decimal = Field(ge=0)
    impuestos_pct: Decimal = Field(ge=0, le=100, description="Puntos: 15 = 15 %.")
    colchon_usd: Decimal = Field(ge=0)
    gastos_fijos: list[GastoFijo] = Field(default_factory=list)
    vence_en_segundos: int = Field(ge=0)
    max_interrupciones_dia: int = Field(ge=0)
    reglas_aprendidas: list[CambioPolitica] = Field(default_factory=list)
    presupuesto_mensual_usd: Optional[Decimal] = Field(default=None, ge=0, description="0 o vacío = sin presupuesto.")


# --------------------------------------------------------------------------- copiloto (0.3)


class CobroEsperado(_Base):
    """Plata que se espera recibir. NUNCA cuenta como disponible (es estimado)."""

    id: str = Field(default_factory=nuevo_id)
    cliente: str
    monto: Decimal = Field(gt=0)
    activo: Activo = "USDC"
    fecha_esperada: date
    estado: Literal["esperado", "recibido", "cancelado"] = "esperado"
    origen: Literal["observado", "confirmado", "estimado"] = "estimado"


class Compromiso(_Base):
    """Pago futuro conocido (arriendo, impuestos, suscripción)."""

    id: str = Field(default_factory=nuevo_id)
    nombre: str
    monto: Decimal = Field(gt=0)
    activo: Activo = "COLt"
    fecha: date
    recurrente: bool = False
    origen: Literal["observado", "confirmado", "estimado"] = "confirmado"


class Meta(_Base):
    """Meta de ahorro definida por la persona (lo proyectado no es ahorro)."""

    id: str = Field(default_factory=nuevo_id)
    nombre: str
    objetivo: Decimal = Field(gt=0)
    activo: Activo = "USDC"
    apartado: Decimal = Field(default=Decimal("0"), ge=0)
    fecha_limite: Optional[date] = None


class ContactoBelo(_Base):
    """Contacto guardado en Belo (destinatario verificable)."""

    id: str
    nombre: str
    redes: list[str] = Field(default_factory=list)
    verificado: bool = False
    fuente: Fuente = "belo"


class RedTransferencia(_Base):
    """Red por la que se puede enviar un activo."""

    nombre: str
    activo: Activo
    comision: Decimal = Field(default=Decimal("0"), ge=0)
    fuente: Fuente = "belo"


class CotizacionBelo(_Base):
    """Cotización de swap de Belo con id y vencimiento (no se usa vencida)."""

    id: str
    activo_origen: Activo
    activo_destino: Activo
    monto_origen: Decimal = Field(gt=0)
    monto_destino: Decimal = Field(gt=0)
    vence_en: datetime
    fuente: Fuente = "belo"

    @field_validator("vence_en")
    @classmethod
    def _vence_utc(cls, v: datetime) -> datetime:
        return _a_utc(v)

    def vencida(self, ahora: Optional[datetime] = None) -> bool:
        return _a_utc(ahora or datetime.now(timezone.utc)) >= self.vence_en


class EstadoTransaccion(_Base):
    """Estado de una transacción en Belo (se consulta antes de reintentar)."""

    id: str
    estado: Literal["pendiente", "completada", "fallida", "cancelada", "desconocido"]
    activo: Optional[Activo] = None
    monto: Optional[Decimal] = None
    detalle: str = ""
    fuente: Fuente = "belo"
