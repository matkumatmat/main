"""
CISD Analyzer - Change in State of Delivery detection (MODULAR).

CISD = Early momentum shift indicator using BODY closes breaking BODY extremes.
Detects delivery change BEFORE CHoCH structure break.

Key differences from CHoCH:
- CISD: Body close breaks body extreme (earlier, less confirmation)
- CHoCH: Close/high breaks wick extreme (later, full structure)
"""

import pandas as pd
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class CISDAnalyzer(BaseAnalyzer):
    """
    Detect Change in State of Delivery (CISD) events.

    CISD occurs when:
    - Bullish CISD: Body close breaks ABOVE recent body high (in downtrend context)
    - Bearish CISD: Body close breaks BELOW recent body low (in uptrend context)

    This is weaker/earlier signal than CHoCH - uses body extremes not wick extremes.
    """

    def __init__(
        self,
        pivot_window: int = 5,
        lookback_swings: int = 2  # How many recent swings to consider
    ):
        self.pivot_window = pivot_window
        self.lookback_swings = lookback_swings

        config = {
            'pivot_window': pivot_window,
            'lookback_swings': lookback_swings
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        self._log_analysis_start(df)

        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = []
        df_len = len(df)

        current_trend = None

        # Track recent body extremes for delivery shift detection
        recent_body_lows = []  # For bullish CISD detection
        recent_body_highs = []  # For bearish CISD detection

        for i in range(df_len):
            current_ts = df['ts'].iloc[i]
            current_close = df['close'].iloc[i]

            # --- 1. DETECT SWING PIVOTS ---
            check_idx = i - self.pivot_window
            is_pivot_high = False
            is_pivot_low = False

            if check_idx >= self.pivot_window:
                is_pivot_high = True
                is_pivot_low = True

                check_high = df['high'].iloc[check_idx]
                check_low = df['low'].iloc[check_idx]

                # Pivot validation
                for j in range(check_idx - self.pivot_window, check_idx + self.pivot_window + 1):
                    if j != check_idx:
                        if df['high'].iloc[j] > check_high:
                            is_pivot_high = False
                        if df['low'].iloc[j] < check_low:
                            is_pivot_low = False

                # --- 2. TRACK BODY EXTREMES (not wick extremes) ---
                if is_pivot_low:
                    # Body low = min of open/close at this swing
                    body_low = min(df['open'].iloc[check_idx], df['close'].iloc[check_idx])

                    if current_trend == 'downtrend' or current_trend is None:
                        recent_body_lows.append({
                            'ts': df['ts'].iloc[check_idx],
                            'price': body_low
                        })
                        # Keep only recent swings
                        if len(recent_body_lows) > self.lookback_swings:
                            recent_body_lows.pop(0)

                        current_trend = 'downtrend'

                if is_pivot_high:
                    # Body high = max of open/close at this swing
                    body_high = max(df['open'].iloc[check_idx], df['close'].iloc[check_idx])

                    if current_trend == 'uptrend' or current_trend is None:
                        recent_body_highs.append({
                            'ts': df['ts'].iloc[check_idx],
                            'price': body_high
                        })
                        if len(recent_body_highs) > self.lookback_swings:
                            recent_body_highs.pop(0)

                        current_trend = 'uptrend'

            # --- 3. DETECT CISD (body close breaking body extremes) ---

            # Bullish CISD: In downtrend, close breaks above recent body high
            if current_trend == 'downtrend' and recent_body_lows:
                # Find highest body low from recent swings
                target = max(recent_body_lows, key=lambda x: x['price'])

                if current_close > target['price']:
                    events.append({
                        'type': 'bullish_cisd',
                        'start_ts': target['ts'],
                        'end_ts': current_ts,
                        'price': target['price'],
                        'direction': 'bullish'
                    })
                    current_trend = 'uptrend'  # Delivery shifted
                    recent_body_lows = []  # Clear

            # Bearish CISD: In uptrend, close breaks below recent body low
            elif current_trend == 'uptrend' and recent_body_highs:
                # Find lowest body high from recent swings
                target = min(recent_body_highs, key=lambda x: x['price'])

                if current_close < target['price']:
                    events.append({
                        'type': 'bearish_cisd',
                        'start_ts': target['ts'],
                        'end_ts': current_ts,
                        'price': target['price'],
                        'direction': 'bearish'
                    })
                    current_trend = 'downtrend'  # Delivery shifted
                    recent_body_highs = []  # Clear

        self._log_analysis_complete(events)
        return events
