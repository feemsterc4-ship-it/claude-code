"""Pure message-parsing helpers — no third-party imports.

Kept dependency-free so the parsing logic is trivially unit-testable without
needing FastAPI / Twilio / the Anthropic SDK installed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class Command:
    """A parsed inbound WhatsApp message.

    intent is one of: ``analyze`` | ``confirm`` | ``cancel`` | ``help`` | ``chat``
    """

    intent: str
    symbol: Optional[str] = None
    text: str = ""


_CONFIRM = {"yes", "y", "yep", "yeah", "confirm", "ok", "okay", "do it", "go"}
_CANCEL = {"no", "n", "cancel", "stop", "nope", "nah"}
_HELP = {"help", "?", "hi", "hello", "hey", "start", "menu"}

# "look at NVDA", "analyze AAPL", "check $TSLA", "quote MSFT", "watch AMD"
_ANALYZE_RE = re.compile(r"^(?:look at|analy[sz]e|check|quote|watch)\s+\$?([A-Za-z]{1,5})\b", re.I)
# Bare ticker, optionally $-prefixed and ?-suffixed: "NVDA", "$TSLA", "AAPL?"
_TICKER_RE = re.compile(r"^\$?([A-Za-z]{1,5})\??$")


def parse_command(body: str) -> Command:
    """Classify an inbound message body into a :class:`Command`."""
    text = (body or "").strip()
    low = text.lower()

    if low in _CONFIRM:
        return Command("confirm")
    if low in _CANCEL:
        return Command("cancel")
    if low in _HELP:
        return Command("help")

    m = _ANALYZE_RE.match(text)
    if m:
        return Command("analyze", symbol=m.group(1).upper())

    m = _TICKER_RE.match(text)
    if m:
        return Command("analyze", symbol=m.group(1).upper())

    return Command("chat", text=text)


_SUPPORTED_IMAGE = {"image/jpeg", "image/png", "image/gif", "image/webp"}


def supported_media_type(ctype: Optional[str]) -> Optional[str]:
    """Normalize a Twilio media content-type to one Claude vision accepts.

    Returns the canonical media type, or ``None`` if unsupported.
    """
    if not ctype:
        return None
    c = ctype.split(";")[0].strip().lower()
    if c == "image/jpg":
        c = "image/jpeg"
    return c if c in _SUPPORTED_IMAGE else None


def normalize_number(num: Optional[str]) -> str:
    """Reduce a phone number (or ``whatsapp:+1...``) to bare digits for comparison."""
    if not num:
        return ""
    n = num.strip()
    if n.lower().startswith("whatsapp:"):
        n = n[len("whatsapp:"):]
    return re.sub(r"\D", "", n)


def truncate(text: str, limit: int) -> str:
    """Truncate to ``limit`` characters, appending an ellipsis when cut."""
    text = text or ""
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip() + "…"
