"""Cliente LLM agnóstico con llamadas a herramientas (Gemini, Groq, DeepSeek, Anthropic, ninguno).

Mensajes internos (dicts):
- ``{"role": "user", "content": str}``
- ``{"role": "assistant", "content": str, "llamadas": [LlamadaHerramienta, ...]}``
- ``{"role": "tool", "id": str, "nombre": str, "content": str}``

El LLM solo elige herramientas propias (``agente/herramientas.py``); nunca ``belo_*``.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Protocol

import httpx

TIMEOUT_DEFECTO = 30.0

PROVEEDORES_OPENAI = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-3.8-flash"),
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-120b"),
    "deepseek": ("https://api.deepseek.com/v1", "deepseek-chat"),
}
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"

# Comandos fijos del modo `ninguno`: comando -> herramienta (sin argumentos).
COMANDOS_FIJOS = {
    "/panorama": "ver_panorama",
    "/saldo": "ver_saldo_seguro",
    "/cobros": "ver_cobros",
    "/gastos": "ver_gastos",
    "/metas": "ver_metas",
    "/reglas": "ver_reglas",
    "/bitacora": "ver_bitacora",
}


class ErrorLLM(Exception):
    """Fallo del proveedor (red, timeout, respuesta inválida o sin configurar)."""


@dataclass
class LlamadaHerramienta:
    id: str
    nombre: str
    argumentos: dict = field(default_factory=dict)


@dataclass
class RespuestaLLM:
    texto: str = ""
    llamadas: list[LlamadaHerramienta] = field(default_factory=list)


class ClienteLLM(Protocol):
    def responder(self, system: str, mensajes: list[dict], herramientas: list[dict]) -> RespuestaLLM: ...


class ClienteNinguno:
    """Sin IA: responde con comandos fijos (``/saldo``, ``/cobros``...) y ayuda en cualquier otro caso."""

    def responder(self, system: str, mensajes: list[dict], herramientas: list[dict]) -> RespuestaLLM:
        ultimo = mensajes[-1] if mensajes else {"role": "user", "content": ""}
        if ultimo["role"] == "tool":
            return RespuestaLLM(texto=ultimo["content"])
        comando = str(ultimo.get("content", "")).strip().split()[0:1]
        herramienta = COMANDOS_FIJOS.get(comando[0].lower()) if comando else None
        if herramienta:
            return RespuestaLLM(llamadas=[LlamadaHerramienta("fijo-1", herramienta, {})])
        return RespuestaLLM(texto="Por ahora entiendo estos comandos: " + ", ".join(COMANDOS_FIJOS) + ".")


class ClienteOpenAI:
    """Chat Completions compatible con OpenAI (Gemini, Groq, DeepSeek)."""

    def __init__(self, base_url: str, modelo: str, api_key: str, timeout: float = TIMEOUT_DEFECTO,
                 transport: httpx.BaseTransport | None = None) -> None:
        self.base_url, self.modelo, self.api_key = base_url.rstrip("/"), modelo, api_key
        self.timeout, self._transport = timeout, transport

    def responder(self, system: str, mensajes: list[dict], herramientas: list[dict]) -> RespuestaLLM:
        msgs: list[dict] = [{"role": "system", "content": system}]
        for m in mensajes:
            if m["role"] == "assistant" and m.get("llamadas"):
                msgs.append({"role": "assistant", "content": m.get("content") or None, "tool_calls": [
                    {"id": c.id, "type": "function",
                     "function": {"name": c.nombre, "arguments": json.dumps(c.argumentos)}}
                    for c in m["llamadas"]]})
            elif m["role"] == "tool":
                msgs.append({"role": "tool", "tool_call_id": m["id"], "content": m["content"]})
            else:
                msgs.append({"role": m["role"], "content": m["content"]})
        cuerpo: dict = {"model": self.modelo, "messages": msgs, "temperature": 0}
        if herramientas:
            cuerpo["tools"] = [{"type": "function", "function": h} for h in herramientas]
        datos = _post(f"{self.base_url}/chat/completions", {"Authorization": f"Bearer {self.api_key}"},
                      cuerpo, self.timeout, self._transport)
        try:
            msg = datos["choices"][0]["message"]
            llamadas = [LlamadaHerramienta(c["id"], c["function"]["name"],
                                           json.loads(c["function"].get("arguments") or "{}"))
                        for c in msg.get("tool_calls") or []]
            return RespuestaLLM(texto=msg.get("content") or "", llamadas=llamadas)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as e:
            raise ErrorLLM(f"Respuesta inválida del proveedor: {e}") from e


class ClienteAnthropic:
    """API de mensajes de Anthropic con ``tool_use``."""

    def __init__(self, modelo: str, api_key: str, timeout: float = TIMEOUT_DEFECTO,
                 url: str = ANTHROPIC_URL, transport: httpx.BaseTransport | None = None) -> None:
        self.modelo, self.api_key, self.timeout, self.url = modelo, api_key, timeout, url
        self._transport = transport

    def responder(self, system: str, mensajes: list[dict], herramientas: list[dict]) -> RespuestaLLM:
        msgs: list[dict] = []
        for m in mensajes:
            if m["role"] == "assistant":
                bloques: list[dict] = [{"type": "text", "text": m["content"]}] if m.get("content") else []
                bloques += [{"type": "tool_use", "id": c.id, "name": c.nombre, "input": c.argumentos}
                            for c in m.get("llamadas") or []]
                msgs.append({"role": "assistant", "content": bloques})
            elif m["role"] == "tool":
                bloque = {"type": "tool_result", "tool_use_id": m["id"], "content": m["content"]}
                if msgs and msgs[-1]["role"] == "user" and isinstance(msgs[-1]["content"], list):
                    msgs[-1]["content"].append(bloque)
                else:
                    msgs.append({"role": "user", "content": [bloque]})
            else:
                msgs.append({"role": "user", "content": m["content"]})
        cuerpo: dict = {"model": self.modelo, "max_tokens": 1024, "system": system, "messages": msgs}
        if herramientas:
            cuerpo["tools"] = [{"name": h["name"], "description": h["description"],
                                "input_schema": h["parameters"]} for h in herramientas]
        datos = _post(self.url, {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                      cuerpo, self.timeout, self._transport)
        try:
            bloques = datos["content"]
            texto = "".join(b["text"] for b in bloques if b["type"] == "text")
            llamadas = [LlamadaHerramienta(b["id"], b["name"], b.get("input") or {})
                        for b in bloques if b["type"] == "tool_use"]
            return RespuestaLLM(texto=texto, llamadas=llamadas)
        except (KeyError, TypeError) as e:
            raise ErrorLLM(f"Respuesta inválida de Anthropic: {e}") from e


def _post(url: str, headers: dict, cuerpo: dict, timeout: float, transport) -> dict:
    try:
        with httpx.Client(transport=transport, timeout=timeout) as c:
            r = c.post(url, headers=headers, json=cuerpo)
            r.raise_for_status()
            return r.json()
    except httpx.TimeoutException as e:
        raise ErrorLLM("El proveedor de IA tardó demasiado (timeout).") from e
    except httpx.HTTPStatusError as e:
        # Código y motivo del proveedor (p. ej. modelo inexistente, llave inválida, cuota): nunca la llave.
        motivo = ""
        try:
            err = e.response.json()
            err = err[0] if isinstance(err, list) and err else err
            motivo = str((err.get("error") or {}).get("message", ""))[:200] if isinstance(err, dict) else ""
        except ValueError:
            motivo = e.response.text[:200]
        raise ErrorLLM(f"El proveedor de IA respondió {e.response.status_code}: {motivo}") from e
    except (httpx.HTTPError, ValueError) as e:
        raise ErrorLLM(f"Error llamando al proveedor de IA: {type(e).__name__}") from e


def datos_reales_autorizados(env: dict) -> bool:
    """True solo si ``LLM_DATOS_REALES`` está explícitamente en true/1/si."""
    return (env.get("LLM_DATOS_REALES") or "").strip().lower() in ("true", "1", "si", "sí")


def crear_cliente_seguro(env: dict | None = None, transport: httpx.BaseTransport | None = None) -> ClienteLLM:
    """Como ``crear_cliente``, pero si la configuración de IA no es válida arranca sin IA en vez de caerse.

    Lo usan los puntos de entrada (servidor y arranque): un error de configuración del LLM no debe tumbar
    ``/salud``, el OAuth ni los comandos del bot.
    """
    try:
        return crear_cliente(env, transport=transport)
    except ErrorLLM as e:
        logging.getLogger(__name__).warning("IA desactivada (el bot sigue con comandos): %s", e)
        return ClienteNinguno()


def crear_cliente(env: dict | None = None, transport: httpx.BaseTransport | None = None) -> ClienteLLM:
    """Elige el cliente según ``LLM_PROVEEDOR``. Sin proveedor o sin llave → ``ClienteNinguno``.

    Con ``BANCO_MODO`` real (``api``/``mcp``) se rehúsa (fail-closed) salvo que la persona lo autorice
    explícitamente con ``LLM_DATOS_REALES=true``: en ese caso los resultados de las herramientas (saldos,
    movimientos) sí llegan al proveedor de IA. Con un plan gratuito el proveedor puede usarlos para
    entrenar; para usuarios reales usar un plan que no entrene con los datos.
    """
    e = os.environ if env is None else env
    proveedor = (e.get("LLM_PROVEEDOR") or "ninguno").strip().lower()
    llave = (e.get("LLM_API_KEY") or "").strip()
    modelo = (e.get("LLM_MODELO") or "").strip()
    modo_banco = (e.get("BANCO_MODO") or "simulado").strip().lower()
    if proveedor != "ninguno" and modo_banco in ("api", "mcp") and not datos_reales_autorizados(e):
        raise ErrorLLM(
            "LLM_PROVEEDOR no puede usarse con BANCO_MODO=api|mcp sin LLM_DATOS_REALES=true: por defecto "
            "no se envían datos reales de Belo al modelo. Usa BANCO_MODO=simulado, LLM_PROVEEDOR=ninguno "
            "o autoriza explícitamente con LLM_DATOS_REALES=true."
        )
    if proveedor == "ninguno" or not llave:
        return ClienteNinguno()
    if proveedor in PROVEEDORES_OPENAI:
        url, modelo_def = PROVEEDORES_OPENAI[proveedor]
        return ClienteOpenAI(url, modelo or modelo_def, llave, transport=transport)
    if proveedor == "anthropic":
        if not modelo:
            raise ErrorLLM("Falta LLM_MODELO para Anthropic; configura un modelo habilitado en tu cuenta.")
        return ClienteAnthropic(modelo, llave, transport=transport)
    raise ErrorLLM(f"LLM_PROVEEDOR desconocido: {proveedor}")
