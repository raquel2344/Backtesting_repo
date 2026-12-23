"""
EMA Crossover Strategy
Trend following strategy using two exponential moving averages.
Generates signals when the fast EMA crosses the slow EMA.
Now includes Stop Loss and Take Profit functionality for Phase 2 testing.
"""

import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime


def calculate_signals(df, fast_period=8, slow_period=21):
    """
    Calculate EMA crossover signals.
    
    Args:
        df (pd.DataFrame): DataFrame with 'close' column
        fast_period (int): Period for fast EMA (default: 8)
        slow_period (int): Period for slow EMA (default: 21)
    
    Returns:
        pd.DataFrame: Original DataFrame with added columns:
                      - ema_fast: Fast exponential moving average
                      - ema_slow: Slow exponential moving average
                      - signal: 1 (bullish) or -1 (bearish)
                      - crossover: True when signal changes, False otherwise
    """
    df = df.copy()
    
    # Calculate EMAs
    df['ema_fast'] = df['close'].ewm(span=fast_period, adjust=False).mean()
    df['ema_slow'] = df['close'].ewm(span=slow_period, adjust=False).mean()
    
    # Generate signals: 1 when fast > slow (bullish), -1 when fast < slow (bearish)
    df['signal'] = 0
    df.loc[df['ema_fast'] > df['ema_slow'], 'signal'] = 1
    df.loc[df['ema_fast'] < df['ema_slow'], 'signal'] = -1
    
    # Detect crossovers: when signal changes
    df['crossover'] = df['signal'].diff().fillna(0) != 0

    # Both EMAs start at the first close, so early crosses are start-up noise
    df.iloc[:slow_period, df.columns.get_loc('crossover')] = False
    
    return df


def run_backtest(df, initial_capital=100000, position_pct=0.10, stop_loss_pct=None, take_profit_pct=None):
    """
    Run backtest simulation on the EMA crossover strategy.
    
    Args:
        df (pd.DataFrame): DataFrame with 'close', 'high', 'low' and 'signal' columns
        initial_capital (float): Starting capital (default: 100,000)
        position_pct (float): Fraction of capital put into each trade (default: 0.10)
        stop_loss_pct (float): Stop loss percentage (e.g., 0.02 for 2%). None = no stop loss.
        take_profit_pct (float): Take profit percentage (e.g., 0.04 for 4%). None = no take profit.
    
    Returns:
        dict: Backtest results including:
              - total_trades: Number of completed round-trip trades
              - win_rate: Percentage of winning trades
              - avg_win: Average winning trade P&L
              - avg_loss: Average losing trade P&L
              - total_pnl: Total profit/loss
              - final_capital: Final account balance
              - return_pct: Total return percentage
              - stop_loss_exits: Number of trades closed by stop loss
              - take_profit_exits: Number of trades closed by take profit
              - signal_exits: Number of trades closed by EMA crossover signal
    """
    
    trades = []
    position = None  # None, 'long'
    entry_price = None
    entry_date = None
    capital = initial_capital
    
    # Track exit reasons
    stop_loss_exits = 0
    take_profit_exits = 0
    signal_exits = 0
    
    for idx, row in df.iterrows():
        current_price = row['close']
        high_price = row['high']
        low_price = row['low']
        signal = row['signal']
        
        # If we're in a position, check for stop loss / take profit FIRST
        if position == 'long':
            exit_triggered = False
            exit_price = None
            exit_reason = None
            
            # Check Stop Loss (did price drop below our stop?)
            if stop_loss_pct is not None:
                stop_price = entry_price * (1 - stop_loss_pct)
                if low_price <= stop_price:
                    exit_triggered = True
                    exit_price = stop_price  # Assume we got filled at stop price
                    exit_reason = 'stop_loss'
                    stop_loss_exits += 1
            
            # Check Take Profit (did price rise above our target?)
            if take_profit_pct is not None and not exit_triggered:
                target_price = entry_price * (1 + take_profit_pct)
                if high_price >= target_price:
                    exit_triggered = True
                    exit_price = target_price  # Assume we got filled at target price
                    exit_reason = 'take_profit'
                    take_profit_exits += 1
            
            # Check EMA Crossover Exit Signal (only if SL/TP not triggered)
            if not exit_triggered and signal == -1 and row['crossover']:
                exit_triggered = True
                exit_price = current_price
                exit_reason = 'signal'
                signal_exits += 1
            
            # Execute exit if triggered
            if exit_triggered:
                pnl = (exit_price - entry_price) * shares
                pnl_pct = (exit_price / entry_price - 1) * 100
                
                trades.append({
                    'entry_date': entry_date,
                    'exit_date': idx,
                    'entry_price': entry_price,
                    'exit_price': exit_price,
                    'shares': shares,
                    'pnl': pnl,
                    'pnl_pct': pnl_pct,
                    'exit_reason': exit_reason
                })
                
                # Update capital
                capital += pnl
                
                position = None
                entry_price = None
                entry_date = None
        
        # Entry signal: when signal changes from -1 or 0 to 1 (and not already in position)
        if position is None and signal == 1 and row['crossover']:
            position = 'long'
            entry_price = current_price
            shares = int(capital * position_pct / entry_price)
            entry_date = idx
    
    # Calculate statistics
    results = {
        'total_trades': len(trades),
        'win_rate': 0,
        'avg_win': 0,
        'avg_loss': 0,
        'total_pnl': 0,
        'final_capital': initial_capital,
        'return_pct': 0,
        'stop_loss_exits': stop_loss_exits,
        'take_profit_exits': take_profit_exits,
        'signal_exits': signal_exits
    }
    
    if len(trades) > 0:
        # Separate winning and losing trades
        winning_trades = [t for t in trades if t['pnl'] > 0]
        losing_trades = [t for t in trades if t['pnl'] < 0]
        
        # Calculate metrics
        results['win_rate'] = (len(winning_trades) / len(trades)) * 100
        results['avg_win'] = sum([t['pnl'] for t in winning_trades]) / len(winning_trades) if winning_trades else 0
        results['avg_loss'] = sum([t['pnl'] for t in losing_trades]) / len(losing_trades) if losing_trades else 0
        results['total_pnl'] = sum([t['pnl'] for t in trades])
        results['final_capital'] = initial_capital + results['total_pnl']
        results['return_pct'] = (results['total_pnl'] / initial_capital) * 100
    
    # Store trades for plotting
    results['trades'] = trades
    
    return results


def plot_strategy(df, trades, symbol, ema_fast=8, ema_slow=21, stop_loss_pct=None, take_profit_pct=None):
    """
    Create and save a chart with price, EMAs, and trade markers.
    
    Args:
        df (pd.DataFrame): DataFrame with 'close', 'ema_fast', 'ema_slow' columns
        trades (list): List of trade dictionaries from run_backtest
        symbol (str): Stock symbol for the title
        ema_fast (int): Fast EMA period for title
        ema_slow (int): Slow EMA period for title
        stop_loss_pct (float): Stop loss % for title (optional)
        take_profit_pct (float): Take profit % for title (optional)
    
    Returns:
        None (saves chart to results/ folder)
    """
    
    # Reset index to handle Alpaca's multi-index format
    df_plot = df.reset_index()
    
    # Find the timestamp column (might be 'timestamp' or 'index' after reset)
    time_col = 'timestamp' if 'timestamp' in df_plot.columns else df_plot.columns[0]
    
    plt.figure(figsize=(16, 8))
    
    # Plot price and EMAs
    plt.plot(df_plot[time_col], df_plot['close'], label=f'{symbol} Price', linewidth=2, color='black', alpha=0.7)
    plt.plot(df_plot[time_col], df_plot['ema_fast'], label=f'EMA {ema_fast}', linewidth=1.5, color='blue', alpha=0.8)
    plt.plot(df_plot[time_col], df_plot['ema_slow'], label=f'EMA {ema_slow}', linewidth=1.5, color='red', alpha=0.8)
    
    # Plot buy/sell signals with color coding for exit reason
    for i, trade in enumerate(trades):
        # Extract just the timestamp if it's a tuple (symbol, timestamp)
        entry_date = trade['entry_date'][1] if isinstance(trade['entry_date'], tuple) else trade['entry_date']
        exit_date = trade['exit_date'][1] if isinstance(trade['exit_date'], tuple) else trade['exit_date']
        entry_price = trade['entry_price']
        exit_price = trade['exit_price']
        exit_reason = trade.get('exit_reason', 'signal')
        
        # Buy marker (green triangle up)
        plt.scatter(entry_date, entry_price, color='green', marker='^', s=200, zorder=5, label='Buy' if i == 0 else '')
        
        # Sell marker - color based on exit reason
        if exit_reason == 'stop_loss':
            marker_color = 'red'
            marker_label = 'Stop Loss' if i == 0 else ''
        elif exit_reason == 'take_profit':
            marker_color = 'gold'
            marker_label = 'Take Profit' if i == 0 else ''
        else:
            marker_color = 'blue'
            marker_label = 'Signal Exit' if i == 0 else ''
        
        plt.scatter(exit_date, exit_price, color=marker_color, marker='v', s=200, zorder=5, label=marker_label if i == 0 or (i > 0 and exit_reason != trades[0].get('exit_reason', 'signal')) else '')
    
    # Build title
    title = f'{symbol} - EMA {ema_fast}/{ema_slow} Crossover'
    if stop_loss_pct is not None or take_profit_pct is not None:
        sl_str = f"SL:{stop_loss_pct*100:.0f}%" if stop_loss_pct else "No SL"
        tp_str = f"TP:{take_profit_pct*100:.0f}%" if take_profit_pct else "No TP"
        title += f' ({sl_str}, {tp_str})'
    
    # Formatting
    plt.title(title, fontsize=16, fontweight='bold')
    plt.xlabel('Date', fontsize=12)
    plt.ylabel('Price ($)', fontsize=12)
    plt.legend(loc='best', fontsize=10)
    plt.grid(True, alpha=0.3)
    plt.xticks(rotation=45)
    plt.tight_layout()
    
    # Save figure
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    sl_tag = f"_SL{int(stop_loss_pct*100)}" if stop_loss_pct else ""
    tp_tag = f"_TP{int(take_profit_pct*100)}" if take_profit_pct else ""
    filename = f"results/backtest_{symbol}_EMA{ema_fast}_{ema_slow}{sl_tag}{tp_tag}_{timestamp}.png"
    plt.savefig(filename, dpi=100, bbox_inches='tight')
    print(f"Chart saved to: {filename}")
    plt.close()
