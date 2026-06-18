"""Claude wrapper for ticker analysis (text) and chart-screenshot reads (vision).

Uses the official Anthropic SDK. The SDK client is created lazily so the module
can be imported (and unit-tested) without an API key present.
"""
from __future__ import annotations

import base64
import logging

log = logging.getLogger("whatsapp-bot.claude")

# Replies are sent over WhatsApp, so keep them short, skimmable, and final-answer
# only. (With thinking off, Opus 4.8 can otherwise narrate its reasoning into the
# visible response — the explicit "final answer only" instruction prevents that.)
_SYSTEM_ANALYSIS = (
    "You are a concise stock-market assistant replying over WhatsApp. "
    "Given a ticker and (optionally) live quote/fundamental data, write a short, "
    "skimmable take: the current read, 2-3 notable factors, and what to watch next. "
    "Rules: under 1100 characters; short lines, at most a few bullet points; no "
    "markdown headings; respond with the final answer only (no preamble like 'Here is'); "
    "be balanced, never hype. You cannot place trades and you are not a licensed advisor. "
    "End with exactly one line: 'Not financial advice.'"
)

_SYSTEM_CHART = (
    "You are a concise technical-analysis assistant replying over WhatsApp. The user "
    "sent a screenshot of a price chart. Describe only what you can actually see: "
    "instrument and timeframe if shown, the trend, notable support/resistance levels, "
    "chart patterns, and any visible indicators. If something is unreadable, say so "
    "rather than guessing. Under 1100 characters, short lines, final answer only. "
    "End with exactly one line: 'Not financial advice.'"
)

_SYSTEM_CHAT = (
    "You are a concise, friendly markets assistant replying over WhatsApp. Answer the "
    "user's question directly in under 1000 characters, short lines, final answer only. "
    "If the question seeks personalized investment advice, give general educational "
    "information instead. End with exactly one line: 'Not financial advice.'"
)


def _first_text(resp) -> str:
    parts = [b.text for b in resp.content if getattr(b, "type", None) == "text"]
    text = "\n".join(p for p in parts if p).strip()
    return text or "(no response)"


class ClaudeClient:
    def __init__(self, cfg):
        self.cfg = cfg
        self._client = None

    @property
    def client(self):
        if self._client is None:
            import anthropic

            if self.cfg.anthropic_api_key:
                self._client = anthropic.Anthropic(api_key=self.cfg.anthropic_api_key)
            else:
                # Falls back to ANTHROPIC_API_KEY in the environment.
                self._client = anthropic.Anthropic()
        return self._client

    def analyze_ticker(self, symbol: str, market_summary: str | None) -> str:
        if market_summary:
            user = f"Ticker: {symbol}\nLive data:\n{market_summary}\n\nGive your short take."
        else:
            user = (
                f"Ticker: {symbol}\nNo live market data is available right now. Analyze from "
                "general knowledge and note that live data was unavailable.\n\nGive your short take."
            )
        resp = self.client.messages.create(
            model=self.cfg.model,
            max_tokens=1024,
            system=_SYSTEM_ANALYSIS,
            messages=[{"role": "user", "content": user}],
        )
        return _first_text(resp)

    def analyze_chart(self, image_bytes: bytes, media_type: str, caption: str | None) -> str:
        b64 = base64.standard_b64encode(image_bytes).decode("utf-8")
        content = [
            {
                "type": "image",
                "source": {"type": "base64", "media_type": media_type, "data": b64},
            },
            {"type": "text", "text": caption.strip() if caption and caption.strip() else "Read this chart."},
        ]
        resp = self.client.messages.create(
            model=self.cfg.model,
            max_tokens=1024,
            system=_SYSTEM_CHART,
            messages=[{"role": "user", "content": content}],
        )
        return _first_text(resp)

    def chat(self, message: str) -> str:
        resp = self.client.messages.create(
            model=self.cfg.model,
            max_tokens=1024,
            system=_SYSTEM_CHAT,
            messages=[{"role": "user", "content": message or "Hello"}],
        )
        return _first_text(resp)
