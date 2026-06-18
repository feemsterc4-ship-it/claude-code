from commands import (
    parse_command,
    supported_media_type,
    normalize_number,
    truncate,
)


def test_analyze_phrasings():
    for body in ["look at NVDA", "analyze nvda", "check $NVDA", "quote NVDA", "watch nvda"]:
        cmd = parse_command(body)
        assert cmd.intent == "analyze"
        assert cmd.symbol == "NVDA"


def test_bare_ticker():
    assert parse_command("NVDA").symbol == "NVDA"
    assert parse_command("$tsla").symbol == "TSLA"
    assert parse_command("AAPL?").symbol == "AAPL"


def test_confirm_cancel_help():
    assert parse_command("YES").intent == "confirm"
    assert parse_command("ok").intent == "confirm"
    assert parse_command("no").intent == "cancel"
    assert parse_command("cancel").intent == "cancel"
    assert parse_command("help").intent == "help"
    assert parse_command("hi").intent == "help"


def test_chat_fallback():
    cmd = parse_command("what's going on with the market today")
    assert cmd.intent == "chat"
    assert "market" in cmd.text


def test_supported_media_type():
    assert supported_media_type("image/jpeg") == "image/jpeg"
    assert supported_media_type("image/jpg") == "image/jpeg"
    assert supported_media_type("image/png") == "image/png"
    assert supported_media_type("image/jpeg; charset=utf-8") == "image/jpeg"
    assert supported_media_type("application/pdf") is None
    assert supported_media_type(None) is None


def test_normalize_number():
    assert normalize_number("whatsapp:+1 (555) 555-0123") == "15555550123"
    assert normalize_number("+15555550123") == "15555550123"
    assert normalize_number("") == ""


def test_truncate():
    assert truncate("hello", 10) == "hello"
    out = truncate("x" * 100, 10)
    assert len(out) == 10
    assert out.endswith("…")
