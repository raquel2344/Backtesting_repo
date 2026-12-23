"""
Data Fetcher Module
Connects to Alpaca API to fetch historical bars and account information.
"""

import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
from alpaca.trading.client import TradingClient
from datetime import datetime
import config


def get_historical_bars(symbol, timeframe, start_date, end_date):
    """
    Fetch historical OHLCV data from Alpaca API.
    
    Args:
        symbol (str): Stock symbol (e.g., "AAPL")
        timeframe (str): Bar timeframe (e.g., "1Day", "1Hour", "5Min")
        start_date (str or datetime): Start date for the period
        end_date (str or datetime): End date for the period
    
    Returns:
        pd.DataFrame: DataFrame with OHLCV data (Open, High, Low, Close, Volume)
                     Indexed by timestamp
    """
    try:
        # Initialize the data client
        client = StockHistoricalDataClient(
            api_key=config.ALPACA_API_KEY,
            secret_key=config.ALPACA_SECRET_KEY
        )
        
        # Convert string timeframe to TimeFrame object
        timeframe_map = {
            "1Min": TimeFrame.Minute,
            "5Min": TimeFrame(5, TimeFrameUnit.Minute),
            "15Min": TimeFrame(15, TimeFrameUnit.Minute),
            "1Hour": TimeFrame.Hour,
            "1Day": TimeFrame.Day,
            "1Week": TimeFrame.Week,
            "1Month": TimeFrame.Month
        }
        tf = timeframe_map.get(timeframe, TimeFrame.Day)
        
        # Create the request
        request_params = StockBarsRequest(
            symbol_or_symbols=[symbol],
            timeframe=tf,
            start=start_date,
            end=end_date
        )
        
        # Fetch the data
        bars = client.get_stock_bars(request_params)
        
        # Convert to DataFrame
        df = bars.df
        
        # Flatten multi-level columns if needed
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.droplevel(0)
        
        # Sort by index (timestamp)
        df = df.sort_index()
        
        return df
    
    except Exception as e:
        print(f"Error fetching historical bars for {symbol}: {e}")
        raise


def get_account_info():
    """
    Fetch account information from Alpaca API.
    
    Returns:
        dict: Account information including:
              - balance: Total account balance
              - buying_power: Available buying power
              - cash: Available cash
    """
    try:
        # Initialize the trading client
        client = TradingClient(
            api_key=config.ALPACA_API_KEY,
            secret_key=config.ALPACA_SECRET_KEY,
            paper=True  # Use paper trading
        )
        
        # Get account info
        account = client.get_account()
        
        account_info = {
            'balance': float(account.portfolio_value),
            'buying_power': float(account.buying_power),
            'cash': float(account.cash)
        }
        
        return account_info
    
    except Exception as e:
        print(f"Error fetching account info: {e}")
        raise
