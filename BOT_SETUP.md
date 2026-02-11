# 🤖 PinkPaper Trading Bot Setup Guide

## What the Bot Does

1. Runs daily after market close
2. Checks EMA 8/21 crossover for AMD and QQQ
3. If BUY signal → Buys 10% of portfolio in that stock
4. If SELL signal → Sells entire position
5. Logs all actions to `trading_log.txt`

---

## Quick Test (Run Manually)

```bash
cd /Users/raqueljoya/Trading2026/Backtesting_repo
source venv/bin/activate
python3 trading_bot.py
```

This will:
- Connect to your PinkPaper account
- Check AMD and QQQ for signals
- Execute trades if crossovers detected
- Log everything to console and file

---

## Option 1: Schedule with Cron (Mac/Linux)

Run the bot automatically every weekday at 3:30 PM CT (after market close).

### Step 1: Open crontab
```bash
crontab -e
```

### Step 2: Add this line
```
30 15 * * 1-5 cd /Users/raqueljoya/Trading2026/Backtesting_repo && /Users/raqueljoya/Trading2026/Backtesting_repo/venv/bin/python3 trading_bot.py >> cron_output.log 2>&1
```

This runs:
- At 3:30 PM (15:30)
- Every day (*)
- Every month (*)
- Monday through Friday (1-5)

### Step 3: Save and exit
Press `Ctrl+X`, then `Y`, then `Enter`

### Step 4: Verify
```bash
crontab -l
```

---

## Option 2: Run Manually Each Day

If you prefer control:

1. After 3:00 PM CT, open terminal
2. Run:
```bash
cd /Users/raqueljoya/Trading2026/Backtesting_repo
source venv/bin/activate
python3 trading_bot.py
```
3. Check the output for signals and trades

---

## Configuration Options

Edit `trading_bot.py` to customize:

```python
# Symbols to trade
SYMBOLS = ["AMD", "QQQ"]  # Add or remove symbols

# Strategy parameters  
EMA_FAST = 8
EMA_SLOW = 21

# Position sizing
POSITION_SIZE_PCT = 0.10  # 10% of portfolio per trade
```

---

## Checking Your Trades

### View the log:
```bash
cat trading_log.txt
```

### Check Alpaca Dashboard:
1. Go to https://app.alpaca.markets
2. Switch to Paper Trading
3. View Orders and Positions

---

## Safety Features Built In

✅ Only trades AMD and QQQ (your tested symbols)
✅ Paper trading only (no real money)
✅ Won't buy if already in position
✅ Won't sell if no position exists
✅ Logs every action for review
✅ Uses market orders (guaranteed fills)

---

## Troubleshooting

### "No module named 'alpaca'"
```bash
source venv/bin/activate
pip install alpaca-py
```

### "API key invalid"
Check your `config.py` has correct keys from Alpaca dashboard.

### Bot didn't run via cron
Check `cron_output.log` for errors:
```bash
cat cron_output.log
```

### No trades executing
- Market might be closed (weekends/holidays)
- No EMA crossover detected (this is normal most days)
- Check `trading_log.txt` for details

---

## Expected Behavior

Most days: **No trades** (EMAs don't cross every day)

When crossover happens:
- BUY signal → Bot buys ~10% of portfolio
- SELL signal → Bot sells entire position
- All logged to `trading_log.txt`

This is swing trading — expect trades every few weeks, not daily.
