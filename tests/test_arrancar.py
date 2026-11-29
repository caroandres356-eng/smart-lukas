"""Tests de scripts/arrancar.py: validación de .env con variables falsas (sin red)."""
from scripts.arrancar import cargar_dotenv, main, validar_env


def test_env_vacio_es_valido_y_avisa():
    errores, avisos = validar_env({})
    assert errores == []
    assert any("TELEGRAM_BOT_TOKEN" in a for a in avisos)


def test_mcp_sin_client_id_registra_automatico():
    """Sin BELO_OAUTH_CLIENT_ID la app debe poder arrancar: DCR en el primer /conectar."""
    errores, avisos = validar_env({"BANCO_MODO": "mcp", "PUBLIC_BASE_URL": "http://127.0.0.1:8080",
                                   "CIFRADO_LLAVE": "llave-falsa"})
    assert not any("BELO_OAUTH_CLIENT_ID" in e for e in errores)
    assert any("DCR" in a for a in avisos)


def test_mcp_con_client_id_avis_del_redirect():
    errores, avisos = validar_env({"BANCO_MODO": "mcp", "BELO_OAUTH_CLIENT_ID": "id-falso",
                                   "PUBLIC_BASE_URL": "http://127.0.0.1:8080", "CIFRADO_LLAVE": "k"})
    assert errores == []
    assert any("redirect" in a for a in avisos)


def test_mcp_exige_callback_publico_y_cifrado():
    errores, _ = validar_env({"BANCO_MODO": "mcp", "BELO_OAUTH_CLIENT_ID": "id-falso"})
    assert any("PUBLIC_BASE_URL" in e for e in errores)
    assert any("CIFRADO_LLAVE" in e for e in errores)


def test_llm_prohibido_con_datos_reales():
    errores, _ = validar_env({"BANCO_MODO": "mcp", "LLM_PROVEEDOR": "gemini", "LLM_API_KEY": "k",
                              "PUBLIC_BASE_URL": "http://127.0.0.1:8080", "CIFRADO_LLAVE": "llave"})
    assert any("LLM_PROVEEDOR" in e and "BANCO_MODO" in e for e in errores)


def test_llm_con_datos_reales_autorizado_avisa():
    errores, avisos = validar_env({"BANCO_MODO": "mcp", "LLM_PROVEEDOR": "gemini", "LLM_API_KEY": "k",
                                   "LLM_DATOS_REALES": "true", "PUBLIC_BASE_URL": "http://127.0.0.1:8080",
                                   "CIFRADO_LLAVE": "llave"})
    assert not any("LLM_PROVEEDOR" in e for e in errores)
    assert any("LLM_DATOS_REALES=true" in a for a in avisos)


def test_llm_sin_llave_y_webhook_exige_secreto_y_url():
    errores, _ = validar_env({"LLM_PROVEEDOR": "groq", "TELEGRAM_MODO": "webhook"})
    assert any("LLM_API_KEY" in e for e in errores)
    assert any("TELEGRAM_WEBHOOK_SECRETO" in e for e in errores)
    assert any("PUBLIC_BASE_URL" in e for e in errores)
    ok, _ = validar_env({"TELEGRAM_MODO": "webhook", "TELEGRAM_WEBHOOK_SECRETO": "s",
                         "PUBLIC_BASE_URL": "https://x.test"})
    assert ok == []


def test_anthropic_exige_modelo_explicito():
    errores, _ = validar_env({"LLM_PROVEEDOR": "anthropic", "LLM_API_KEY": "llave-falsa"})
    assert any("LLM_MODELO" in e for e in errores)


def test_valores_invalidos():
    errores, _ = validar_env({"BANCO_MODO": "x", "LLM_PROVEEDOR": "y"})
    assert len(errores) == 2


def test_api_developer_rechazada_a_favor_de_mcp():
    errores, _ = validar_env({"BANCO_MODO": "api"})
    assert any("exclusivamente por MCP" in e for e in errores)


def test_no_imprime_valores(capsys, monkeypatch):
    monkeypatch.setenv("BANCO_MODO", "mcp")
    monkeypatch.setenv("LLM_PROVEEDOR", "groq")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRETO-FALSO-123")
    assert main(["--validar"]) == 1
    assert "SECRETO-FALSO-123" not in capsys.readouterr().out


def test_cargar_dotenv(tmp_path):
    f = tmp_path / ".env"
    f.write_text('# c\nA=1\nB="dos"\n\nSINIGUAL\n', encoding="utf-8")
    assert cargar_dotenv(f) == {"A": "1", "B": "dos"}
    assert cargar_dotenv(tmp_path / "no") == {}
