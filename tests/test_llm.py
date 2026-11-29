"""Tests del cliente LLM agnóstico (sin red: httpx.MockTransport)."""

import json

import httpx
import pytest

from agente.llm import (ClienteAnthropic, ClienteNinguno, ClienteOpenAI, ErrorLLM, LlamadaHerramienta,
                        crear_cliente)

HERR = [{"name": "ver_saldo_seguro", "description": "Saldo", "parameters": {"type": "object", "properties": {}}}]


def _transporte(respuesta: dict, capturas: list):
    def h(req: httpx.Request):
        capturas.append((str(req.url), dict(req.headers), json.loads(req.content)))
        return httpx.Response(200, json=respuesta)
    return httpx.MockTransport(h)


def test_ninguno_comando_y_ayuda():
    c = ClienteNinguno()
    r = c.responder("s", [{"role": "user", "content": "/saldo"}], HERR)
    assert r.llamadas[0].nombre == "ver_saldo_seguro"
    r = c.responder("s", [{"role": "user", "content": "/saldo"},
                          {"role": "tool", "id": "fijo-1", "nombre": "x", "content": "{\"ok\": true}"}], HERR)
    assert r.texto == "{\"ok\": true}" and not r.llamadas
    assert "/saldo" in c.responder("s", [{"role": "user", "content": "hola"}], HERR).texto


def test_openai_compatible_llamada_herramienta():
    cap: list = []
    resp = {"choices": [{"message": {"content": None, "tool_calls": [
        {"id": "c1", "function": {"name": "ver_saldo_seguro", "arguments": "{}"}}]}}]}
    c = ClienteOpenAI("https://x.test/v1", "m", "k", transport=_transporte(resp, cap))
    r = c.responder("sys", [{"role": "user", "content": "hola"}], HERR)
    assert r.llamadas == [LlamadaHerramienta("c1", "ver_saldo_seguro", {})]
    url, headers, cuerpo = cap[0]
    assert url == "https://x.test/v1/chat/completions" and headers["authorization"] == "Bearer k"
    assert cuerpo["tools"][0]["function"]["name"] == "ver_saldo_seguro"


def test_openai_historial_con_resultado_de_herramienta():
    cap: list = []
    c = ClienteOpenAI("https://x.test/v1", "m", "k",
                      transport=_transporte({"choices": [{"message": {"content": "listo"}}]}, cap))
    msgs = [{"role": "user", "content": "q"},
            {"role": "assistant", "content": "", "llamadas": [LlamadaHerramienta("c1", "ver_saldo_seguro", {})]},
            {"role": "tool", "id": "c1", "nombre": "ver_saldo_seguro", "content": "{}"}]
    assert c.responder("s", msgs, HERR).texto == "listo"
    enviados = cap[0][2]["messages"]
    assert enviados[2]["tool_calls"][0]["id"] == "c1" and enviados[3]["tool_call_id"] == "c1"


def test_anthropic_tool_use_y_resultado():
    cap: list = []
    resp = {"content": [{"type": "text", "text": "voy"},
                        {"type": "tool_use", "id": "t1", "name": "ver_saldo_seguro", "input": {}}]}
    c = ClienteAnthropic("m", "k", transport=_transporte(resp, cap))
    r = c.responder("sys", [{"role": "user", "content": "hola"},
                            {"role": "assistant", "content": "", "llamadas": [LlamadaHerramienta("t0", "ver_saldo_seguro", {})]},
                            {"role": "tool", "id": "t0", "nombre": "ver_saldo_seguro", "content": "{}"}], HERR)
    assert r.texto == "voy" and r.llamadas[0].id == "t1"
    _, headers, cuerpo = cap[0]
    assert headers["x-api-key"] == "k" and cuerpo["system"] == "sys"
    assert cuerpo["tools"][0]["input_schema"] == HERR[0]["parameters"]
    assert cuerpo["messages"][-1]["content"][0]["type"] == "tool_result"


def test_timeout_y_error_http_son_errorllm():
    def h(req):
        raise httpx.ReadTimeout("x")
    c = ClienteOpenAI("https://x.test", "m", "k", transport=httpx.MockTransport(h))
    with pytest.raises(ErrorLLM, match="timeout"):
        c.responder("s", [{"role": "user", "content": "a"}], [])
    c2 = ClienteOpenAI("https://x.test", "m", "k", transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(ErrorLLM):
        c2.responder("s", [{"role": "user", "content": "a"}], [])
    c3 = ClienteOpenAI("https://x.test", "m", "k", transport=httpx.MockTransport(lambda r: httpx.Response(200, json={})))
    with pytest.raises(ErrorLLM):
        c3.responder("s", [{"role": "user", "content": "a"}], [])


def test_crear_cliente_por_proveedor():
    assert isinstance(crear_cliente({}), ClienteNinguno)
    assert isinstance(crear_cliente({"LLM_PROVEEDOR": "groq"}), ClienteNinguno)  # sin llave
    for p in ("gemini", "groq", "deepseek"):
        assert isinstance(crear_cliente({"LLM_PROVEEDOR": p, "LLM_API_KEY": "k"}), ClienteOpenAI)
    with pytest.raises(ErrorLLM, match="LLM_MODELO"):
        crear_cliente({"LLM_PROVEEDOR": "anthropic", "LLM_API_KEY": "k"})
    assert isinstance(crear_cliente(
        {"LLM_PROVEEDOR": "anthropic", "LLM_API_KEY": "k", "LLM_MODELO": "modelo-falso"}
    ), ClienteAnthropic)
    with pytest.raises(ErrorLLM):
        crear_cliente({"LLM_PROVEEDOR": "otro", "LLM_API_KEY": "k"})


def test_crear_cliente_rechaza_datos_reales():
    """El LLM no puede activarse con BANCO_MODO real: no se envían saldos al modelo."""
    with pytest.raises(ErrorLLM, match="BANCO_MODO"):
        crear_cliente({"LLM_PROVEEDOR": "gemini", "LLM_API_KEY": "k", "BANCO_MODO": "mcp"})
    with pytest.raises(ErrorLLM, match="BANCO_MODO"):
        crear_cliente({"LLM_PROVEEDOR": "deepseek", "LLM_API_KEY": "k", "BANCO_MODO": "api"})
    # En simulado/fakes sí arranca (los datos no son reales).
    assert isinstance(crear_cliente({"LLM_PROVEEDOR": "gemini", "LLM_API_KEY": "k"}), ClienteOpenAI)


@pytest.mark.parametrize("valor", ["false", "0", "", "no", "verdadero"])
def test_datos_reales_solo_con_autorizacion_explicita(valor):
    with pytest.raises(ErrorLLM, match="LLM_DATOS_REALES"):
        crear_cliente({"LLM_PROVEEDOR": "gemini", "LLM_API_KEY": "k", "BANCO_MODO": "mcp",
                       "LLM_DATOS_REALES": valor})


@pytest.mark.parametrize("valor", ["true", "TRUE", "1", "si", "sí"])
def test_datos_reales_autorizados_crea_cliente(valor):
    env = {"LLM_PROVEEDOR": "gemini", "LLM_API_KEY": "k", "BANCO_MODO": "mcp", "LLM_DATOS_REALES": valor}
    assert isinstance(crear_cliente(env), ClienteOpenAI)


def test_crear_cliente_seguro_no_se_cae(caplog):
    from agente.llm import crear_cliente_seguro

    env = {"LLM_PROVEEDOR": "gemini", "LLM_API_KEY": "secreta-123", "BANCO_MODO": "mcp"}
    assert isinstance(crear_cliente_seguro(env), ClienteNinguno)  # sin autorización: sin IA, sin caerse
    assert "IA desactivada" in caplog.text and "secreta-123" not in caplog.text
    assert isinstance(crear_cliente_seguro(dict(env, LLM_DATOS_REALES="true")), ClienteOpenAI)


def test_error_http_del_proveedor_dice_codigo_y_motivo_sin_llave():
    import httpx

    def manejar(req):
        return httpx.Response(404, json={"error": {"message": "models/gemini-x is not found"}})

    cli = crear_cliente({"LLM_PROVEEDOR": "gemini", "LLM_API_KEY": "llave-secreta"},
                        transport=httpx.MockTransport(manejar))
    with pytest.raises(ErrorLLM) as e:
        cli.responder("sistema", [{"role": "user", "content": "hola"}], [])
    assert "404" in str(e.value) and "not found" in str(e.value) and "llave-secreta" not in str(e.value)
