"""North Pier Steady Equities: a low-exposure momentum bot for predicted.gg.

Design goal: the race ranks by MPPM(gamma=10), which punishes variance far
more than it rewards raw return. So this bot keeps gross exposure tiny
(at most ~5% of equity across four liquid US names), only holds names whose
5-day and 20-day momentum agree, sizes shorts at half of longs, trades only
inside the regular NYSE session, and flattens everything on request before
the deadline. A small steady gain beats a coin-flip lottery ticket here.

Runs on the entrant's own machine (never in the grading sandbox):
    CT_API_KEY=... RACE_COMMIT8=<8 hex> LIVE=1 python3 bot.py
Without LIVE=1 it prints the orders it would place and sends nothing.
Set CLOSE_ALL=1 to target a flat book (deadline wind-down).
No secrets are stored in this repository; the key comes from the env.
Revision note: requests carry a browser-like User-Agent because the
predicted.gg edge rejects the default urllib agent with HTTP 403.
"""

import csv
import io
import json
import os
import sys
import urllib.request
from datetime import datetime, time
from zoneinfo import ZoneInfo

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
ASSET_CLASS = "stock"
TIME_IN_FORCE = "day"
SYMBOLS = ["SPY", "AAPL", "NVDA", "MSFT"]
MAX_FRAC_PER_SYMBOL = 0.012          # 1.2% of equity long, 0.6% short
MIN_ORDER_USD = 200.0
LONG_THRESHOLD = 0.003               # +0.3% blended momentum to go long
SHORT_THRESHOLD = -0.006             # -0.6% blended momentum to short


def http_json(url, api_key=None, payload=None):
    headers = {"accept": "application/json", "user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"}
    data = None
    if api_key:
        headers["authorization"] = f"Bearer {api_key}"
    if payload is not None:
        headers["content-type"] = "application/json"
        data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers=headers,
                                 method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def daily_closes(symbol):
    """Public Stooq daily bars: predicted.gg serves no quotes of its own."""
    url = f"https://stooq.com/q/d/l/?s={symbol.lower()}.us&i=d"
    req = urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read().decode("utf-8", "replace")
    closes = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            closes.append(float(row["Close"]))
        except (KeyError, TypeError, ValueError):
            continue
    return closes


def momentum_signal(closes):
    """Blend 5-day and 20-day returns; require both to point the same way."""
    if len(closes) < 21:
        return 0.0
    r5 = closes[-1] / closes[-6] - 1.0
    r20 = closes[-1] / closes[-21] - 1.0
    if r5 * r20 <= 0:
        return 0.0
    return 0.5 * r5 + 0.5 * r20


def target_fraction(signal, close_all):
    if close_all:
        return 0.0
    if signal > LONG_THRESHOLD:
        return MAX_FRAC_PER_SYMBOL
    if signal < SHORT_THRESHOLD:
        return -MAX_FRAC_PER_SYMBOL / 2.0
    return 0.0


def market_open():
    now = datetime.now(ZoneInfo("America/New_York"))
    return now.weekday() < 5 and time(9, 30) <= now.time() < time(16, 0)


def next_seq(api_key, commit8):
    """Continue the mf1.<commit8>.<n> counter from orders already accepted,
    so a restarted bot never reuses a client_order_id."""
    doc = http_json(f"{API}/v1/orders?limit=500", api_key)
    seq = 0
    prefix = f"mf1.{commit8}."
    for order in doc.get("items", []):
        cid = str(order.get("client_order_id", ""))
        if cid.startswith(prefix):
            try:
                seq = max(seq, int(cid[len(prefix):]))
            except ValueError:
                pass
    return seq


def main():
    api_key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    live = os.environ.get("LIVE") == "1"
    close_all = os.environ.get("CLOSE_ALL") == "1"
    if not api_key or len(commit8) != 8:
        sys.exit("set CT_API_KEY and RACE_COMMIT8 (first 8 hex of the submitted commit)")
    if live and not market_open():
        sys.exit("NYSE regular session is closed; not placing stock orders")

    account = http_json(f"{API}/v1/account", api_key)
    equity = float(account["equity"])
    positions = {p["symbol"]: float(p["qty"])
                 for p in http_json(f"{API}/v1/positions", api_key).get("items", [])}
    seq = next_seq(api_key, commit8)
    print(f"equity={equity:.2f} positions={positions} next_seq={seq + 1} live={live}")

    for symbol in SYMBOLS:
        closes = daily_closes(symbol)
        if not closes:
            print(f"{symbol}: no price history, skipping")
            continue
        price = closes[-1]
        signal = momentum_signal(closes)
        target_usd = equity * target_fraction(signal, close_all)
        current_usd = positions.get(symbol, 0.0) * price
        delta = target_usd - current_usd
        print(f"{symbol}: price={price:.2f} signal={signal:+.4f} "
              f"target=${target_usd:.0f} current=${current_usd:.0f} delta=${delta:.0f}")
        if abs(delta) < MIN_ORDER_USD:
            continue
        seq += 1
        order = {
            "client_order_id": f"mf1.{commit8}.{seq}",
            "symbol": symbol,
            "asset_class": ASSET_CLASS,
            "side": "buy" if delta > 0 else "sell",
            "type": "market",
            "notional": f"{abs(delta):.2f}",
            "time_in_force": TIME_IN_FORCE,
        }
        if not live:
            print("  dry-run:", order)
            continue
        accepted = http_json(f"{API}/v1/orders", api_key, order)
        print("  placed:", order["client_order_id"],
              accepted.get("order", {}).get("status"),
              accepted.get("receipt", {}).get("order_id"))


if __name__ == "__main__":
    main()
