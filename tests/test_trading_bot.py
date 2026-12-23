"""Run with: python3 -m unittest discover tests"""

import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import trading_bot as bot

RISING = [100 + i for i in range(260)]
FALLING = [400 - i for i in range(260)]


class FakeAlpaca:
    """Stands in for Alpaca: market days are weekdays, closing at 16:00 New York time."""

    def __init__(self, closes, positions=None, pending=(), last_day=date(2026, 12, 22)):
        self.closes, self.positions, self.pending = closes, positions or {}, list(pending)
        self.last_day, self.orders = last_day, []

    def __call__(self, base, path, method="GET", body=None, **query):
        if method == "POST":
            if any(o["client_order_id"] == body["client_order_id"] for o in self.orders):
                raise bot.DuplicateOrder("client_order_id must be unique")
            self.orders.append(body)
            return {"id": "test"}
        if path == "/v2/calendar":
            days = [query["start"] + timedelta(i) for i in range((query["end"] - query["start"]).days + 1)]
            return [{"date": str(d), "close": "16:00"} for d in days if d.weekday() < 5]
        if path == "/v2/account":
            return {"equity": "100000"}
        if path == "/v2/positions":
            return [{"symbol": s, "qty": str(q)} for s, q in self.positions.items()]
        if path == "/v2/orders":
            return [{"symbol": s} for s in self.pending]
        closes, days, day = self.closes[path.split("/")[3]], [], self.last_day
        while len(days) < len(closes):
            if day.weekday() < 5:
                days.append(day)
            day -= timedelta(1)
        return {"bars": [{"t": f"{d}T05:00:00Z", "c": c} for d, c in zip(reversed(days), closes)]}


class BotTest(unittest.TestCase):
    def run_bot(self, fake, dry_run=False, at="2026-12-22T15:47:00-06:00"):
        with mock.patch.object(bot, "api", fake), mock.patch.object(bot, "log_message") as log:
            self.ok = bot.run_bot(dry_run, datetime.fromisoformat(at))
            self.log = "\n".join(c.args[0] for c in log.call_args_list)
        return [(o["symbol"], o["side"], o["qty"]) for o in fake.orders]

    def test_buys_when_fast_is_above_and_nothing_is_held(self):
        fake = FakeAlpaca({"AMD": RISING, "QQQ": FALLING})
        self.assertEqual(self.run_bot(fake), [("AMD", "buy", "27")])  # 10,000 / 359

    def test_sells_everything_when_fast_is_below(self):
        fake = FakeAlpaca({"AMD": FALLING, "QQQ": RISING}, {"AMD": 19, "QQQ": 15})
        self.assertEqual(self.run_bot(fake), [("AMD", "sell", "19")])

    def test_does_nothing_when_holdings_already_match(self):
        fake = FakeAlpaca({"AMD": RISING, "QQQ": FALLING}, {"AMD": 19})
        self.assertEqual(self.run_bot(fake), [])

    def test_skips_a_symbol_with_an_order_waiting(self):
        fake = FakeAlpaca({"AMD": RISING, "QQQ": FALLING}, pending=["AMD"])
        self.assertEqual(self.run_bot(fake), [])

    def test_running_twice_sends_one_order(self):
        fake = FakeAlpaca({"AMD": RISING, "QQQ": FALLING})
        self.run_bot(fake)
        self.assertEqual(len(self.run_bot(fake)), 1)
        self.assertTrue(self.ok)

    def test_dry_run_sends_nothing(self):
        fake = FakeAlpaca({"AMD": RISING, "QQQ": RISING})
        self.assertEqual(self.run_bot(fake, dry_run=True), [])
        self.assertIn("Would buy", self.log)

    def test_ignores_the_unfinished_bar_while_the_market_is_open(self):
        fake = FakeAlpaca({"AMD": RISING + [1], "QQQ": FALLING}, last_day=date(2026, 12, 23))
        self.assertEqual(self.run_bot(fake, at="2026-12-23T10:00:00-06:00"), [("AMD", "buy", "27")])

    def test_missing_or_short_prices_mean_no_trade(self):
        stale = FakeAlpaca({"AMD": RISING, "QQQ": RISING}, last_day=date(2026, 12, 21))
        self.assertEqual(self.run_bot(stale), [])
        self.assertFalse(self.ok)
        short = FakeAlpaca({"AMD": RISING[:50], "QQQ": RISING[:50]})
        self.assertEqual(self.run_bot(short), [])
        self.assertFalse(self.ok)

    def test_yesterdays_averages_do_not_depend_on_the_start_day(self):
        prices = [200 + 40 * ((i * 7919) % 101) / 101 for i in range(280)]
        self.assertAlmostEqual(bot.ema(prices, 21), bot.ema(prices[1:], 21), places=6)


if __name__ == "__main__":
    unittest.main()
