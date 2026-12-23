"""
Compare the EMA 8/21 crossover with buying and holding the same stock.

Uses free daily prices from Yahoo Finance, so it needs no API keys.
Signals come from the close and trades fill at the next day's open. Prices are
adjusted for splits and dividends. Each run is fully invested while the 8 day
EMA is above the 21 day EMA and in cash (earning nothing) the rest of the time.

HOW TO RUN:
  python3 run_comparison.py --start 2016-01-01 --end 2026-01-01
"""

import argparse
import json
import urllib.request
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import LogLocator

from strategies.ema_crossover import calculate_signals

COST_PER_TRADE = 0.0005  # 0.05% of the trade value on each buy or sell
WARMUP_DAYS = 400        # calendar days of history before the start date


def fetch_daily(symbol, start, end):
    """Daily open and close from Yahoo, adjusted for splits and dividends."""
    first = int((start - pd.Timedelta(days=WARMUP_DAYS)).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
           f"?period1={first}&period2={int(end.timestamp())}&interval=1d")
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    adjusted = result["indicators"]["adjclose"][0]["adjclose"]
    df = pd.DataFrame({"open": quote["open"], "close": quote["close"], "adj": adjusted},
                      index=pd.to_datetime(result["timestamp"], unit="s").normalize())
    df = df.dropna()
    df["open"] *= df["adj"] / df["close"]
    df["close"] = df["adj"]
    return df[["open", "close"]]


def compare(df, start, cost=COST_PER_TRADE):
    """Return daily growth of $1 for the strategy and for buy and hold."""
    df = calculate_signals(df)
    # Yesterday's signal decides today's position, traded at today's open
    held = (df["signal"].shift(1) == 1).astype(int)
    held_before = held.shift(1).fillna(0)
    overnight = df["open"] / df["close"].shift(1) - 1
    intraday = df["close"] / df["open"] - 1
    trades = held.diff().abs().fillna(0)
    daily = (1 + held_before * overnight) * (1 + held * intraday) * (1 - trades * cost) - 1

    in_range = df.index >= start
    curves = pd.DataFrame({
        "EMA 8/21": (1 + daily[in_range]).cumprod(),
        "Buy and hold": (1 + df["close"].pct_change()[in_range]).cumprod(),
    })
    entries = int((held.diff()[in_range] == 1).sum())
    return curves, entries, held[in_range].mean()


def summarize(curve):
    """Yearly growth and worst peak-to-bottom drop, both in percent."""
    years = (curve.index[-1] - curve.index[0]).days / 365.25
    yearly = curve.iloc[-1] ** (1 / years) - 1
    drop = (curve / curve.cummax().clip(lower=1) - 1).min()
    return yearly * 100, drop * 100


def main():
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--symbols", nargs="+", default=["AMD", "QQQ"])
    parser.add_argument("--start", default="2016-01-01")
    parser.add_argument("--end", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    parser.add_argument("--output", default="results/comparison.png")
    args = parser.parse_args()
    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)

    figure, axes = plt.subplots(1, len(args.symbols), figsize=(6 * len(args.symbols), 4.2),
                                squeeze=False)
    print(f"{'Symbol':<8}{'Method':<15}{'Per year':>10}{'Worst drop':>12}{'$10,000 became':>16}")
    for axis, symbol in zip(axes[0], args.symbols):
        curves, entries, invested = compare(fetch_daily(symbol, start, end), start)
        for name, color in (("Buy and hold", "#8a8f98"), ("EMA 8/21", "#2a6fdb")):
            curve = curves[name] * 10000
            yearly, drop = summarize(curves[name])
            print(f"{symbol:<8}{name:<15}{yearly:>9.1f}%{drop:>11.1f}%{curve.iloc[-1]:>16,.0f}")
            axis.plot(curve.index, curve, color=color, linewidth=1.6, label=name)
        print(f"{'':<8}{entries} buys, invested {invested:.0%} of days")
        axis.set_title(f"{symbol}: growth of $10,000 (log scale)", loc="left", fontsize=11)
        axis.set_yscale("log")
        axis.yaxis.set_major_locator(LogLocator(subs=(1, 2, 5)))
        axis.yaxis.set_major_formatter(lambda value, _: f"${value:,.0f}")
        axis.minorticks_off()
        axis.grid(alpha=0.25)
        axis.spines[["top", "right"]].set_visible(False)
        axis.legend(frameon=False)
    figure.tight_layout()
    figure.savefig(args.output, dpi=160, facecolor="white")
    print(f"Chart saved to {args.output}")


if __name__ == "__main__":
    main()
