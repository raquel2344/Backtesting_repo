"""
Trading Backtest Runner
Fetches historical data and runs backtest simulations on trading strategies.
Updated for Phase 2: Now includes Stop Loss and Take Profit testing.
"""

from datetime import datetime, timedelta
import pandas as pd
from utils.data_fetcher import get_historical_bars, get_account_info
from strategies.ema_crossover import calculate_signals, run_backtest, plot_strategy

# ============ CONFIGURATION ============
SYMBOL = "AMD"  # Change this to test different symbols
EMA_FAST = 8
EMA_SLOW = 21
INITIAL_CAPITAL = 100000

# PHASE 2: Stop Loss and Take Profit (set to None to disable)
STOP_LOSS_PCT = None  # e.g., 0.02 for 2% stop loss
TAKE_PROFIT_PCT = None    # e.g., 0.04 for 4% take profit

# Common test combinations:
# Test 1: STOP_LOSS_PCT = 0.02, TAKE_PROFIT_PCT = 0.04  (2% SL, 4% TP - 1:2 ratio)
# Test 2: STOP_LOSS_PCT = 0.03, TAKE_PROFIT_PCT = 0.06  (3% SL, 6% TP - 1:2 ratio)
# Test 3: STOP_LOSS_PCT = 0.03, TAKE_PROFIT_PCT = 0.09  (3% SL, 9% TP - 1:3 ratio)
# ======================================


def main():
    """Main backtest execution function."""
    
    print(f"\n{'='*40}")
    print(f"Starting backtest for {SYMBOL}")
    print(f"{'='*40}\n")
    
    try:
        # Calculate date range (1 year of data)
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365)
        
        print(f"Fetching 1 year of daily data for {SYMBOL}...")
        print(f"Date range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
        
        # Fetch historical data
        df = get_historical_bars(
            symbol=SYMBOL,
            timeframe="1Day",
            start_date=start_date,
            end_date=end_date
        )
        
        if df.empty:
            print(f"ERROR: No data retrieved for {SYMBOL}")
            return
        
        print(f"✓ Retrieved {len(df)} daily bars\n")
        
        # Calculate signals
        print("Calculating EMA signals...")
        df = calculate_signals(df, fast_period=EMA_FAST, slow_period=EMA_SLOW)
        print(f"✓ Signals calculated (Fast EMA: {EMA_FAST}, Slow EMA: {EMA_SLOW})\n")
        
        # Run backtest with optional SL/TP
        print("Running backtest simulation...")
        if STOP_LOSS_PCT or TAKE_PROFIT_PCT:
            sl_str = f"{STOP_LOSS_PCT*100:.0f}%" if STOP_LOSS_PCT else "None"
            tp_str = f"{TAKE_PROFIT_PCT*100:.0f}%" if TAKE_PROFIT_PCT else "None"
            print(f"  Stop Loss: {sl_str}")
            print(f"  Take Profit: {tp_str}")
        
        results = run_backtest(
            df, 
            initial_capital=INITIAL_CAPITAL,
            stop_loss_pct=STOP_LOSS_PCT,
            take_profit_pct=TAKE_PROFIT_PCT
        )
        print(f"✓ Backtest complete\n")
        
        # Print results summary
        print_results(results, SYMBOL, start_date, end_date)
        
        # Generate chart if there are trades
        if results['total_trades'] > 0:
            print("\nGenerating performance chart...")
            plot_strategy(
                df, 
                results['trades'], 
                SYMBOL,
                ema_fast=EMA_FAST,
                ema_slow=EMA_SLOW,
                stop_loss_pct=STOP_LOSS_PCT,
                take_profit_pct=TAKE_PROFIT_PCT
            )
            print("✓ Chart generated")
        else:
            print("\nNo trades generated - chart not created")
        
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()


def print_results(results, symbol, start_date, end_date):
    """Print formatted backtest results."""
    
    print("=" * 40)
    print("BACKTEST RESULTS")
    print("=" * 40)
    print(f"Symbol: {symbol}")
    
    # Build strategy string
    strategy_str = f"EMA {EMA_FAST}/{EMA_SLOW} Crossover"
    if STOP_LOSS_PCT or TAKE_PROFIT_PCT:
        sl_str = f"SL:{STOP_LOSS_PCT*100:.0f}%" if STOP_LOSS_PCT else "No SL"
        tp_str = f"TP:{TAKE_PROFIT_PCT*100:.0f}%" if TAKE_PROFIT_PCT else "No TP"
        strategy_str += f" ({sl_str}, {tp_str})"
    print(f"Strategy: {strategy_str}")
    
    print(f"Period: {start_date.strftime('%b %Y')} - {end_date.strftime('%b %Y')}")
    print("-" * 40)
    print(f"Total Trades: {results['total_trades']}")
    print(f"Win Rate: {results['win_rate']:.2f}%" if results['total_trades'] > 0 else "Win Rate: N/A")
    print(f"Avg Win: ${results['avg_win']:.2f}" if results['avg_win'] != 0 else "Avg Win: N/A")
    print(f"Avg Loss: ${results['avg_loss']:.2f}" if results['avg_loss'] != 0 else "Avg Loss: N/A")
    print(f"Total P&L: ${results['total_pnl']:.2f}")
    print(f"Final Capital: ${results['final_capital']:.2f}")
    print(f"Return: {results['return_pct']:.2f}%")
    
    # Print exit breakdown if SL/TP was used
    if STOP_LOSS_PCT or TAKE_PROFIT_PCT:
        print("-" * 40)
        print("EXIT BREAKDOWN:")
        print(f"  Stop Loss Exits: {results.get('stop_loss_exits', 0)}")
        print(f"  Take Profit Exits: {results.get('take_profit_exits', 0)}")
        print(f"  Signal Exits: {results.get('signal_exits', 0)}")
    
    print("=" * 40)


if __name__ == "__main__":
    main()
