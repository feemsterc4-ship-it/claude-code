from config import Config


def test_defaults_when_empty():
    cfg = Config({})
    assert cfg.model == "claude-opus-4-8"
    assert cfg.confirm_action == "watchlist"
    assert cfg.trading_enabled is False
    assert cfg.trading_dry_run is True
    assert cfg.validate_signature is True
    assert cfg.allowed_numbers == []


def test_parses_and_normalizes():
    cfg = Config(
        {
            "twilio": {"account_sid": "AC1", "auth_token": "tok", "from_whatsapp": "whatsapp:+1"},
            "anthropic": {"api_key": "sk-ant-x", "model": "claude-opus-4-8"},
            "allowed_numbers": ["whatsapp:+1 (555) 555-0123"],
            "public_url": "https://example.com/",
            "trading": {"enabled": True, "dry_run": False, "max_order_usd": 25, "allowed_symbols": ["nvda"]},
        }
    )
    assert cfg.twilio_account_sid == "AC1"
    assert cfg.allowed_numbers == ["15555550123"]
    assert cfg.public_url == "https://example.com"  # trailing slash stripped
    assert cfg.max_order_usd == 25
    assert cfg.allowed_symbols == ["NVDA"]  # upper-cased


def test_env_override(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-env")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "env-token")
    cfg = Config({"anthropic": {"api_key": "sk-ant-file"}, "twilio": {"auth_token": "file-token"}})
    assert cfg.anthropic_api_key == "sk-ant-env"
    assert cfg.twilio_auth_token == "env-token"
