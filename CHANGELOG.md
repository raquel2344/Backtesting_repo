# PinkPaper bot change log

## December 23, 2026: fixed missed signals

**What changed**

| | Original | Now |
|---|---|---|
| Prices used for the averages | Last 50 days | Last 400 days |
| After a day it didn't run | That day's signal was lost | The next run catches up |
| Repeat orders | No check | Skips a symbol with an order waiting, and sends each order once a day at most |
| Missing or old prices | No check | Doesn't trade that symbol, and logs an error |
| Keys | `config.py` | `PINKPAPER_ALPACA_KEY` and `PINKPAPER_ALPACA_SECRET`, or `config.py` |
| Packages needed | alpaca-py and pandas | None |

**What stayed the same:** AMD and QQQ, the 8 and 21 day EMAs, 10% of the account per symbol, no stop loss, and paper trading only.

**Why:** the 50 day window moved yesterday's averages from one run to the next, which could hide a crossover. On March 25, 2026, AMD's 8 day average crossed above its 21 day average and the bot didn't buy.

## February 11, 2026: original version

This version started running in February 2026 and sent its first order on April 9. It's saved in the project's history as commit `4c3bc06`:

- [Original bot](https://github.com/raquel2344/Backtesting_repo/blob/4c3bc069bcd739604a285dce115e27a65d59ff27/trading_bot.py)
- [Original setup guide](https://github.com/raquel2344/Backtesting_repo/blob/4c3bc069bcd739604a285dce115e27a65d59ff27/BOT_SETUP.md)
- [The whole project as it was](https://github.com/raquel2344/Backtesting_repo/tree/4c3bc069bcd739604a285dce115e27a65d59ff27)

## Going back to the original

Turn off the scheduled bot first, so two versions never trade the same account. Then run this in the project folder:

```bash
git checkout 4c3bc06 -- trading_bot.py BOT_SETUP.md
```

That brings back only the bot and its guide. The original reads its keys from `config.py` and needs the packages in `requirements.txt`. Going back also brings back the missed signals.
