# Trading Backtest Lab

A Python lab for testing stock trading rules on past prices, plus a bot that runs one of those rules in an Alpaca paper trading account. All of the bot's trades use simulated money.

The rule it runs is a moving average crossover on AMD and QQQ. Compared with simply buying and holding the same two symbols, **the crossover made less money in three of the four tests below**. Its advantage was smaller drops along the way.

![Growth of $10,000 from 2016 through 2025, crossover rule compared with buy and hold, for AMD and QQQ](docs/comparison.png)

## Results

| Period | Symbol | Crossover, per year | Buy and hold, per year | Crossover, worst drop | Buy and hold, worst drop |
|---|---|---|---|---|---|
| 2006 to 2015 | AMD | -3.2% | -21.1% | -66.2% | -96.2% |
| 2006 to 2015 | QQQ | 4.6% | 11.7% | -23.2% | -53.4% |
| 2016 to 2025 | AMD | 31.6% | 54.0% | -48.1% | -65.4% |
| 2016 to 2025 | QQQ | 12.5% | 19.5% | -26.4% | -35.1% |

AMD from 2006 to 2015 is the one case where the crossover came out ahead, because it sat out part of a long decline.

**How the test works:** signals use the closing price and trades fill at the next day's open. Each trade costs 0.05%, prices include splits and dividends, and cash earns nothing. The test puts all the money in one symbol at a time, while the bot puts about 10% of the account in each. Taxes are left out, and AMD had an unusually strong decade from 2016 to 2025, so its numbers say little about a typical stock.

You can reproduce the table and chart without any API keys:

```bash
python3 run_comparison.py --start 2016-01-01 --end 2026-01-01
python3 run_comparison.py --start 2006-01-01 --end 2016-01-01
```

## The rule

The rule compares two exponential moving averages (EMAs) of the daily closing price. An EMA gives recent days more weight.

- When the 8 day EMA is above the 21 day EMA, it holds the stock.
- When the 8 day EMA is below the 21 day EMA, it holds cash.

## Get started

```bash
git clone https://github.com/raquel2344/backtesting_repo.git
cd backtesting_repo
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

`run_comparison.py` works right away. The other backtests get their prices from Alpaca, so they need free paper trading keys from [alpaca.markets](https://alpaca.markets):

```bash
cp config.example.py config.py   # then paste your paper keys into config.py
```

Git ignores `config.py`, so your keys stay on your computer.

## What's in here

| File | What it does |
|---|---|
| `run_comparison.py` | Compares the crossover with buying and holding |
| `run_backtest.py` | Tests the crossover on one symbol, with optional stop loss and take profit |
| `run_backtest_bt.py` | Runs the crossover in Backtrader, with Sharpe ratio and drawdown |
| `run_backtest_ovt.py` | Tests an experimental day trading strategy based on Oliver Velez's methods, on 5 minute bars |
| `trading_bot.py` | Runs the crossover on AMD and QQQ in an Alpaca paper account |
| `strategies/` | The strategy rules |
| `tests/` | Automated tests for the bot and the backtests |

To change the symbol or settings, edit the configuration block at the top of each script.

## The paper trading bot

The bot works out what the rule says to hold, compares that with what the account holds, and sends orders for the difference. If it misses a day, the next run catches up. It can only reach Alpaca's paper address.

```bash
python3 trading_bot.py --dry-run   # shows what it would do, sends nothing
```

[BOT_SETUP.md](BOT_SETUP.md) covers keys, scheduling and troubleshooting.

## Run the tests

```bash
python3 -m unittest discover tests
```

## Disclaimer

This project is for education and research. It isn't financial advice, and past results don't predict future ones.
