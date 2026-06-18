"""Configuration loader.

Reads ``whatsapp_config.json`` (next to this file by default, or the path in the
``WHATSAPP_CONFIG`` env var). Every secret can also be supplied via an environment
variable, which takes precedence over the file — handy for deployments where you
don't want secrets on disk.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from commands import normalize_number

log = logging.getLogger("whatsapp-bot.config")

DEFAULT_PATH = Path(__file__).with_name("whatsapp_config.json")


class Config:
    def __init__(self, data: dict | None = None):
        data = data or {}

        twilio = data.get("twilio", {})
        self.twilio_account_sid = os.environ.get("TWILIO_ACCOUNT_SID", twilio.get("account_sid", ""))
        self.twilio_auth_token = os.environ.get("TWILIO_AUTH_TOKEN", twilio.get("auth_token", ""))
        self.twilio_from = twilio.get("from_whatsapp", "whatsapp:+14155238886")

        anthropic = data.get("anthropic", {})
        # The SDK reads ANTHROPIC_API_KEY automatically; prefer env, fall back to file.
        self.anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY") or anthropic.get("api_key") or None
        self.model = anthropic.get("model", "claude-opus-4-8")

        rh = data.get("robinhood", {})
        self.robinhood_enabled = bool(rh.get("enabled", False))
        self.robinhood_username = os.environ.get("ROBINHOOD_USERNAME", rh.get("username", ""))
        self.robinhood_password = os.environ.get("ROBINHOOD_PASSWORD", rh.get("password", ""))
        self.robinhood_mfa = os.environ.get("ROBINHOOD_MFA", rh.get("mfa_code", ""))

        self.allowed_numbers = [normalize_number(n) for n in data.get("allowed_numbers", []) if n]
        self.public_url = (os.environ.get("PUBLIC_URL") or data.get("public_url", "") or "").rstrip("/")

        # What the user confirms with "YES" after a "look at X": watchlist | buy | none
        self.confirm_action = (data.get("confirm_action", "watchlist") or "none").lower()
        self.watchlist_name = data.get("watchlist_name", "Default")

        trading = data.get("trading", {})
        self.trading_enabled = bool(trading.get("enabled", False))
        self.trading_dry_run = bool(trading.get("dry_run", True))
        self.max_order_usd = float(trading.get("max_order_usd", 50))
        self.allowed_symbols = [s.upper() for s in trading.get("allowed_symbols", [])]

        self.validate_signature = bool(data.get("validate_twilio_signature", True))

    @classmethod
    def load(cls, path: str | os.PathLike | None = None) -> "Config":
        p = Path(path) if path else Path(os.environ.get("WHATSAPP_CONFIG", DEFAULT_PATH))
        if p.exists():
            try:
                return cls(json.loads(p.read_text()))
            except Exception:
                log.exception("Failed to parse %s; falling back to env/defaults", p)
                return cls({})
        log.warning("Config file %s not found; using environment variables / defaults", p)
        return cls({})
