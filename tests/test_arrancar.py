"""Tests de scripts/arrancar.py: validación de .env con variables falsas (sin red)."""
from scripts.arrancar import cargar_dotenv, main, validar_env


def test_env_vacio_es_valido_y_avisa():
    errores, avisos = validar_env({})
    assert errores == []
    assert any("TELEGRAM_BOT_TOKEN" in a for a in avisos)


def test_mcp_sin_client_id_falla():
    errores, _ = validar_env({"BANCO_MODO": "mcp"})
    assert any("BELO_OAUTH_CLIENT_ID" in e for e in errores)


def test_mcp_exige_callback_publico_y_cifrado():
    errores, _ = validar_env({"BANCO_MODO": "mcp", "BELO_OAUTH_CLIENT_ID": "id-falso"})
    assert any("PUBLIC_BASE_URL" in e for e in errores)
    assert any("CIFRADO_LLAVE" in e for e in errores)


def test_llm_sin_llave_y_webhook_sin_url():
    errores, _ = validar_env({"LLM_PROVEEDOR": "groq", "TELEGRAM_MODO": "webhook"})
    assert any("LLM_API_KEY" in e for e in errores)
    assert any("PUBLIC_BASE_URL" in e for e in errores)


def test_anthropic_exige_modelo_explicito():
    errores, _ = validar_env({"LLM_PROVEEDOR": "anthropic", "LLM_API_KEY": "llave-falsa"})
    assert any("LLM_MODELO" in e for e in errores)


def test_valores_invalidos():
    errores, _ = validar_env({"BANCO_MODO": "x", "LLM_PROVEEDOR": "y"})
    assert len(errores) == 2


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
