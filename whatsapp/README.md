# WhatsApp Stock Assistant

Text a Twilio WhatsApp number to get Claude-written takes on tickers and chart
screenshots, with optional live Robinhood data.

```
WhatsApp ──Twilio webhook──▶ bot.py (FastAPI) ──▶ Claude (analysis + vision)
                                   │
                                   └──▶ Robinhood (optional: quotes, watchlist, guarded buy)
```

## Quick start

```bash
pip install -r requirements.txt
cp whatsapp_config.example.json whatsapp_config.json   # then fill it in
python -m uvicorn bot:app --port 8000
```

Full walkthrough (Twilio sandbox, tunnel, Twilio webhook config):
[WHATSAPP_SETUP.md](WHATSAPP_SETUP.md).

## Commands

| Send | Effect |
|---|---|
| `look at NVDA` / `NVDA` | Short Claude take on the ticker (+ live data if connected) |
| `YES` | Confirm the suggested action (watchlist add by default) |
| `NO` | Cancel the pending action |
| _a chart screenshot_ | Claude vision read of the chart |
| `help` | Usage |

## Layout

| File | Purpose |
|---|---|
| `bot.py` | FastAPI app + Twilio webhook (`bot:app`) |
| `commands.py` | Pure message parsing (unit-tested, no heavy deps) |
| `config.py` | Loads `whatsapp_config.json` + env overrides |
| `claude_client.py` | Claude analysis (text) + chart reads (vision) |
| `market.py` | Robinhood quotes + watchlist/buy actions (guarded) |
| `state.py` | In-memory pending-action store |
| `tests/` | `pytest` unit tests for parsing + config |

## Model

Uses `claude-opus-4-8` by default (configurable via `anthropic.model`).

## Disclaimer

Informational/educational only — **not financial advice**. Live trading is
disabled by default and guarded by a dry-run flag, a notional cap, and a symbol
allowlist. See [WHATSAPP_SETUP.md → Trading safety](WHATSAPP_SETUP.md#trading-safety).
