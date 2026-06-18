"""Robinhood market data + actions (via robin_stocks).

Everything degrades gracefully: if robin_stocks isn't installed or Robinhood
isn't configured, quote lookups return None and actions report a safe dry-run.

Trading guardrails (place_buy):
  * disabled by default (trading.enabled = false)
  * dry-run by default (trading.dry_run = true) — reports what it *would* do
  * notional cap (trading.max_order_usd)
  * symbol allowlist (trading.allowed_symbols)
All four must be satisfied before a real order is ever submitted.
"""
from __future__ import annotations

import logging

log = logging.getLogger("whatsapp-bot.market")


def _f(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class MarketData:
    def __init__(self, cfg):
        self.cfg = cfg
        self._rh = None
        self._logged_in = False

    def _login(self) -> bool:
        if self._logged_in:
            return True
        if not self.cfg.robinhood_enabled:
            return False
        try:
            import robin_stocks.robinhood as rh
        except Exception:
            log.warning("robin_stocks not installed; live data/trading disabled (pip install robin_stocks)")
            return False
        if not self.cfg.robinhood_username or not self.cfg.robinhood_password:
            log.warning("Robinhood enabled but username/password not configured")
            return False
        try:
            rh.login(
                self.cfg.robinhood_username,
                self.cfg.robinhood_password,
                mfa_code=(self.cfg.robinhood_mfa or None),
                store_session=True,
            )
            self._rh = rh
            self._logged_in = True
            log.info("Logged in to Robinhood")
            return True
        except Exception:
            log.exception("Robinhood login failed")
            return False

    def quote_summary(self, symbol: str) -> str | None:
        if not self._login():
            return None
        rh = self._rh
        try:
            quote = (rh.stocks.get_quotes(symbol) or [None])[0]
            fund = (rh.stocks.get_fundamentals(symbol) or [None])[0]
            if not quote:
                return None
            last = _f(quote.get("last_trade_price"))
            prev = _f(quote.get("previous_close"))
            lines = [f"Symbol: {symbol}"]
            if last is not None:
                lines.append(f"Last: ${last:,.2f}")
            if last is not None and prev:
                change = last - prev
                pct = (change / prev * 100) if prev else 0.0
                lines.append(f"Day change: {change:+.2f} ({pct:+.2f}%)")
            if fund:
                pe = _f(fund.get("pe_ratio"))
                if pe is not None:
                    lines.append(f"P/E: {pe:.1f}")
                cap = _f(fund.get("market_cap"))
                if cap is not None:
                    lines.append(f"Mkt cap: ${cap / 1e9:,.1f}B")
                hi = _f(fund.get("high_52_weeks"))
                lo = _f(fund.get("low_52_weeks"))
                if hi is not None and lo is not None:
                    lines.append(f"52wk range: ${lo:,.2f}-${hi:,.2f}")
                vol = _f(fund.get("volume"))
                avg = _f(fund.get("average_volume"))
                if vol is not None and avg:
                    lines.append(f"Volume: {vol / 1e6:,.1f}M (avg {avg / 1e6:,.1f}M)")
            return "\n".join(lines)
        except Exception:
            log.exception("Failed to fetch quote for %s", symbol)
            return None

    def add_to_watchlist(self, symbol: str) -> str:
        sym = symbol.upper()
        if not self._login():
            return (
                f"[not connected] Would add {sym} to your watchlist. "
                "Connect Robinhood in the config to do it for real."
            )
        try:
            self._rh.account.post_symbols_to_watchlist(sym, self.cfg.watchlist_name)
            return f"Added {sym} to your '{self.cfg.watchlist_name}' watchlist."
        except Exception as exc:
            log.exception("Watchlist add failed")
            return f"Couldn't add {sym} to the watchlist: {exc}"

    def place_buy(self, symbol: str) -> str:
        sym = symbol.upper()
        if self.cfg.allowed_symbols and sym not in self.cfg.allowed_symbols:
            return f"{sym} isn't in allowed_symbols - refusing to trade for safety."
        amount = self.cfg.max_order_usd
        if not self.cfg.trading_enabled or self.cfg.trading_dry_run:
            state = "disabled" if not self.cfg.trading_enabled else "in dry-run"
            return (
                f"[dry-run] Would place a market BUY of ${amount:.2f} {sym}. "
                f"Trading is {state} - set trading.enabled=true and trading.dry_run=false "
                "to trade for real. (Not financial advice.)"
            )
        if not self._login():
            return "Robinhood isn't connected - can't place the order."
        try:
            res = self._rh.orders.order_buy_fractional_by_price(sym, amount, timeInForce="gfd")
            order_id = (res or {}).get("id", "?")
            return f"Placed market BUY of ${amount:.2f} {sym}. Order id: {order_id}. (Not financial advice.)"
        except Exception as exc:
            log.exception("Order failed")
            return f"Order failed: {exc}"
