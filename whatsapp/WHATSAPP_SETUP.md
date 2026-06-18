# WhatsApp Stock Assistant — Setup

A small FastAPI webhook that lets you text a Twilio WhatsApp number to:

- **`look at NVDA`** → get a short, Claude-written take on a ticker (with live
  Robinhood data if connected),
- **reply `YES`** → confirm the suggested action (add to watchlist by default),
- **send a chart screenshot** → get a Claude vision read of the chart.

> ⚠️ **Not financial advice.** This is an informational/educational tool. Live
> trading is **disabled by default** and gated behind several guardrails — see
> [Trading safety](#trading-safety).

---

## 1. Install Python deps

Install Python 3.10+ first if you don't have it, then:

```powershell
# Windows (PowerShell)
python -m pip install -r C:\agentic\whatsapp\requirements.txt
```

```bash
# macOS / Linux
python3 -m pip install -r whatsapp/requirements.txt
```

(Optional but recommended: create a virtualenv first — `python -m venv .venv` and activate it.)

## 2. Create a Twilio account + join the WhatsApp Sandbox

1. Make a [Twilio](https://www.twilio.com/) account.
2. Open **Messaging → Try it out → Send a WhatsApp message** (the WhatsApp Sandbox).
3. From your phone, send `join <your-sandbox-code>` to **+1 415 523 8886**.

## 3. Create your config file

Copy the example and fill it in. **Never commit the real file** — it's
git-ignored.

```powershell
# Windows
Copy-Item C:\agentic\whatsapp\whatsapp_config.example.json C:\agentic\whatsapp\whatsapp_config.json
```

```bash
# macOS / Linux
cp whatsapp/whatsapp_config.example.json whatsapp/whatsapp_config.json
```

Fill in:

| Field | Where it comes from |
|---|---|
| `twilio.account_sid`, `twilio.auth_token` | Twilio Console dashboard |
| `twilio.from_whatsapp` | The sandbox number, usually `whatsapp:+14155238886` |
| `anthropic.api_key` | [platform.claude.com](https://platform.claude.com) → API keys |
| `allowed_numbers` | Your own WhatsApp number(s), e.g. `["whatsapp:+15555550123"]` |
| `public_url` | The tunnel URL from step 5 (paste it back here) |

Every secret can instead be supplied as an environment variable
(`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `ANTHROPIC_API_KEY`,
`ROBINHOOD_USERNAME`, `ROBINHOOD_PASSWORD`, `ROBINHOOD_MFA`, `PUBLIC_URL`), which
takes precedence over the file — handy if you'd rather keep nothing on disk.

## 4. Run the webhook

```powershell
# Windows
cd C:\agentic\whatsapp; python -m uvicorn bot:app --port 8000
```

```bash
# macOS / Linux
cd whatsapp && python -m uvicorn bot:app --port 8000
```

Sanity check: open <http://localhost:8000/> — you should see
`{"status":"ok",...}`.

## 5. Expose it with a tunnel

```bash
cloudflared tunnel --url http://localhost:8000
```

Copy the `https://…` URL it prints, then:

1. Paste it into `public_url` in `whatsapp_config.json` (and **restart** uvicorn
   so it's picked up — `public_url` is needed to validate Twilio signatures).
2. In the Twilio WhatsApp Sandbox settings, set **"When a message comes in"** to
   `https://<your-tunnel>/whatsapp` (method **POST**).

## 6. Test

From WhatsApp, send:

- `look at NVDA` → you get a short take, then a prompt to reply `YES`.
- `YES` → confirms the suggested action (adds NVDA to your watchlist by default).
- Send a **chart screenshot** → you get a chart read.

---

## Robinhood (optional)

Live quotes/fundamentals and the watchlist/buy actions need Robinhood. Set in
`whatsapp_config.json`:

```json
"robinhood": { "enabled": true, "username": "you@example.com", "password": "...", "mfa_code": "" }
```

If `robin_stocks` isn't installed or login fails, the bot still works — it just
analyzes from general knowledge and reports actions as a dry-run. `robin_stocks`
APIs occasionally change between releases; everything is wrapped defensively and
failures are reported back to you rather than crashing the bot.

## Trading safety

The `YES` confirmation runs `confirm_action`:

- `"watchlist"` (**default**) — adds the ticker to your Robinhood watchlist. No
  money moves.
- `"buy"` — places a market buy, but only if **all** of these hold:
  - `trading.enabled` is `true`,
  - `trading.dry_run` is `false`,
  - the order is within `trading.max_order_usd`,
  - the symbol is in `trading.allowed_symbols`.

  With `enabled=false` or `dry_run=true` (the defaults), it just tells you what
  it *would* have done.
- `"none"` — never proposes an action; `look at X` only returns analysis.

## Security notes

- Keep `validate_twilio_signature: true` in production so only Twilio can invoke
  the webhook. It needs `public_url` and the Twilio `auth_token` set to verify.
- Keep `allowed_numbers` populated so only your phone(s) can use the bot.
- `whatsapp_config.json` and Robinhood session tokens are git-ignored — don't
  commit them.
- State (pending YES/NO actions) is in-memory and resets when you restart.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Twilio shows 403 / "invalid signature" | `public_url` must exactly match the URL configured in Twilio (the tunnel URL + `/whatsapp`); restart uvicorn after changing it. |
| Webhook 500s on every message | Usually a missing/invalid `anthropic.api_key`. Check the uvicorn logs. |
| "isn't enabled for your number" | Add your number to `allowed_numbers` (as `whatsapp:+1...`). |
| Tunnel URL changes each run | cloudflared quick tunnels are ephemeral; update `public_url` + the Twilio webhook each time, or use a named tunnel. |
