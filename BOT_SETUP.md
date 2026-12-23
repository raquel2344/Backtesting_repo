# PinkPaper trading bot setup

The bot trades AMD and QQQ in an Alpaca **paper** account. It can only reach Alpaca's paper address, so it can't place real money trades.

## The rule

After each market day, the bot compares two averages of daily closing prices for each symbol: an 8 day EMA and a 21 day EMA. EMAs give recent days more weight.

- **8 day above 21 day:** it should hold the symbol. If it doesn't, it buys with about 10% of the account.
- **8 day below 21 day:** it should hold none. If it does, it sells every share.

There is no stop loss. Orders sent after the close fill at the next market open.

The bot works out what it should hold from about 400 days of prices, then compares that with what the account holds. If it misses a day, the next run catches up. This also means that if you sell AMD or QQQ by hand while the 8 day EMA is still above the 21 day EMA, the bot will buy it back.

## Keys

The bot reads these environment variables:

| Name | Value |
|---|---|
| `PINKPAPER_ALPACA_KEY` | Alpaca paper key ID |
| `PINKPAPER_ALPACA_SECRET` | Alpaca paper secret key |

On your own computer, you can use a `config.py` file with `ALPACA_API_KEY` and `ALPACA_SECRET_KEY` instead. Git ignores that file, and it should never be committed.

## Run it

The bot needs Python 3.11 or newer on macOS or Linux, and no other packages.

```bash
python3 trading_bot.py --dry-run   # shows what it would do, sends nothing
python3 trading_bot.py             # sends any orders
python3 -m unittest discover tests # runs the tests
```

Each real run adds to `trading_log.txt`. Set `PINKPAPER_LOG_DIR` to keep the log in another folder.

## Schedule it

Run it once each weekday, at least 20 minutes after the market closes at 3:00 PM Chicago time. On market holidays it checks the last finished market day again, which normally changes nothing.

Schedule it in only one place. The bot skips a symbol that already has an order waiting, and it can't send the same order twice in a day, but an older copy of the bot doesn't have those checks.

## When something looks wrong

The bot doesn't trade a symbol if its prices are missing or out of date. It writes `ERROR` and the reason in the log, and it tries again on its next run.
