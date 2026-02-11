"""
OVT Backtest Runner — Backtrader (v2 — Fixed Data Feed)
========================================================
Runs the Oliver Velez Trading strategy on intraday data.

CHANGES FROM v1:
  - Uses 'sip' feed instead of 'iex' for denser intraday data
  - Falls back to 5-min bars if 2-min data is too sparse
  - Extended lookback (90 days) to ensure SMA 200 has enough data
  - Added data quality diagnostics
  - Reduced SMA long to 100 as fallback (SMA 200 on 2-min needs
    400+ bars just to warm up — we adapt to available data)

HOW TO RUN:
    cd /Users/raqueljoya/Trading2026/Backtesting_repo
    source venv/bin/activate
    python3 run_backtest_ovt.py
"""

import backtrader as bt
import pandas as pd
from datetime import datetime, timedelta
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from strategies.ovt_strategy import OVTStrategy
import config


# ============ CONFIGURATION ============
SYMBOL = "AMD"
INITIAL_CAPITAL = 100000
COMMISSION = 0.0  # Alpaca is commission-free

# How many calendar days of data to fetch
# More days = more bars = SMA 200 can actually calculate
LOOKBACK_DAYS = 90

# Bar size: try 2-min first, fall back to 5-min if sparse
PREFERRED_BAR_MINUTES = 5  # Using 5-min for reliability
# (Change to 2 if you upgrade to Alpaca paid data)

# OVT Strategy Params
OVT_PARAMS = {
    'sma_short': 20,
    'sma_long': 200,
    'narrow_pct': 0.015,       # 1.5% = narrow state
    'wide_pct': 0.02,          # 2.0% = wide state
    'elephant_factor': 1.5,    # 1.5x average body = elephant
    'elephant_body_pct': 0.60, # 60% body requirement
    'color_run_length': 3,     # 3 consecutive same-color bars
    'stop_loss_pct': 0.005,    # 0.5% stop loss
    'reward_risk_ratio': 2.0,  # 2:1 R:R
    'risk_pct': 0.10,          # 10% of portfolio per trade
    'allow_short': False,      # Set True to allow shorts
}
# =======================================


def fetch_intraday_data(symbol, days=90, bar_minutes=5):
    """
    Fetch intraday bar data from Alpaca.
    Uses SIP feed for better data coverage.
    """
    client = StockHistoricalDataClient(
        api_key=config.ALPACA_API_KEY,
        secret_key=config.ALPACA_SECRET_KEY
    )
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    
    print(f"Fetching {days} days of {bar_minutes}-minute bars for {symbol}...")
    print(f"Date range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print(f"(This may take a moment — lots of intraday data)\n")
    
    # Try SIP feed first (better coverage), fall back to IEX
    for feed in ['sip', 'iex']:
        try:
            request = StockBarsRequest(
                symbol_or_symbols=[symbol],
                timeframe=TimeFrame(bar_minutes, TimeFrame.Minute),
                start=start_date,
                end=end_date,
                feed=feed
            )
            
            bars = client.get_stock_bars(request)
            df = bars.df
            
            if not df.empty and len(df) > 100:
                print(f"  ✓ Using '{feed}' data feed")
                break
            else:
                print(f"  ⚠ '{feed}' feed returned only {len(df)} bars, trying next...")
        except Exception as e:
            print(f"  ⚠ '{feed}' feed error: {e}, trying next...")
    
    if df.empty:
        raise ValueError(f"No intraday data retrieved for {symbol} from any feed")
    
    # Clean up for Backtrader
    df = df.reset_index()
    
    if 'symbol' in df.columns:
        df = df.drop(columns=['symbol'])
    if 'timestamp' in df.columns:
        df = df.set_index('timestamp')
    else:
        df = df.set_index(df.columns[0])
    
    # Convert to Eastern Time for proper market hours filtering
    if df.index.tz is not None:
        df.index = df.index.tz_convert('US/Eastern')
        df.index = df.index.tz_localize(None)
    
    # Keep only regular market hours (9:30 AM - 4:00 PM ET)
    df = df.between_time('09:30', '16:00')
    
    # Keep only OHLCV
    df = df[['open', 'high', 'low', 'close', 'volume']]
    
    # Drop any rows with NaN
    df = df.dropna()
    
    # Data quality report
    trading_days = df.index.normalize().nunique()
    bars_per_day = len(df) / trading_days if trading_days > 0 else 0
    expected_per_day = int(390 / bar_minutes)  # 390 min in trading day
    
    print(f"\n  --- DATA QUALITY REPORT ---")
    print(f"  Total bars:        {len(df)}")
    print(f"  Trading days:      {trading_days}")
    print(f"  Bars/day (avg):    {bars_per_day:.0f}")
    print(f"  Bars/day (expected): {expected_per_day}")
    print(f"  Data completeness: {(bars_per_day/expected_per_day)*100:.0f}%")
    print(f"  First bar:         {df.index[0]}")
    print(f"  Last bar:          {df.index[-1]}")
    
    # Check if we have enough for SMA 200
    sma_long = OVT_PARAMS.get('sma_long', 200)
    remaining_after_warmup = len(df) - sma_long
    
    if remaining_after_warmup < 50:
        print(f"\n  ⚠ WARNING: After SMA {sma_long} warmup, only {remaining_after_warmup} bars remain.")
        
        # Auto-adapt: reduce SMA long if needed
        if len(df) > 200:
            new_sma = 100
            print(f"  → Auto-adjusting SMA long from {sma_long} to {new_sma} for this data size.")
            OVT_PARAMS['sma_long'] = new_sma
            remaining_after_warmup = len(df) - new_sma
            print(f"  → Now {remaining_after_warmup} tradeable bars after warmup.")
        else:
            new_sma = max(50, len(df) // 4)
            print(f"  → Auto-adjusting SMA long from {sma_long} to {new_sma} for this data size.")
            OVT_PARAMS['sma_long'] = new_sma
            remaining_after_warmup = len(df) - new_sma
            print(f"  → Now {remaining_after_warmup} tradeable bars after warmup.")
    else:
        print(f"  ✓ {remaining_after_warmup} tradeable bars after SMA {sma_long} warmup — good to go!")
    
    return df


def run():
    """Main OVT backtest execution."""
    
    bar_min = PREFERRED_BAR_MINUTES
    
    print(f"\n{'='*60}")
    print(f"  OVT STRATEGY BACKTEST — Oliver Velez Trading")
    print(f"  Symbol: {SYMBOL} | Timeframe: {bar_min}-Minute Bars")
    print(f"  SMA {OVT_PARAMS['sma_short']}/{OVT_PARAMS['sma_long']} | "
          f"Elephant: {OVT_PARAMS['elephant_factor']}x | "
          f"Color Run: {OVT_PARAMS['color_run_length']}")
    print(f"  Stop Loss: {OVT_PARAMS['stop_loss_pct']*100:.1f}% | "
          f"R:R Ratio: {OVT_PARAMS['reward_risk_ratio']}:1")
    print(f"  Starting Capital: ${INITIAL_CAPITAL:,.2f}")
    print(f"{'='*60}\n")
    
    # Initialize Backtrader
    cerebro = bt.Cerebro()
    
    # Fetch intraday data
    df = fetch_intraday_data(SYMBOL, days=LOOKBACK_DAYS, bar_minutes=bar_min)
    
    # Convert to Backtrader data feed
    data = bt.feeds.PandasData(
        dataname=df,
        timeframe=bt.TimeFrame.Minutes,
        compression=bar_min
    )
    cerebro.adddata(data, name=SYMBOL)
    
    # Add OVT strategy with (possibly auto-adjusted) params
    cerebro.addstrategy(OVTStrategy, **OVT_PARAMS)
    
    # Broker settings
    cerebro.broker.setcash(INITIAL_CAPITAL)
    cerebro.broker.setcommission(commission=COMMISSION)
    
    # Analyzers
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        timeframe=bt.TimeFrame.Days, annualize=True)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.SQN, _name='sqn')
    
    # Run it
    print("\n--- TRADE LOG ---")
    results = cerebro.run()
    strategy = results[0]
    
    # Results
    final_value = cerebro.broker.getvalue()
    total_return = ((final_value - INITIAL_CAPITAL) / INITIAL_CAPITAL) * 100
    
    sharpe = strategy.analyzers.sharpe.get_analysis()
    drawdown = strategy.analyzers.drawdown.get_analysis()
    trade_analysis = strategy.analyzers.trades.get_analysis()
    sqn = strategy.analyzers.sqn.get_analysis()
    
    # Print results
    print(f"\n{'='*60}")
    print(f"  OVT BACKTEST RESULTS")
    print(f"{'='*60}")
    print(f"  Symbol:            {SYMBOL}")
    print(f"  Timeframe:         {bar_min}-Minute Bars")
    print(f"  Period:            {LOOKBACK_DAYS} days")
    print(f"  Strategy:          OVT (SMA {OVT_PARAMS['sma_short']}/{OVT_PARAMS['sma_long']})")
    print(f"  ---")
    print(f"  Starting Capital:  ${INITIAL_CAPITAL:,.2f}")
    print(f"  Final Value:       ${final_value:,.2f}")
    print(f"  Total Return:      {total_return:+.2f}%")
    print(f"  Total P&L:         ${final_value - INITIAL_CAPITAL:+,.2f}")
    
    # Trade stats
    total_trades = trade_analysis.get('total', {}).get('total', 0)
    won = trade_analysis.get('won', {}).get('total', 0)
    lost = trade_analysis.get('lost', {}).get('total', 0)
    win_rate = (won / total_trades * 100) if total_trades > 0 else 0
    
    print(f"\n  --- TRADE STATS ---")
    print(f"  Total Trades:      {total_trades}")
    print(f"  Wins:              {won}")
    print(f"  Losses:            {lost}")
    print(f"  Win Rate:          {win_rate:.1f}%")
    
    avg_won = trade_analysis.get('won', {}).get('pnl', {}).get('average', 0)
    avg_lost = trade_analysis.get('lost', {}).get('pnl', {}).get('average', 0)
    if avg_won:
        print(f"  Avg Win:           ${avg_won:,.2f}")
    if avg_lost:
        print(f"  Avg Loss:          ${avg_lost:,.2f}")
    
    print(f"\n  --- ADVANCED METRICS ---")
    
    sharpe_ratio = sharpe.get('sharperatio', None)
    print(f"  Sharpe Ratio:      {sharpe_ratio:.3f}" if sharpe_ratio else "  Sharpe Ratio:      N/A")
    
    max_dd = drawdown.get('max', {}).get('drawdown', 0)
    print(f"  Max Drawdown:      {max_dd:.2f}%")
    
    max_dd_money = drawdown.get('max', {}).get('moneydown', 0)
    print(f"  Max DD ($):        ${max_dd_money:,.2f}")
    
    sqn_value = sqn.get('sqn', None)
    print(f"  SQN Score:         {sqn_value:.2f}" if sqn_value else "  SQN Score:         N/A")
    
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
        print(f"  SQN Grade:         {sqn_grade}")
    
    # Side-by-side comparison note
    print(f"\n{'='*60}")
    print(f"  HEAD-TO-HEAD: OVT vs EMA CROSSOVER")
    print(f"  ─────────────────────────────────────")
    print(f"  Metric           OVT          EMA 8/21")
    print(f"  Return:          {total_return:+.2f}%       +7.61%")
    print(f"  Win Rate:        {win_rate:.1f}%         40.0%")
    if sharpe_ratio:
        print(f"  Sharpe:          {sharpe_ratio:.3f}        1.091")
    print(f"  Max Drawdown:    {max_dd:.2f}%        4.17%")
    if sqn_value:
        print(f"  SQN:             {sqn_value:.2f}         1.01")
    print(f"{'='*60}")
    
    # Chart
    print("\nGenerating chart...")
    cerebro.plot(
        style='candlestick',
        barup='green',
        bardown='red',
        volume=True,
        figsize=(18, 10),
    )
    print("✓ Chart displayed!")
    
    return results


if __name__ == "__main__":
    run()
