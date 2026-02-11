"""
OVT Strategy (Oliver Velez Trading) — Backtrader Implementation
================================================================
Based on Oliver Velez's intraday methodology using:
  - 2-minute bars
  - SMA 20 (short-term trend) and SMA 200 (long-term trend)
  - Narrow State vs Wide State detection
  - Elephant Bars (momentum confirmation)
  - Color Game (candle color sequences)
  - First 20 minutes of market open focus

STRATEGY RULES (simplified for algorithmic backtesting):

  NARROW STATE:
    SMA 20 and SMA 200 are close together (within 1.5% of each other).
    This means the market is undecided — a breakout is coming.
    We WAIT for a directional signal.

  WIDE STATE:
    SMA 20 and SMA 200 are far apart (more than 2% apart).
    The trend is established — we trade WITH the trend.

  ELEPHANT BAR:
    A candle whose body (open-to-close range) is significantly larger
    than the average candle body over the lookback period.
    This signals strong momentum / conviction.
    - Bullish elephant: close > open, body > 1.5x average body
    - Bearish elephant: close < open, body > 1.5x average body

  COLOR GAME:
    Consecutive same-color candles signal momentum:
    - 3+ green candles in a row = bullish momentum building
    - 3+ red candles in a row = bearish momentum building
    A color change AFTER a run can signal a reversal.

  ENTRY RULES:
    LONG entry when ALL of these are true:
      1. Price is above SMA 20
      2. SMA 20 is above SMA 200 (or narrow state breaking up)
      3. Elephant bar appears (bullish) OR 3+ green candles
      4. Within first 90 minutes of market open (9:30 AM - 11:00 AM ET)

    SHORT entry (if enabled) when ALL are true:
      1. Price is below SMA 20
      2. SMA 20 is below SMA 200 (or narrow state breaking down)
      3. Elephant bar appears (bearish) OR 3+ red candles
      4. Within first 90 minutes of market open

  EXIT RULES:
    - Stop Loss: below the low of the elephant bar (or 0.5% default)
    - Take Profit: 2:1 reward-to-risk ratio
    - Time exit: close all positions by 3:30 PM ET (no overnight holds)
    - Signal exit: opposite elephant bar or color game reversal

HOW TO RUN:
    cd /Users/raqueljoya/Trading2026/Backtesting_repo
    source venv/bin/activate
    python3 run_backtest_ovt.py
"""

import backtrader as bt
from datetime import time as dtime


class OVTStrategy(bt.Strategy):
    """
    Oliver Velez Trading Strategy — Backtrader implementation.
    Designed for 2-minute intraday bars.
    """
    
    params = (
        # Moving Averages
        ('sma_short', 20),          # Short-term SMA period
        ('sma_long', 200),          # Long-term SMA period
        
        # Narrow/Wide State
        ('narrow_pct', 0.015),      # SMA gap < 1.5% = narrow state
        ('wide_pct', 0.02),         # SMA gap > 2.0% = wide state
        
        # Elephant Bar Detection
        ('elephant_lookback', 20),  # Bars to average for elephant detection
        ('elephant_factor', 1.5),   # Body must be 1.5x average to qualify
        ('elephant_body_pct', 0.60),# Body must be 60%+ of total candle range
        
        # Color Game
        ('color_run_length', 3),    # Consecutive same-color bars for signal
        
        # Risk Management
        ('stop_loss_pct', 0.005),   # 0.5% default stop loss
        ('reward_risk_ratio', 2.0), # 2:1 take profit ratio
        ('risk_pct', 0.10),         # 10% of portfolio per trade
        
        # Time Filters (ET hours — adjust if your data is in different TZ)
        ('trade_start', dtime(9, 30)),   # Market open
        ('trade_end', dtime(11, 0)),     # Stop entering after 11:00 AM
        ('close_time', dtime(15, 30)),   # Close all by 3:30 PM
        
        # Mode
        ('allow_short', False),     # Set True to enable short selling
    )

    def __init__(self):
        # Moving Averages
        self.sma20 = bt.indicators.SMA(self.data.close, period=self.params.sma_short)
        self.sma200 = bt.indicators.SMA(self.data.close, period=self.params.sma_long)
        
        # Track state
        self.entry_price = None
        self.stop_price = None
        self.target_price = None
        self.trade_count = 0
        self.entry_reason = ""
        
        # For elephant bar calculation
        self.avg_body_size = 0
        self.body_history = []
        
        # For color game
        self.color_streak = 0  # positive = green streak, negative = red streak
        
        # Stats tracking
        self.long_entries = 0
        self.short_entries = 0
        self.elephant_entries = 0
        self.color_game_entries = 0
        self.time_exits = 0
        self.sl_exits = 0
        self.tp_exits = 0
        self.signal_exits = 0

    def get_market_state(self):
        """Determine if we're in narrow or wide state."""
        if len(self.sma200) == 0 or self.sma200[0] == 0:
            return 'unknown'
        
        gap = abs(self.sma20[0] - self.sma200[0]) / self.sma200[0]
        
        if gap < self.params.narrow_pct:
            return 'narrow'
        elif gap >= self.params.wide_pct:
            return 'wide'
        else:
            return 'transition'

    def is_elephant_bar(self, bar_index=0):
        """
        Check if the current bar is an elephant bar.
        Returns: 'bullish', 'bearish', or None
        """
        if len(self.body_history) < self.params.elephant_lookback:
            return None
        
        # Current bar measurements
        open_price = self.data.open[bar_index]
        close_price = self.data.close[bar_index]
        high_price = self.data.high[bar_index]
        low_price = self.data.low[bar_index]
        
        body = abs(close_price - open_price)
        total_range = high_price - low_price
        
        if total_range == 0:
            return None
        
        body_pct = body / total_range
        
        # Check elephant criteria
        avg_body = sum(self.body_history[-self.params.elephant_lookback:]) / self.params.elephant_lookback
        
        if avg_body == 0:
            return None
        
        is_large = body > (avg_body * self.params.elephant_factor)
        is_full = body_pct >= self.params.elephant_body_pct
        
        if is_large and is_full:
            if close_price > open_price:
                return 'bullish'
            else:
                return 'bearish'
        
        return None

    def update_color_streak(self):
        """Track consecutive same-color candles."""
        if self.data.close[0] > self.data.open[0]:
            # Green candle
            if self.color_streak > 0:
                self.color_streak += 1
            else:
                self.color_streak = 1
        elif self.data.close[0] < self.data.open[0]:
            # Red candle
            if self.color_streak < 0:
                self.color_streak -= 1
            else:
                self.color_streak = -1
        # Doji (open == close): don't change streak

    def is_trading_hours(self):
        """Check if current time is within trading window."""
        current_time = self.data.datetime.time()
        return self.params.trade_start <= current_time <= self.params.trade_end

    def is_close_time(self):
        """Check if it's time to close all positions."""
        current_time = self.data.datetime.time()
        return current_time >= self.params.close_time

    def next(self):
        """Called on every new bar — core strategy logic."""
        
        # Need enough data for SMA 200
        if len(self.data) < self.params.sma_long + 5:
            return
        
        # Update body history for elephant bar detection
        body = abs(self.data.close[0] - self.data.open[0])
        self.body_history.append(body)
        
        # Update color streak
        self.update_color_streak()
        
        # Get market state
        state = self.get_market_state()
        
        # Detect elephant bar
        elephant = self.is_elephant_bar()
        
        # ---- POSITION MANAGEMENT ----
        if self.position:
            # Check time exit first
            if self.is_close_time():
                pnl = self.data.close[0] - self.entry_price if self.entry_price else 0
                emoji = "🟢" if pnl > 0 else "🔴"
                print(f"  {emoji} TIME EXIT | {self.data.datetime.date(0)} {self.data.datetime.time(0)} | "
                      f"Price: ${self.data.close[0]:.2f} | P&L: ${pnl:.2f} | Reason: END OF DAY")
                self.close()
                self.time_exits += 1
                self.entry_price = None
                self.stop_price = None
                self.target_price = None
                return
            
            # Check stop loss
            if self.stop_price and self.position.size > 0:
                if self.data.low[0] <= self.stop_price:
                    print(f"  🔴 STOP LOSS | {self.data.datetime.date(0)} {self.data.datetime.time(0)} | "
                          f"Stop: ${self.stop_price:.2f}")
                    self.close()
                    self.sl_exits += 1
                    self.entry_price = None
                    self.stop_price = None
                    self.target_price = None
                    return
            
            # Check take profit
            if self.target_price and self.position.size > 0:
                if self.data.high[0] >= self.target_price:
                    print(f"  🟢 TAKE PROFIT | {self.data.datetime.date(0)} {self.data.datetime.time(0)} | "
                          f"Target: ${self.target_price:.2f}")
                    self.close()
                    self.tp_exits += 1
                    self.entry_price = None
                    self.stop_price = None
                    self.target_price = None
                    return
            
            # Check signal exit (opposite elephant bar)
            if self.position.size > 0 and elephant == 'bearish':
                print(f"  🔴 SIGNAL EXIT | {self.data.datetime.date(0)} {self.data.datetime.time(0)} | "
                      f"Bearish elephant bar detected")
                self.close()
                self.signal_exits += 1
                self.entry_price = None
                self.stop_price = None
                self.target_price = None
                return
            
            if self.position.size < 0 and elephant == 'bullish':
                print(f"  🟢 SIGNAL EXIT | {self.data.datetime.date(0)} {self.data.datetime.time(0)} | "
                      f"Bullish elephant bar detected")
                self.close()
                self.signal_exits += 1
                self.entry_price = None
                self.stop_price = None
                self.target_price = None
                return
        
        # ---- ENTRY LOGIC ----
        if not self.position and self.is_trading_hours():
            
            # ---- LONG ENTRY ----
            long_signal = False
            reason = ""
            
            # Condition 1: Price above SMA 20
            price_above_sma20 = self.data.close[0] > self.sma20[0]
            
            # Condition 2: SMA 20 above SMA 200 (trending up) OR narrow state
            trend_up = self.sma20[0] > self.sma200[0]
            breaking_up = (state == 'narrow' and self.data.close[0] > self.sma20[0] 
                          and self.data.close[0] > self.sma200[0])
            
            if price_above_sma20 and (trend_up or breaking_up):
                # Check for elephant bar trigger
                if elephant == 'bullish':
                    long_signal = True
                    reason = f"ELEPHANT BAR ({state} state)"
                    self.elephant_entries += 1
                
                # Check for color game trigger (3+ green candles)
                elif self.color_streak >= self.params.color_run_length:
                    long_signal = True
                    reason = f"COLOR GAME ({self.color_streak} green bars, {state} state)"
                    self.color_game_entries += 1
            
            if long_signal:
                # Position sizing
                portfolio_value = self.broker.getvalue()
                position_value = portfolio_value * self.params.risk_pct
                size = int(position_value / self.data.close[0])
                
                if size > 0:
                    self.buy(size=size)
                    self.entry_price = self.data.close[0]
                    
                    # Set stop loss and take profit
                    risk = self.entry_price * self.params.stop_loss_pct
                    self.stop_price = self.entry_price - risk
                    self.target_price = self.entry_price + (risk * self.params.reward_risk_ratio)
                    self.entry_reason = reason
                    self.long_entries += 1
                    
                    print(f"  🟢 LONG  | {self.data.datetime.date(0)} {self.data.datetime.time(0)} | "
                          f"Price: ${self.entry_price:.2f} | Shares: {size} | "
                          f"SL: ${self.stop_price:.2f} | TP: ${self.target_price:.2f} | "
                          f"{reason}")
            
            # ---- SHORT ENTRY (if enabled) ----
            if self.params.allow_short and not long_signal:
                short_signal = False
                reason = ""
                
                price_below_sma20 = self.data.close[0] < self.sma20[0]
                trend_down = self.sma20[0] < self.sma200[0]
                breaking_down = (state == 'narrow' and self.data.close[0] < self.sma20[0]
                                and self.data.close[0] < self.sma200[0])
                
                if price_below_sma20 and (trend_down or breaking_down):
                    if elephant == 'bearish':
                        short_signal = True
                        reason = f"ELEPHANT BAR bearish ({state} state)"
                        self.elephant_entries += 1
                    
                    elif self.color_streak <= -self.params.color_run_length:
                        short_signal = True
                        reason = f"COLOR GAME ({abs(self.color_streak)} red bars, {state} state)"
                        self.color_game_entries += 1
                
                if short_signal:
                    portfolio_value = self.broker.getvalue()
                    position_value = portfolio_value * self.params.risk_pct
                    size = int(position_value / self.data.close[0])
                    
                    if size > 0:
                        self.sell(size=size)
                        self.entry_price = self.data.close[0]
                        
                        risk = self.entry_price * self.params.stop_loss_pct
                        self.stop_price = self.entry_price + risk
                        self.target_price = self.entry_price - (risk * self.params.reward_risk_ratio)
                        self.entry_reason = reason
                        self.short_entries += 1
                        
                        print(f"  🔴 SHORT | {self.data.datetime.date(0)} {self.data.datetime.time(0)} | "
                              f"Price: ${self.entry_price:.2f} | Shares: {size} | "
                              f"SL: ${self.stop_price:.2f} | TP: ${self.target_price:.2f} | "
                              f"{reason}")

    def stop(self):
        """Called when backtest is finished — print custom stats."""
        print(f"\n  --- OVT STRATEGY STATS ---")
        print(f"  Long Entries:      {self.long_entries}")
        print(f"  Short Entries:     {self.short_entries}")
        print(f"  Elephant Triggers: {self.elephant_entries}")
        print(f"  Color Game Triggers: {self.color_game_entries}")
        print(f"  ---")
        print(f"  Stop Loss Exits:   {self.sl_exits}")
        print(f"  Take Profit Exits: {self.tp_exits}")
        print(f"  Time Exits (EOD):  {self.time_exits}")
        print(f"  Signal Exits:      {self.signal_exits}")
