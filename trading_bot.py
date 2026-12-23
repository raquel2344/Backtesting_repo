"""
PinkPaper trading bot: EMA 8/21 crossover on AMD and QQQ, Alpaca PAPER account only.

  python3 trading_bot.py             check the signals and send any orders
  python3 trading_bot.py --dry-run   show what it would do and send nothing

Rule: hold a symbol while its 8 day EMA is above its 21 day EMA, and hold nothing
in it otherwise. Because the bot compares that rule with what the account really
holds, a day it didn't run is caught up on the next run.

Keys: PINKPAPER_ALPACA_KEY and PINKPAPER_ALPACA_SECRET (environment variables),
or ALPACA_API_KEY and ALPACA_SECRET_KEY in config.py.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# ============ CONFIGURATION ============
SYMBOLS = ["AMD", "QQQ"]
EMA_FAST = 8
EMA_SLOW = 21
POSITION_SIZE_PCT = 0.10  # 10% of the account per symbol

# EMAs need a long run-up. With a short one, the starting day still affects the
# result, and yesterday's values change from one run to the next.
HISTORY_DAYS = 400
MIN_BARS = 200

LOG_FILE = Path(os.environ.get("PINKPAPER_LOG_DIR", ".")) / "trading_log.txt"
# =======================================

TRADE_URL = "https://paper-api.alpaca.markets"  # the paper address, on purpose not configurable
DATA_URL = "https://data.alpaca.markets"
NEW_YORK = ZoneInfo("America/New_York")
CHICAGO = ZoneInfo("America/Chicago")


class BotError(Exception):
    """Something is wrong, so the bot should not trade on this."""


class DuplicateOrder(BotError):
    """This exact order was already sent."""


def log_message(message, dry_run=False):
    """Print a line and, on a real run, add it to the log file."""
    entry = f"[{datetime.now(CHICAGO):%Y-%m-%d %H:%M:%S}] {message}"
    print(entry)
    if not dry_run:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(entry + "\n")


def load_keys():
    key = os.environ.get("PINKPAPER_ALPACA_KEY")
    secret = os.environ.get("PINKPAPER_ALPACA_SECRET")
    if key and secret:
        return key, secret
    try:
        import config
    except ImportError:
        raise BotError("No keys: set PINKPAPER_ALPACA_KEY and PINKPAPER_ALPACA_SECRET.") from None
    return config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY


def api(base, path, method="GET", body=None, **query):
    """Call Alpaca. Connection problems and server errors are retried."""
    key, secret = load_keys()
    url = base + path + ("?" + urllib.parse.urlencode(query) if query else "")
    data = json.dumps(body).encode() if body else None
    headers = {
        "APCA-API-KEY-ID": key,
        "APCA-API-SECRET-KEY": secret,
        "Content-Type": "application/json",
    }
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as e:
            text = e.read()[:300].decode(errors="replace")
            if "client_order_id must be unique" in text:
                raise DuplicateOrder(text) from None
            problem = f"{method} {path} failed: {e.code} {text}"
            if e.code != 429 and e.code < 500:
                raise BotError(problem) from None
        except OSError as e:
            problem = f"{method} {path} failed: {e}"
        if attempt < 3:
            time.sleep(2 ** (attempt + 1))
    raise BotError(problem)


def last_finished_session(now):
    """Date of the latest market day that has already closed (handles holidays and early closes)."""
    today = now.astimezone(NEW_YORK).date()
    days = api(TRADE_URL, "/v2/calendar", start=today - timedelta(days=10), end=today)
    finished = [
        d["date"]
        for d in days
        if datetime.strptime(f"{d['date']} {d['close']}", "%Y-%m-%d %H:%M").replace(tzinfo=NEW_YORK) <= now
    ]
    if not finished:
        raise BotError("Alpaca's calendar shows no finished market day in the last 10 days.")
    return date.fromisoformat(max(finished))


def get_closes(symbol, session, now):
    """Split-adjusted daily closes up to and including the given market day."""
    query = {
        "timeframe": "1Day",
        "adjustment": "split",
        "limit": 1000,
        "start": session - timedelta(days=HISTORY_DAYS),
        # Alpaca's free data plan refuses the most recent 15 minutes.
        "end": (now - timedelta(minutes=16)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    bars = api(DATA_URL, f"/v2/stocks/{symbol}/bars", **query).get("bars") or []
    closes = {}
    for bar in bars:
        day = datetime.fromisoformat(bar["t"].replace("Z", "+00:00")).astimezone(NEW_YORK).date()
        if day <= session:  # leaves out today's unfinished bar while the market is open
            closes[day] = float(bar["c"])
    if session not in closes:
        raise BotError(f"{symbol} has no price for {session} yet.")
    if len(closes) < MIN_BARS:
        raise BotError(f"{symbol} has only {len(closes)} days of prices, and the averages need {MIN_BARS}.")
    return [closes[day] for day in sorted(closes)]


def ema(closes, span):
    alpha = 2 / (span + 1)
    value = closes[0]
    for close in closes[1:]:
        value = alpha * close + (1 - alpha) * value
    return value


def decide(closes, held_qty, equity):
    """Return ('buy' | 'sell' | None, shares, fast EMA, slow EMA)."""
    fast, slow = ema(closes, EMA_FAST), ema(closes, EMA_SLOW)
    if fast > slow and held_qty == 0:
        shares = int(equity * POSITION_SIZE_PCT / closes[-1])
        return ("buy" if shares else None), shares, fast, slow
    if fast < slow and held_qty > 0:
        return "sell", held_qty, fast, slow
    return None, 0, fast, slow


def send_order(symbol, side, qty, session):
    """Send a market order. The ID is fixed per symbol, side and day, so it can't be sent twice."""
    return api(
        TRADE_URL,
        "/v2/orders",
        "POST",
        {
            "symbol": symbol,
            "qty": str(qty),
            "side": side,
            "type": "market",
            "time_in_force": "day",
            "client_order_id": f"pinkpaper-{symbol}-{side}-{session}",
        },
    )


def run_bot(dry_run=False, now=None):
    """Check every symbol once. Returns False if anything went wrong."""
    now = now or datetime.now(timezone.utc)

    def log(message):
        log_message(message, dry_run)

    log("PinkPaper bot started" + (" (dry run)" if dry_run else ""))
    try:
        session = last_finished_session(now)
        equity = float(api(TRADE_URL, "/v2/account")["equity"])
        positions = {p["symbol"]: float(p["qty"]) for p in api(TRADE_URL, "/v2/positions")}
        pending = {o["symbol"] for o in api(TRADE_URL, "/v2/orders", status="open", limit=500)}
    except BotError as e:
        log(f"ERROR, nothing was traded: {e}")
        return False
    log(f"Account ${equity:,.2f}, using closing prices for {session}")

    ok = True
    for symbol in SYMBOLS:
        try:
            closes = get_closes(symbol, session, now)
            held = positions.get(symbol, 0)
            side, qty, fast, slow = decide(closes, held, equity)
            qty = int(qty) if qty == int(qty) else qty
            status = (
                f"{symbol}: close ${closes[-1]:.2f}, EMA {EMA_FAST} ${fast:.2f}, "
                f"EMA {EMA_SLOW} ${slow:.2f}, holding {held:g}"
            )
            if side is None:
                log(f"{status}. No change.")
            elif symbol in pending:
                log(f"{status}. Would {side} {qty}, but an order is already waiting.")
            elif dry_run:
                log(f"{status}. Would {side} {qty}.")
            else:
                order = send_order(symbol, side, qty, session)
                log(f"{status}. ORDER SENT: {side} {qty}, ID {order['id']}")
        except DuplicateOrder:
            log(f"{symbol}: this order was already sent for {session}, so it wasn't sent again.")
        except BotError as e:
            log(f"{symbol}: ERROR, not traded: {e}")
            ok = False
    log("PinkPaper bot finished" + ("" if ok else " with errors"))
    return ok


if __name__ == "__main__":
    if set(sys.argv[1:]) - {"--dry-run"}:
        sys.exit("Usage: python3 trading_bot.py [--dry-run]")
    sys.exit(0 if run_bot(dry_run="--dry-run" in sys.argv) else 1)
