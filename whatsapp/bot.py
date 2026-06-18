"""WhatsApp <-> Claude stock assistant (Twilio webhook).

Run locally:
    python -m uvicorn bot:app --port 8000

Then expose port 8000 with a tunnel (e.g. cloudflared) and point your Twilio
WhatsApp Sandbox's "when a message comes in" webhook at  https://<tunnel>/whatsapp

See WHATSAPP_SETUP.md for the full walkthrough.
"""
from __future__ import annotations

import logging
import time

import httpx
from fastapi import FastAPI, Request, Response
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

from claude_client import ClaudeClient
from commands import normalize_number, parse_command, supported_media_type, truncate
from config import Config
from market import MarketData
from state import PendingAction, PendingStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("whatsapp-bot")

cfg = Config.load()
claude = ClaudeClient(cfg)
market = MarketData(cfg)
pending = PendingStore(ttl=900)

app = FastAPI(title="WhatsApp Stock Assistant")

HELP_TEXT = (
    "📈 Stock assistant\n"
    "• 'look at NVDA' — a quick take on a ticker\n"
    "• 'NVDA' — same thing, shorthand\n"
    "• Reply YES to confirm the suggested action, or NO to cancel\n"
    "• Send a chart screenshot for a chart read\n"
    "• 'help' — this message\n\n"
    "Not financial advice."
)

# WhatsApp message bodies cap around 1600 chars; leave headroom.
_MAX_REPLY = 1500


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
@app.get("/")
def health():
    return {"status": "ok", "service": "whatsapp-stock-assistant"}


@app.post("/whatsapp")
async def whatsapp_webhook(request: Request):
    form = await request.form()
    params = {key: str(value) for key, value in form.items()}

    if cfg.validate_signature and not _signature_ok(request, params):
        log.warning("Rejected request with invalid Twilio signature")
        return Response(content="invalid signature", status_code=403, media_type="text/plain")

    sender = params.get("From", "")
    if cfg.allowed_numbers and normalize_number(sender) not in cfg.allowed_numbers:
        log.info("Ignoring message from non-allowlisted number")
        return _twiml("Sorry — this assistant isn't enabled for your number.")

    try:
        num_media = int(params.get("NumMedia", "0") or 0)
    except ValueError:
        num_media = 0

    try:
        if num_media > 0:
            reply = _handle_media(params)
        else:
            reply = _handle_text(sender, params.get("Body", ""))
    except Exception:
        log.exception("Error while handling message")
        reply = "Sorry, something went wrong handling that. Please try again."

    return _twiml(reply)


# --------------------------------------------------------------------------- #
# Handlers
# --------------------------------------------------------------------------- #
def _handle_text(sender: str, body: str) -> str:
    cmd = parse_command(body)

    if cmd.intent == "help":
        return HELP_TEXT

    if cmd.intent == "analyze":
        summary = market.quote_summary(cmd.symbol)
        analysis = claude.analyze_ticker(cmd.symbol, summary)
        if cfg.confirm_action != "none":
            pending.set(sender, PendingAction(kind=cfg.confirm_action, symbol=cmd.symbol, created_at=time.time()))
            analysis = analysis.rstrip() + "\n\n" + _confirm_prompt(cmd.symbol)
        return analysis

    if cmd.intent == "confirm":
        action = pending.pop(sender)
        if not action:
            return "Nothing pending to confirm. Send e.g. 'look at NVDA' first."
        return _execute_action(action)

    if cmd.intent == "cancel":
        pending.clear(sender)
        return "Okay — cancelled."

    # Free-form question.
    return claude.chat(truncate(cmd.text, 500))


def _handle_media(params: dict) -> str:
    url = params.get("MediaUrl0")
    if not url:
        return "I didn't receive an image — please resend the screenshot."

    media_type = supported_media_type(params.get("MediaContentType0"))
    if not media_type:
        raw = params.get("MediaContentType0", "unknown")
        return f"That image type ({raw}) isn't supported. Please send a PNG or JPEG."

    image_bytes = _download_media(url)
    if image_bytes is None:
        return "I couldn't download that image from Twilio. Check the Twilio credentials and try again."

    return claude.analyze_chart(image_bytes, media_type, params.get("Body", ""))


def _execute_action(action: PendingAction) -> str:
    if action.kind == "watchlist":
        return market.add_to_watchlist(action.symbol)
    if action.kind == "buy":
        return market.place_buy(action.symbol)
    return "Done."


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _confirm_prompt(symbol: str) -> str:
    if cfg.confirm_action == "watchlist":
        return f"Reply YES to add {symbol} to your watchlist, or send a chart screenshot for a chart read."
    if cfg.confirm_action == "buy":
        mode = "dry-run" if (cfg.trading_dry_run or not cfg.trading_enabled) else "LIVE"
        return (
            f"Reply YES to place a {mode} market BUY of ${cfg.max_order_usd:.0f} {symbol}, "
            "or send a chart screenshot for a chart read."
        )
    return "Send a chart screenshot for a chart read."


def _signature_ok(request: Request, params: dict) -> bool:
    token = cfg.twilio_auth_token
    if not token:
        log.warning("validate_twilio_signature is on but no Twilio auth_token configured; skipping validation")
        return True
    if not cfg.public_url:
        log.warning(
            "validate_twilio_signature is on but no public_url configured; skipping validation. "
            "Set public_url for production."
        )
        return True
    validator = RequestValidator(token)
    signature = request.headers.get("X-Twilio-Signature", "")
    url = cfg.public_url + request.url.path
    return validator.validate(url, params, signature)


def _download_media(url: str) -> bytes | None:
    auth = None
    if cfg.twilio_account_sid and cfg.twilio_auth_token:
        auth = (cfg.twilio_account_sid, cfg.twilio_auth_token)
    try:
        resp = httpx.get(url, auth=auth, follow_redirects=True, timeout=30)
        resp.raise_for_status()
        return resp.content
    except Exception:
        log.exception("Failed to download media from %s", url)
        return None


def _twiml(message: str) -> Response:
    resp = MessagingResponse()
    resp.message(truncate(message, _MAX_REPLY))
    return Response(content=str(resp), media_type="application/xml")
