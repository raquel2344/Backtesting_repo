import unittest

import pandas as pd

from run_comparison import compare
from strategies.ema_crossover import calculate_signals, run_backtest


def prices(closes):
    index = pd.date_range("2024-01-01", periods=len(closes), freq="D")
    return pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes},
                        index=index, dtype=float)


# Falls long enough to pass the warmup, rises to 130, then falls again
CLOSES = [130 - i for i in range(30)] + [100 + 2 * i for i in range(16)] + [130 - 3 * i for i in range(20)]


class BacktestTests(unittest.TestCase):
    def test_profit_is_in_dollars_for_the_shares_held(self):
        results = run_backtest(calculate_signals(prices(CLOSES)), initial_capital=100000)
        self.assertEqual(results["total_trades"], 1)
        trade = results["trades"][0]
        self.assertEqual(trade["shares"], int(10000 / trade["entry_price"]))
        expected = (trade["exit_price"] - trade["entry_price"]) * trade["shares"]
        self.assertAlmostEqual(results["total_pnl"], expected)
        self.assertAlmostEqual(results["final_capital"], 100000 + expected)

    def test_no_trade_during_warmup(self):
        df = calculate_signals(prices([100 + i for i in range(21)]))
        self.assertFalse(df["crossover"].any())
        self.assertEqual(run_backtest(df)["total_trades"], 0)

    def test_comparison_fills_at_the_open_after_the_signal(self):
        df = prices(CLOSES)
        signals = calculate_signals(df)
        day = signals.index[(signals["signal"] == 1) & (signals["signal"].shift(1) == -1)][0]
        after = df.index[df.index.get_loc(day) + 1]
        df.loc[after, "open"] = df.loc[after, "close"] / 1.10  # 10% gain from open to close
        curves, entries, _ = compare(df, df.index[0], cost=0)
        self.assertEqual(entries, 1)
        self.assertAlmostEqual(curves["EMA 8/21"].loc[day], 1)
        self.assertAlmostEqual(curves["EMA 8/21"].loc[after], 1.10)


if __name__ == "__main__":
    unittest.main()
