"""
PinkPaper Automated Trading Bot
EMA 8/21 Crossover Strategy
Runs daily after market close to check for signals and execute trades.
"""

import os
from datetime import datetime, timedelta
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
import pandas as pd

# ============ CONFIGURATION ============
import config

# Symbols to trade
SYMBOLS = ["AMD", "QQQ"]

# Strategy parameters
EMA_FAST = 8
EMA_SLOW = 21

# Position sizing (percentage of portfolio per position)
POSITION_SIZE_PCT = 0.10  # 10% of portfolio per trade

# Logging
LOG_FILE = "trading_log.txt"
# ======================================


def log_message(message):
    """Log message to console and file."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {message}"
    print(log_entry)
    
    with open(LOG_FILE, "a") as f:
        f.write(log_entry + "\n")


def get_trading_client():
    """Initialize Alpaca trading client."""
    return TradingClient(
        api_key=config.ALPACA_API_KEY,
        secret_key=config.ALPACA_SECRET_KEY,
        paper=True  # Paper trading
    )


def get_data_client():
    """Initialize Alpaca data client."""
    return StockHistoricalDataClient(
        api_key=config.ALPACA_API_KEY,
        secret_key=config.ALPACA_SECRET_KEY
    )


def get_historical_data(data_client, symbol, days=50):
    """Fetch historical daily bars for EMA calculation."""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    
    request = StockBarsRequest(
        symbol_or_symbols=[symbol],
        timeframe=TimeFrame.Day,
        start=start_date,
        end=end_date
    )
    
    bars = data_client.get_stock_bars(request)
    df = bars.df
    
    # Handle multi-index
    if isinstance(df.index, pd.MultiIndex):
        df = df.reset_index(level=0, drop=True)
    
    return df.sort_index()


def calculate_ema_signal(df):
    """
    Calculate EMA crossover signal.
    Returns: 'BUY', 'SELL', or 'HOLD'
    """
    df = df.copy()
    
    # Calculate EMAs
    df['ema_fast'] = df['close'].ewm(span=EMA_FAST, adjust=False).mean()
    df['ema_slow'] = df['close'].ewm(span=EMA_SLOW, adjust=False).mean()
    
    # Get last two rows to detect crossover
    if len(df) < 2:
        return 'HOLD', None, None
    
    current = df.iloc[-1]
    previous = df.iloc[-2]
    
    current_fast = current['ema_fast']
    current_slow = current['ema_slow']
    previous_fast = previous['ema_fast']
    previous_slow = previous['ema_slow']
    
    # Detect crossover
    # BUY: Fast crosses above Slow (was below, now above)
    if previous_fast <= previous_slow and current_fast > current_slow:
        return 'BUY', current_fast, current_slow
    
    # SELL: Fast crosses below Slow (was above, now below)
    if previous_fast >= previous_slow and current_fast < current_slow:
        return 'SELL', current_fast, current_slow
    
    return 'HOLD', current_fast, current_slow


def get_account_info(trading_client):
    """Get account balance and buying power."""
    account = trading_client.get_account()
    return {
        'equity': float(account.equity),
        'buying_power': float(account.buying_power),
        'cash': float(account.cash)
    }


def get_position(trading_client, symbol):
    """Get current position for a symbol. Returns None if no position."""
    try:
        position = trading_client.get_open_position(symbol)
        return {
            'qty': float(position.qty),
            'market_value': float(position.market_value),
            'avg_entry_price': float(position.avg_entry_price),
            'unrealized_pl': float(position.unrealized_pl)
        }
    except Exception:
        return None


def calculate_shares_to_buy(trading_client, symbol, current_price):
    """Calculate number of shares to buy based on position sizing."""
    account = get_account_info(trading_client)
    position_value = account['equity'] * POSITION_SIZE_PCT
    shares = int(position_value / current_price)
    return max(1, shares)  # At least 1 share


def execute_buy(trading_client, symbol, qty):
    """Execute a market buy order."""
    try:
        order_request = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=OrderSide.BUY,
            time_in_force=TimeInForce.DAY
        )
        order = trading_client.submit_order(order_request)
        log_message(f"✅ BUY ORDER SUBMITTED: {qty} shares of {symbol} | Order ID: {order.id}")
        return order
    except Exception as e:
        log_message(f"❌ BUY ORDER FAILED for {symbol}: {e}")
        return None


def execute_sell(trading_client, symbol, qty):
    """Execute a market sell order."""
    try:
        order_request = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=OrderSide.SELL,
            time_in_force=TimeInForce.DAY
        )
        order = trading_client.submit_order(order_request)
        log_message(f"✅ SELL ORDER SUBMITTED: {qty} shares of {symbol} | Order ID: {order.id}")
        return order
    except Exception as e:
        log_message(f"❌ SELL ORDER FAILED for {symbol}: {e}")
        return None


def run_bot():
    """Main bot execution."""
    log_message("=" * 50)
    log_message("🤖 PinkPaper Trading Bot Started")
    log_message(f"Strategy: EMA {EMA_FAST}/{EMA_SLOW} Crossover")
    log_message(f"Symbols: {', '.join(SYMBOLS)}")
    log_message("=" * 50)
    
    # Initialize clients
    trading_client = get_trading_client()
    data_client = get_data_client()
    
    # Get account info
    account = get_account_info(trading_client)
    log_message(f"💰 Account Equity: ${account['equity']:,.2f}")
    log_message(f"💵 Buying Power: ${account['buying_power']:,.2f}")
    log_message("-" * 50)
    
    # Check each symbol
    for symbol in SYMBOLS:
        log_message(f"\n📊 Analyzing {symbol}...")
        
        try:
            # Get historical data
            df = get_historical_data(data_client, symbol)
            current_price = df['close'].iloc[-1]
            log_message(f"   Current Price: ${current_price:.2f}")
            
            # Calculate signal
            signal, ema_fast, ema_slow = calculate_ema_signal(df)
            log_message(f"   EMA {EMA_FAST}: ${ema_fast:.2f}")
            log_message(f"   EMA {EMA_SLOW}: ${ema_slow:.2f}")
            log_message(f"   Signal: {signal}")
            
            # Get current position
            position = get_position(trading_client, symbol)
            has_position = position is not None
            
            if has_position:
                log_message(f"   Current Position: {position['qty']} shares @ ${position['avg_entry_price']:.2f}")
                log_message(f"   Unrealized P&L: ${position['unrealized_pl']:.2f}")
            else:
                log_message(f"   Current Position: None")
            
            # Execute trades based on signal
            if signal == 'BUY' and not has_position:
                shares = calculate_shares_to_buy(trading_client, symbol, current_price)
                log_message(f"   🟢 BUY SIGNAL - Buying {shares} shares...")
                execute_buy(trading_client, symbol, shares)
                
            elif signal == 'SELL' and has_position:
                shares = int(position['qty'])
                log_message(f"   🔴 SELL SIGNAL - Selling {shares} shares...")
                execute_sell(trading_client, symbol, shares)
                
            elif signal == 'BUY' and has_position:
                log_message(f"   ⏸️ BUY signal but already in position - HOLDING")
                
            elif signal == 'SELL' and not has_position:
                log_message(f"   ⏸️ SELL signal but no position - SKIPPING")
                
            else:
                log_message(f"   ⏸️ No crossover detected - HOLDING")
                
        except Exception as e:
            log_message(f"   ❌ Error processing {symbol}: {e}")
    
    log_message("\n" + "=" * 50)
    log_message("🤖 Bot Run Complete")
    log_message("=" * 50 + "\n")


if __name__ == "__main__":
    run_bot()
