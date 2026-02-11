# Trading Backtest Lab

A Python-based trading strategy backtest framework using Alpaca's paper trading API. This project allows you to test and evaluate stock trading strategies against historical market data.

## Project Overview

Trading Backtest Lab provides tools to:

- Test technical analysis strategies (EMA Crossover, and more)- Fetch historical price data from Alpaca

## Strategies Included- Visualize strategy performance with price charts and trade markers- Calculate performance metrics (win rate, P&L, return %)- Simulate trades with realistic entry/exit signals

1. **EMA Crossover** - A simple mean reversion strategy using dual exponential moving averages
   - Fast EMA (default 8-period) and Slow EMA (default 21-period)

   - Generates buy signals when fast EMA crosses above slow EMA

   - Generates sell signals when fast EMA crosses below slow EMA

2. **OVT Strategy** (Placeholder)
   - Oliver Velez Trading strategy template

   - Designed for 2-minute bars with 20/200 SMA

   - TODO: Implement narrow state detection, elephant bars, and color game logic - Focuses on first 20 minutes of market open

## Setup Instructions

### 1. Clone the Repository

git clone <repository_url>```bash

````cd Backtesting_repo

































































































































This software is for educational and research purposes only. Trading stocks involves substantial risk of loss. Past performance does not guarantee future results. Always consult with a financial advisor before making investment decisions.## DisclaimerThis project is provided as-is for educational purposes.## License- [ ] Walk-forward analysis and Monte Carlo simulations- [ ] Live trading capability with Alpaca API- [ ] Optimization framework for parameter tuning- [ ] More technical indicators (RSI, MACD, Bollinger Bands)- [ ] Risk management with stop-loss/take-profit- [ ] Multiple timeframe analysis## Future Enhancements```========================================Return: 1.62%Final Capital: $101,620.00Total P&L: $1,620.00Avg Loss: -$150.25Avg Win: $285.50Win Rate: 58.33%Total Trades: 12----------------------------------------Period: Feb 2025 - Feb 2026Strategy: EMA 8/21 CrossoverSymbol: AMD========================================BACKTEST RESULTS========================================```## Example Output- Always paper trade before risking real capital- Past performance does not guarantee future results- Historical backtests don't account for slippage, commissions, or gaps🔍 **Backtesting Limitations**: 📊 **Paper Trading**: This project uses Alpaca's paper trading API by default - no real money is at risk.- The file is already in `.gitignore` but please double-check before pushing.⚠️ **Security**: Never commit `config.py` to GitHub! It contains your API credentials.## Important Notes```    └── .gitkeep            # Output folder for charts and reports└── results/│   └── data_fetcher.py     # Alpaca API integration│   ├── __init__.py├── utils/│   └── ovt_strategy.py     # OVT strategy placeholder│   ├── ema_crossover.py    # EMA crossover strategy implementation│   ├── __init__.py├── strategies/├── run_backtest.py         # Main backtest runner├── config.py               # API configuration (never commit!)├── .gitignore              # Git ignore patterns├── requirements.txt          # Python dependencies├── README.md                 # This fileBacktesting_repo/```## Project Structure   - Sell signals (red triangles ▼)   - Buy signals (green triangles ▲)   - Slow EMA (red line)   - Fast EMA (blue line)   - Price action (black line)2. **Performance Chart** - Saved to `results/` folder showing:1. **Console Summary** - Trade statistics and performance metricsThe backtest generates:## Output```INITIAL_CAPITAL = 100000 # Starting capital for backtestEMA_SLOW = 21            # Slow EMA periodEMA_FAST = 8             # Fast EMA periodSYMBOL = "AMD"           # Change to any stock symbol```pythonYou can modify the backtest parameters in `run_backtest.py`:## Configuration```python run_backtest.py```bash### 6. Run the BacktestYou can get free API credentials at: https://alpaca.markets```ALPACA_BASE_URL = "https://paper-api.alpaca.markets"ALPACA_SECRET_KEY = "your_actual_secret_key_here"ALPACA_API_KEY = "your_actual_api_key_here"```pythonEdit `config.py` and replace the placeholder values with your actual Alpaca API keys:### 5. Configure Alpaca API Credentials```pip install -r requirements.txt```bash### 4. Install Dependencies```venv\Scripts\activate```bash**On Windows:**```source venv/bin/activate```bash**On macOS/Linux:**### 3. Activate Virtual Environment```python -m venv venv```bash### 2. Create Virtual Environment
````

```

```
