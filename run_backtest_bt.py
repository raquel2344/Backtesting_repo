"""
Backtrader-Powered Backtester
Uses Backtrader library for professional-grade backtesting.
Works alongside your existing DIY backtester — same config, same venv.

WHY THIS EXISTS:
Your run_backtest.py works great. This adds:
  - Automatic Sharpe Ratio, Max Drawdown, Profit Factor
  - Built-in commission and slippage modeling
  - Faster strategy comparisons
  - Professional equity curve charts
  - Easier to add new strategies (like OVT)

HOW TO RUN:
  cd /Users/raqueljoya/Trading2026/Backtesting_repo
  source venv/bin/activate
  python3 run_backtest_bt.py
"""

import backtrader as bt
import pandas as pd
from datetime import datetime, timedelta
from utils.data_fetcher import get_historical_bars
import config


# ============ CONFIGURATION ============
SYMBOL = "AMD"
EMA_FAST = 8
EMA_SLOW = 21
INITIAL_CAPITAL = 100000
COMMISSION = 0.0  # Alpaca is commission-free

# Risk Management (set to 0.0 to disable)
STOP_LOSS_PCT = 0.0     # e.g., 0.02 for 2%
TAKE_PROFIT_PCT = 0.0   # e.g., 0.04 for 4%

# Position sizing: what % of portfolio to risk per trade
RISK_PER_TRADE = 0.10   # 10% of portfolio per position
# =======================================


class EMACrossover(bt.Strategy):
    """
    EMA Crossover Strategy — Backtrader version.
    Same logic as your strategies/ema_crossover.py but using
    Backtrader's built-in framework.
    """
    
    params = (
        ('ema_fast', EMA_FAST),
        ('ema_slow', EMA_SLOW),
        ('stop_loss', STOP_LOSS_PCT),
        ('take_profit', TAKE_PROFIT_PCT),
        ('risk_pct', RISK_PER_TRADE),
    )

    def __init__(self):
        # Calculate EMAs using Backtrader's built-in indicators
        self.ema_fast = bt.indicators.EMA(
            self.data.close, period=self.params.ema_fast
        )
        self.ema_slow = bt.indicators.EMA(
            self.data.close, period=self.params.ema_slow
        )
        
        # Detect crossovers automatically
        self.crossover = bt.indicators.CrossOver(self.ema_fast, self.ema_slow)
        
        # Track trades for logging
        self.trade_count = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.entry_price = None

    def next(self):
        """Called on every new bar — this is where the magic happens."""
        
        # Skip if we don't have enough data for EMAs
        if len(self.data) < self.params.ema_slow:
            return
        
        # If we're NOT in a position
        if not self.position:
            # BUY when fast EMA crosses ABOVE slow EMA
            if self.crossover > 0:
                # Calculate position size (% of portfolio)
                cash = self.broker.getcash()
                portfolio_value = self.broker.getvalue()
                position_value = portfolio_value * self.params.risk_pct
                size = int(position_value / self.data.close[0])
                
                if size > 0:
                    self.buy(size=size)
                    self.entry_price = self.data.close[0]
                    
                    print(f"  🟢 BUY  | {self.data.datetime.date(0)} | "
                          f"Price: ${self.data.close[0]:.2f} | "
                          f"Shares: {size} | "
                          f"EMA{self.params.ema_fast}: ${self.ema_fast[0]:.2f} | "
                          f"EMA{self.params.ema_slow}: ${self.ema_slow[0]:.2f}")
        
        # If we ARE in a position
        else:
            exit_signal = False
            exit_reason = ""
            
            # Check Stop Loss
            if self.params.stop_loss > 0 and self.entry_price:
                stop_price = self.entry_price * (1 - self.params.stop_loss)
                if self.data.close[0] <= stop_price:
                    exit_signal = True
                    exit_reason = "STOP LOSS"
            
            # Check Take Profit
            if self.params.take_profit > 0 and self.entry_price and not exit_signal:
                target_price = self.entry_price * (1 + self.params.take_profit)
                if self.data.close[0] >= target_price:
                    exit_signal = True
                    exit_reason = "TAKE PROFIT"
            
            # Check EMA Crossover Exit (fast crosses BELOW slow)
            if not exit_signal and self.crossover < 0:
                exit_signal = True
                exit_reason = "EMA CROSS"
            
            if exit_signal:
                pnl = self.data.close[0] - self.entry_price if self.entry_price else 0
                emoji = "🟢" if pnl > 0 else "🔴"
                
                print(f"  {emoji} SELL | {self.data.datetime.date(0)} | "
                      f"Price: ${self.data.close[0]:.2f} | "
                      f"P&L: ${pnl:.2f} | "
                      f"Reason: {exit_reason}")
                
                self.close()  # Close entire position
                self.entry_price = None

    def notify_trade(self, trade):
        """Called when a trade is completed (round trip)."""
        if trade.isclosed:
            self.trade_count += 1
            if trade.pnl > 0:
                self.winning_trades += 1
            else:
                self.losing_trades += 1


def fetch_data_for_backtrader(symbol, days=365):
    """
    Fetch data from Alpaca and convert to Backtrader format.
    Uses your existing data_fetcher.py — no reinventing the wheel!
    """
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    
    print(f"Fetching {days} days of data for {symbol}...")
    df = get_historical_bars(
        symbol=symbol,
        timeframe="1Day",
        start_date=start_date,
        end_date=end_date
    )
    
    if df.empty:
        raise ValueError(f"No data retrieved for {symbol}")
    
    # Backtrader needs a clean DataFrame with specific column names
    # and a DatetimeIndex (not MultiIndex)
    df = df.reset_index()
    
    # Handle multi-index from Alpaca (symbol, timestamp)
    if 'symbol' in df.columns:
        df = df.drop(columns=['symbol'])
    if 'timestamp' in df.columns:
        df = df.set_index('timestamp')
    else:
        df = df.set_index(df.columns[0])
    
    # Ensure timezone-naive for Backtrader
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    
    # Rename columns to match Backtrader's expectations
    df = df.rename(columns={
        'open': 'open',
        'high': 'high',
        'low': 'low',
        'close': 'close',
        'volume': 'volume'
    })
    
    # Keep only OHLCV columns
    df = df[['open', 'high', 'low', 'close', 'volume']]
    
    print(f"✓ Retrieved {len(df)} bars ({df.index[0].date()} to {df.index[-1].date()})")
    return df


def run():
    """Main backtest execution."""
    
    print(f"\n{'='*55}")
    print(f"  BACKTRADER — EMA {EMA_FAST}/{EMA_SLOW} Crossover on {SYMBOL}")
    if STOP_LOSS_PCT > 0 or TAKE_PROFIT_PCT > 0:
        sl = f"SL:{STOP_LOSS_PCT*100:.0f}%" if STOP_LOSS_PCT > 0 else "No SL"
        tp = f"TP:{TAKE_PROFIT_PCT*100:.0f}%" if TAKE_PROFIT_PCT > 0 else "No TP"
        print(f"  Risk Mgmt: {sl} / {tp}")
    print(f"  Starting Capital: ${INITIAL_CAPITAL:,.2f}")
    print(f"{'='*55}\n")
    
    # Initialize Backtrader engine
    cerebro = bt.Cerebro()
    
    # Fetch data and add to engine
    df = fetch_data_for_backtrader(SYMBOL)
    data = bt.feeds.PandasData(dataname=df)
    cerebro.adddata(data, name=SYMBOL)
    
    # Add strategy
    cerebro.addstrategy(EMACrossover)
    
    # Set broker parameters
    cerebro.broker.setcash(INITIAL_CAPITAL)
    cerebro.broker.setcommission(commission=COMMISSION)
    
    # Add performance analyzers (THIS is what Backtrader gives you for free!)
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        timeframe=bt.TimeFrame.Days, annualize=True)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.SQN, _name='sqn')
    
    # Run backtest
    print("\n--- TRADE LOG ---")
    results = cerebro.run()
    strategy = results[0]
    
    # Extract results
    final_value = cerebro.broker.getvalue()
    total_return = ((final_value - INITIAL_CAPITAL) / INITIAL_CAPITAL) * 100
    
    # Get analyzer results
    sharpe = strategy.analyzers.sharpe.get_analysis()
    drawdown = strategy.analyzers.drawdown.get_analysis()
    trade_analysis = strategy.analyzers.trades.get_analysis()
    sqn = strategy.analyzers.sqn.get_analysis()
    
    # Print results
    print(f"\n{'='*55}")
    print(f"  RESULTS SUMMARY")
    print(f"{'='*55}")
    print(f"  Symbol:          {SYMBOL}")
    print(f"  Strategy:        EMA {EMA_FAST}/{EMA_SLOW} Crossover")
    if STOP_LOSS_PCT > 0 or TAKE_PROFIT_PCT > 0:
        print(f"  Stop Loss:       {STOP_LOSS_PCT*100:.0f}%" if STOP_LOSS_PCT > 0 else "  Stop Loss:       None")
        print(f"  Take Profit:     {TAKE_PROFIT_PCT*100:.0f}%" if TAKE_PROFIT_PCT > 0 else "  Take Profit:     None")
    print(f"  ---")
    print(f"  Starting Capital: ${INITIAL_CAPITAL:,.2f}")
    print(f"  Final Value:      ${final_value:,.2f}")
    print(f"  Total Return:     {total_return:+.2f}%")
    print(f"  Total P&L:        ${final_value - INITIAL_CAPITAL:+,.2f}")
    
    # Trade stats
    total_trades = trade_analysis.get('total', {}).get('total', 0)
    won = trade_analysis.get('won', {}).get('total', 0)
    lost = trade_analysis.get('lost', {}).get('total', 0)
    win_rate = (won / total_trades * 100) if total_trades > 0 else 0
    
    print(f"\n  --- TRADE STATS ---")
    print(f"  Total Trades:     {total_trades}")
    print(f"  Wins:             {won}")
    print(f"  Losses:           {lost}")
    print(f"  Win Rate:         {win_rate:.1f}%")
    
    # Average win/loss
    avg_won = trade_analysis.get('won', {}).get('pnl', {}).get('average', 0)
    avg_lost = trade_analysis.get('lost', {}).get('pnl', {}).get('average', 0)
    if avg_won:
        print(f"  Avg Win:          ${avg_won:,.2f}")
    if avg_lost:
        print(f"  Avg Loss:         ${avg_lost:,.2f}")
    
    # NEW METRICS (the stuff you'd have to code yourself without Backtrader)
    print(f"\n  --- ADVANCED METRICS (Backtrader Bonus!) ---")
    
    sharpe_ratio = sharpe.get('sharperatio', None)
    print(f"  Sharpe Ratio:     {sharpe_ratio:.3f}" if sharpe_ratio else "  Sharpe Ratio:     N/A")
    
    max_dd = drawdown.get('max', {}).get('drawdown', 0)
    print(f"  Max Drawdown:     {max_dd:.2f}%")
    
    max_dd_money = drawdown.get('max', {}).get('moneydown', 0)
    print(f"  Max DD ($):       ${max_dd_money:,.2f}")
    
    sqn_value = sqn.get('sqn', None)
    print(f"  SQN Score:        {sqn_value:.2f}" if sqn_value else "  SQN Score:        N/A")
    
    # SQN interpretation
    if sqn_value:
        if sqn_value >= 3.0:
            sqn_grade = "EXCELLENT"
        elif sqn_value >= 2.0:
            sqn_grade = "GOOD"
        elif sqn_value >= 1.5:
            sqn_grade = "ABOVE AVERAGE"
        elif sqn_value >= 0.7:
            sqn_grade = "AVERAGE"
        else:
            sqn_grade = "POOR"
        print(f"  SQN Grade:        {sqn_grade}")
    
    print(f"{'='*55}")
    
    # Generate chart with equity curve
    print("\nGenerating chart...")
    cerebro.plot(
        style='candlestick',
        barup='green',
        bardown='red',
        volume=True,
        figsize=(16, 10),
    )
    print("✓ Chart displayed!")
    
    return results


if __name__ == "__main__":
    run()
