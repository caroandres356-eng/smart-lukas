"""Herramientas propias del agente: lo ÚNICO que el LLM puede invocar.

Cada herramienta tiene schema JSON, pasa por el motor (reglas, colchón, verificador) y deja registro
en la bitácora. Ninguna ejecuta dinero: `preparar_pago` y `preparar_conversion` solo PREPARAN una
propuesta que la persona debe aprobar en Belo. Nunca se exponen herramientas `belo_*`.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel

from core.modelos import CobroEsperado, Compromiso, Meta, Operacion, Politica, RedTransferencia
from motor import cambios_pendientes, cobrador, metas as motor_metas, presupuesto as motor_presupuesto, redes as motor_redes
from motor.cobrador import Deposito
from motor.decisor import evaluar
from motor.metas import Gasto, ReglaInvalida
from motor.politica import cargar_politica
from motor.reportes import DatosReporte, generar_excel, generar_word
from motor.saldo_seguro import SaldoSeguro, calcular_saldo_seguro
from motor.verificador import Destinatario, verificar_destinatario
from servidor.aprobacion import guardar_operacion

_ESTABLES = {"USD", "USDC", "USDT"}


def _directorio_reportes() -> Path:
    configurado = os.getenv("SMART_LUKAS_REPORTES_DIR")
    if configurado:
        return Path(configurado).expanduser()
    return Path.home() / ".local" / "share" / "smart-lukas" / "reportes"


def _ser(o: Any):
    if isinstance(o, BaseModel):
        return o.model_dump(mode="json")
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, date):
        return o.isoformat()
    raise TypeError(type(o))


def a_json(obj: Any) -> Any:
    """Convierte modelos/Decimal/fechas a tipos JSON puros (los montos quedan como texto)."""
    return json.loads(json.dumps(obj, default=_ser, ensure_ascii=False))


@dataclass
class Contexto:
    """Dependencias inyectadas (el agente nunca importa un adaptador concreto)."""

    repo: Any
    usuario_id: int
    banco: Any  # BancoPort (saldos, cotizacion, movimientos)
    hoy: Callable[[], date] = date.today
    tasas_usd: dict[str, Decimal] = field(default_factory=dict)  # USD por unidad de activos no estables
    redes: list[RedTransferencia] = field(default_factory=list)
    conocidos: list[Destinatario] = field(default_factory=list)
    bloqueados: list[str] = field(default_factory=list)
    dir_reportes: Path = field(default_factory=_directorio_reportes)
    depositos: Callable[[], list[Deposito]] | None = None
    fuente_datos: str = "simulado"
    direcciones: Callable[[str | None], Any] | None = None  # activo -> respuesta de direcciones de depósito


def _dec(valor: Any, campo: str) -> Decimal:
    try:
        d = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        raise ValueError(f"'{campo}' no es un número válido: {valor}") from None
    if not d.is_finite() or d <= 0:
        raise ValueError(f"'{campo}' debe ser mayor que cero.")
    return d


def _fecha(valor: Any, campo: str) -> date:
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        raise ValueError(f"'{campo}' debe tener formato AAAA-MM-DD.") from None


def _obj(props: dict, req: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": req or [], "additionalProperties": False}


_S = {"type": "string"}
_N = {"type": "string", "description": "Monto como texto, ej. '150.50'."}
_I = {"type": "integer"}

# nombre -> (descripción, schema de parámetros)
DEFINICIONES: dict[str, tuple[str, dict]] = {
    "ver_panorama": ("Resumen: saldo libre, cobros, compromisos y metas.", _obj({})),
    "ver_saldo_seguro": ("Cuánto es libre vs comprometido en el horizonte.",
                         _obj({"horizonte_dias": _I})),
    "ver_cobros": ("Cobros esperados conciliados contra depósitos.", _obj({})),
    "ver_gastos": ("Gasto promedio mensual por categoría.", _obj({"meses": _I})),
    "ver_metas": ("Metas y si se pueden cumplir sin romper colchón.", _obj({})),
    "ver_reglas": ("Reglas vigentes (topes, colchón, impuestos).", _obj({})),
    "ver_presupuesto": ("Gastado en el mes (observado) vs presupuesto mensual en USD.", _obj({})),
    "ver_bitacora": ("Últimos eventos registrados.", _obj({"limite": _I})),
    "simular_escenario": ("Saldo seguro si los cobros se atrasan o el cambio varía.",
                          _obj({"atraso_cobro_dias": _I, "variacion_cambio_pct": _N})),
    "comparar_redes": ("Red más barata para un activo.",
                       _obj({"activo": _S, "comision_maxima": _N}, ["activo"])),
    "ver_direccion_deposito": ("Dirección y red para recibir un depósito (verificar la red antes de compartirla).",
                               _obj({"activo": _S, "red": _S}, ["activo"])),
    "registrar_cobro": ("Anota un cobro esperado (estimado, no es dinero disponible).",
                        _obj({"cliente": _S, "monto": _N, "fecha_esperada": _S, "activo": _S},
                             ["cliente", "monto", "fecha_esperada"])),
    "crear_meta": ("Crea una meta de ahorro.", _obj({"nombre": _S, "objetivo": _N, "activo": _S},
                                                    ["nombre", "objetivo"])),
    "cambiar_regla": ("Propone cambiar una regla: queda pendiente hasta que la persona pulse Confirmar.",
                      _obj({"campo": _S, "valor": _S}, ["campo", "valor"])),
    "cambiar_gasto_fijo": ("Propone crear o actualizar un gasto fijo mensual (pendiente de confirmación).",
                           _obj({"nombre": _S, "monto_cop": _N, "dia": _I}, ["nombre", "monto_cop", "dia"])),
    "registrar_compromiso": ("Anota un pago futuro conocido.",
                             _obj({"nombre": _S, "monto": _N, "fecha": _S, "activo": _S},
                                  ["nombre", "monto", "fecha"])),
    "generar_reporte": ("Genera un reporte Excel o Word.",
                        _obj({"formato": {"type": "string", "enum": ["excel", "word"]}, "periodo": _S},
                             ["formato"])),
    "redactar_recordatorio": ("Texto de recordatorio para un cobro vencido o parcial.",
                              _obj({"cliente": _S}, ["cliente"])),
    "preparar_pago": ("Prepara un pago (NO lo ejecuta): verifica destinatario, colchón y límites.",
                      _obj({"destinatario": _S, "direccion": _S, "red": _S, "monto": _N,
                            "activo": _S, "categoria": _S}, ["destinatario", "direccion", "monto"])),
    "preparar_conversion": ("Prepara una conversión (NO la ejecuta) validada por las reglas.",
                            _obj({"desde": _S, "hacia": _S, "monto": _N, "categoria": _S},
                                 ["desde", "hacia", "monto"])),
}


class Herramientas:
    """Despachador: `definiciones()` para el LLM y `ejecutar(nombre, args)` que devuelve JSON puro."""

    def __init__(self, ctx: Contexto):
        self.ctx = ctx
        self.propuestas_nuevas: list[dict] = []  # cambios pendientes que el canal debe mostrar con botones
        self.operaciones_nuevas: list[dict] = []  # operaciones preparadas: el canal muestra Aprobar/Rechazar

    # ---- API pública
    def definiciones(self) -> list[dict]:
        return [{"name": n, "description": d, "parameters": p} for n, (d, p) in DEFINICIONES.items()]

    def ejecutar(self, nombre: str, argumentos: dict | None = None) -> dict:
        args = argumentos or {}
        if nombre not in DEFINICIONES:
            return {"ok": False, "error": f"No existe la herramienta '{nombre}'."}
        extra = set(args) - set(DEFINICIONES[nombre][1]["properties"])
        if extra:
            return {"ok": False, "error": f"Argumentos no permitidos: {', '.join(sorted(extra))}."}
        faltan = [r for r in DEFINICIONES[nombre][1]["required"] if r not in args]
        if faltan:
            return {"ok": False, "error": f"Faltan argumentos: {', '.join(faltan)}."}
        try:
            datos = getattr(self, f"_{nombre}")(**args)
            res = {"ok": True, **a_json(datos)}
        except (ValueError, ReglaInvalida) as e:
            res = {"ok": False, "error": str(e)}
        self.ctx.repo.registrar(f"herramienta:{nombre}",
                                {"args": a_json(args), "ok": res["ok"], "error": res.get("error")},
                                self.ctx.usuario_id)
        return res

    # ---- insumos
    def _politica(self) -> Politica:
        vig = self.ctx.repo.politica_vigente(self.ctx.usuario_id)
        return Politica.model_validate(vig[1]) if vig else cargar_politica()

    def _cobros(self) -> list[CobroEsperado]:
        return [CobroEsperado(id=str(r.id), cliente=r.cliente, monto=Decimal(r.monto), activo=r.activo,
                              fecha_esperada=date.fromisoformat(r.fecha_esperada))
                for r in self.ctx.repo.listar_cobros(self.ctx.usuario_id, "esperado")]

    def _compromisos(self) -> list[Compromiso]:
        return [Compromiso(id=str(r.id), nombre=r.descripcion, monto=Decimal(r.monto), activo=r.activo,
                           fecha=date.fromisoformat(r.fecha_limite))
                for r in self.ctx.repo.listar_compromisos(self.ctx.usuario_id, "pendiente")]

    def _metas(self) -> list[Meta]:
        return [Meta(id=str(r.id), nombre=r.nombre, objetivo=Decimal(r.monto_objetivo), activo=r.activo)
                for r in self.ctx.repo.listar_metas(self.ctx.usuario_id, "activa")]

    def _usd(self, monto: Decimal, activo: str) -> Decimal | None:
        if activo in _ESTABLES:
            return monto
        t = self.ctx.tasas_usd.get(activo)
        return None if t is None else monto * t

    def _depositos(self) -> list[Deposito]:
        if self.ctx.depositos:
            return self.ctx.depositos()
        return [Deposito(id=m.id, cliente=m.descripcion or "sin nombre", monto=m.monto, activo=m.moneda,
                         fecha=m.fecha) for m in self.ctx.banco.movimientos()
                if m.tipo == "ingreso" and m.monto > 0]

    def _saldo(self, horizonte_dias: int = 30, atraso: int = 0, variacion: Decimal = Decimal("0")) -> SaldoSeguro:
        pol = self._politica()
        saldos: dict[str, Decimal] = {}
        for s in self.ctx.banco.saldos():
            saldos[s.moneda] = saldos.get(s.moneda, Decimal("0")) + s.monto
        return calcular_saldo_seguro(
            saldos, self._compromisos(), self._cobros(), self.ctx.hoy(), horizonte_dias,
            colchon_usd=pol.colchon_usd, impuestos_pct=pol.impuestos_pct, tasas_usd=self.ctx.tasas_usd,
            atraso_cobro_dias=atraso, variacion_cambio_pct=variacion, gastos_fijos=pol.gastos_fijos)

    def _conciliaciones(self):
        return cobrador.conciliar(self._cobros(), self._depositos(), self.ctx.hoy())

    def _gastos(self) -> list[Gasto]:
        out = []
        for m in self.ctx.banco.movimientos():
            usd = self._usd(m.monto, m.moneda) if m.tipo == "pago" and m.monto > 0 else None
            if usd:
                out.append(Gasto(categoria=m.descripcion or "otros", monto_usd=usd, fecha=m.fecha,
                                 activo=m.moneda))
        return out

    # ---- lectura
    def _ver_saldo_seguro(self, horizonte_dias: int = 30):
        return {"saldo_seguro": self._saldo(int(horizonte_dias))}

    def _ver_cobros(self):
        return {"cobros": self._conciliaciones()}

    def _ver_gastos(self, meses: int = 1):
        return {"gasto_mensual_usd_por_categoria": motor_metas.gastos_por_categoria(self._gastos(), int(meses))}

    def _ver_metas(self):
        saldo = self._saldo()
        gm = motor_metas.gastos_por_categoria(self._gastos())
        return {"metas": [{"meta": m, "evaluacion": motor_metas.evaluar_meta(m, saldo, gm, self.ctx.hoy())}
                          for m in self._metas()]}

    def _ver_panorama(self):
        concs = self._conciliaciones()
        return {"saldo_seguro": self._saldo(), "cobros": concs,
                "compromisos": self._compromisos(), "metas": self._metas()}

    def _ver_reglas(self):
        return {"reglas": self._politica()}

    def _ver_presupuesto(self):
        est = motor_presupuesto.estado_presupuesto(self._politica().presupuesto_mensual_usd, self._gastos(),
                                                   self.ctx.hoy())
        return {"presupuesto": est, **({} if est.definido else {"nota": "No hay presupuesto mensual definido."})}

    def _ver_bitacora(self, limite: int = 20):
        filas = self.ctx.repo.listar_bitacora(self.ctx.usuario_id)[-max(1, int(limite)):]
        return {"eventos": [{"evento": f.evento, "detalle": json.loads(f.detalle_json)} for f in filas]}

    def _simular_escenario(self, atraso_cobro_dias: int = 0, variacion_cambio_pct: str = "0"):
        try:
            var = Decimal(str(variacion_cambio_pct))
        except InvalidOperation:
            raise ValueError("'variacion_cambio_pct' no es un número válido.") from None
        return {"escenario": "simulado (estimado)",
                "saldo_seguro": self._saldo(30, int(atraso_cobro_dias), var)}

    def _comparar_redes(self, activo: str, comision_maxima: str | None = None):
        tope = _dec(comision_maxima, "comision_maxima") if comision_maxima is not None else None
        return {"eleccion": motor_redes.elegir_red(self.ctx.redes, activo, tope)}

    def _ver_direccion_deposito(self, activo: str, red: str | None = None):
        if self.ctx.direcciones is None:
            raise ValueError("No tengo acceso a las direcciones de depósito en este momento.")
        activo = str(activo).strip().upper() if str(activo).strip().upper() != "COLT" else "COLt"
        try:
            resp = self.ctx.direcciones(activo) or {}
        except Exception:
            raise ValueError("No pude consultar la dirección de depósito. Intenta de nuevo en un momento.") from None
        dirs = [d for d in resp.get("addresses", []) if str(d.get("currency", activo)).upper() == activo.upper()]
        if red:
            dirs = [d for d in dirs if str(d.get("network", "")).upper() == red.strip().upper()]
        if not dirs:
            raise ValueError(f"No encontré dirección de depósito para {activo}" + (f" en la red {red}." if red else "."))
        return {"activo": activo, "direcciones": [{"red": d.get("network"), "direccion": d.get("address")} for d in dirs],
                "aviso": "Verifica que quien te paga use exactamente esta red antes de compartir la dirección: "
                         "un envío por otra red puede perderse."}

    # ---- escritura de datos propios (no mueve dinero)
    def _registrar_cobro(self, cliente: str, monto: str, fecha_esperada: str, activo: str = "USDC"):
        c = cobrador.registrar_cobro(cliente, _dec(monto, "monto"), _fecha(fecha_esperada, "fecha_esperada"), activo)
        id_ = self.ctx.repo.crear_cobro(self.ctx.usuario_id, c.cliente, c.monto, c.activo, c.fecha_esperada)
        return {"cobro_id": id_, "origen": "estimado", "nota": "Es un cobro esperado, no dinero disponible."}

    def _crear_meta(self, nombre: str, objetivo: str, activo: str = "USDC"):
        Meta(nombre=nombre, objetivo=_dec(objetivo, "objetivo"), activo=activo)  # valida
        return {"meta_id": self.ctx.repo.crear_meta(self.ctx.usuario_id, nombre.strip(),
                                                    _dec(objetivo, "objetivo"), activo)}

    def _registrar_compromiso(self, nombre: str, monto: str, fecha: str, activo: str = "USDC"):
        f = _fecha(fecha, "fecha")
        return {"compromiso_id": self.ctx.repo.crear_compromiso(
            self.ctx.usuario_id, nombre.strip(), _dec(monto, "monto"), activo, f)}

    def _proponer_cambio(self, tipo: str, datos: dict):
        p = cambios_pendientes.proponer(self.ctx.repo, self.ctx.usuario_id, tipo, datos)
        self.propuestas_nuevas.append(p)
        return {"estado": "pendiente_confirmacion", "propuesta_id": p["id"], "resumen": p["resumen"],
                "nota": f"NO se aplicó. La persona debe pulsar Confirmar (vence en {p['vence_en_min']} min)."}

    def _cambiar_regla(self, campo: str, valor: str):
        return self._proponer_cambio("regla", {"campo": campo, "valor": str(valor)})

    def _cambiar_gasto_fijo(self, nombre: str, monto_cop: str, dia: int):
        if not str(nombre).strip():
            raise ValueError("'nombre' no puede estar vacío.")
        monto = _dec(monto_cop, "monto_cop")
        return self._proponer_cambio("gasto_fijo", {"nombre": str(nombre).strip(), "monto_cop": str(monto),
                                                    "dia": int(dia)})

    # ---- salidas
    def _generar_reporte(self, formato: str, periodo: str = ""):
        if formato not in ("excel", "word"):
            raise ValueError("El formato debe ser 'excel' o 'word'.")
        periodo = periodo or self.ctx.hoy().strftime("%Y-%m")
        ing: dict[str, Decimal] = {}
        for d in self._depositos():
            u = self._usd(d.monto, d.activo)
            if u is not None:
                ing[d.cliente] = ing.get(d.cliente, Decimal("0")) + u
        datos = DatosReporte(periodo=periodo, ingresos_por_cliente=ing,
                             gastos_por_categoria=motor_metas.gastos_por_categoria(self._gastos()),
                             metas=self._metas(), saldo_libre_usd=self._saldo().libre_usd)
        self.ctx.dir_reportes.mkdir(parents=True, exist_ok=True)
        seguro = "".join(ch for ch in periodo if ch.isalnum() or ch in "-_") or "reporte"
        if formato == "excel":
            ruta = generar_excel(datos, self.ctx.dir_reportes / f"reporte_{seguro}.xlsx")
        else:
            ruta = generar_word(datos, self.ctx.dir_reportes / f"reporte_{seguro}.docx")
        return {"ruta": str(ruta)}

    def _redactar_recordatorio(self, cliente: str):
        clave = " ".join(cliente.lower().split())
        for c in self._conciliaciones():
            if " ".join(c.cliente.lower().split()) == clave and c.estado in ("vencido", "parcial"):
                return {"texto": cobrador.redactar_recordatorio(c), "envio": "no se envía solo"}
        raise ValueError(f"{cliente} no tiene cobros vencidos ni parciales.")

    # ---- propuestas (nunca ejecutan)
    def _evaluar_propuesta(self, op: Operacion, monto_usd: Decimal | None) -> dict:
        pol = self._politica()
        hoy = self.ctx.hoy()
        if monto_usd is None:
            return {"estado": "bloqueada", "motivo": f"No hay tasa a USD para {op.desde}; no puedo validar."}
        saldo = self._saldo()
        if not saldo.determinable:
            return {"estado": "bloqueada", "motivo": "No puedo calcular tu saldo seguro (faltan tasas)."}
        if monto_usd > saldo.libre_usd:
            return {"estado": "bloqueada",
                    "motivo": f"Dejaría tu saldo por debajo del colchón y los compromisos: "
                              f"libre {saldo.libre_usd} USD, pedido {monto_usd.quantize(Decimal('0.01'))} USD."}
        acum = Decimal("0")
        for e in self.ctx.repo.listar_bitacora(self.ctx.usuario_id, "propuesta_preparada"):
            d = json.loads(e.detalle_json)
            if d.get("fecha") == hoy.isoformat():
                acum += Decimal(d["monto_usd"])
        v = evaluar(op, pol, acum, saldo.libre_usd + pol.colchon_usd)
        # Nada se mueve solo: aunque las reglas digan "auto", la persona aprueba en Belo.
        estado = "bloqueada" if v.estado == "bloqueada" else "requiere_aprobacion"
        return {"estado": estado, "motivo": v.motivo}

    def _guardar_operacion(self, op: Operacion, resumen: str, destino: dict | None) -> None:
        guardar_operacion(self.ctx.repo, self.ctx.usuario_id, op, destino)
        self.operaciones_nuevas.append({"id": op.id, "resumen": resumen})

    def _preparar_pago(self, destinatario: str, direccion: str, monto: str, red: str = "",
                       activo: str = "USDC", categoria: str = "pago"):
        m = _dec(monto, "monto")
        ver = verificar_destinatario(Destinatario(nombre=destinatario, direccion=direccion, red=red),
                                     self.ctx.conocidos, self.ctx.bloqueados)
        if ver.resultado == "BLOQUEADO":
            return {"estado": "bloqueada", "motivo": ver.motivo, "verificacion": ver.resultado}
        op = Operacion(tipo="pago", desde=activo, monto=m, categoria=categoria, fecha_programada=self.ctx.hoy())
        usd = self._usd(m, activo)
        res = self._evaluar_propuesta(op, usd)
        if res["estado"] != "bloqueada":
            self.ctx.repo.registrar("propuesta_preparada", {"fecha": self.ctx.hoy().isoformat(),
                                    "monto_usd": str(usd)}, self.ctx.usuario_id)
        if usd is not None and res["estado"] != "bloqueada":
            est = motor_presupuesto.estado_presupuesto(self._politica().presupuesto_mensual_usd,
                                                       self._gastos(), self.ctx.hoy())
            if motor_presupuesto.excede(est, usd):
                res["aviso_presupuesto"] = (
                    f"Ojo: este pago te haría pasar tu presupuesto de {est.mes} (llevas {est.gastado_usd} de "
                    f"{est.presupuesto_usd} USD).")
        if res["estado"] != "bloqueada":
            self._guardar_operacion(op, f"Pago de {m} {activo} a {destinatario}",
                                    {"tipo": "transfer", "direccion": direccion, "tipo_direccion": None})
        return {**res, "verificacion": ver.resultado, "aviso_destinatario": ver.motivo,
                "operacion": op, "ejecutada": False,
                "siguiente_paso": "La persona debe aprobarla en Belo."}

    def _preparar_conversion(self, desde: str, hacia: str, monto: str, categoria: str = "conversion"):
        if desde == hacia:
            raise ValueError("'desde' y 'hacia' deben ser distintos.")
        m = _dec(monto, "monto")
        op = Operacion(tipo="conversion", desde=desde, hacia=hacia, monto=m, categoria=categoria,
                       fecha_programada=self.ctx.hoy())
        res = self._evaluar_propuesta(op, self._usd(m, desde))
        if res["estado"] != "bloqueada":
            self.ctx.repo.registrar("propuesta_preparada", {"fecha": self.ctx.hoy().isoformat(),
                                    "monto_usd": str(self._usd(m, desde))}, self.ctx.usuario_id)
        if res["estado"] != "bloqueada":
            self._guardar_operacion(op, f"Conversión de {m} {desde} a {hacia}", None)
        return {**res, "operacion": op, "ejecutada": False,
                "siguiente_paso": "La persona debe aprobarla en Belo."}
