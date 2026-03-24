"""
Fibonacci Analyzer - Fibonacci retracement levels from swing points.

Detects Fibonacci retracement levels calculated from major swing high to swing low.
Key levels: 0%, 23.6%, 38.2%, 50%, 61.8%, 78.6%, 100% - act as support/resistance.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class FibonacciAnalyzer(BaseAnalyzer):
    """
    Detect Fibonacci retracement levels from swing points.

    Fibonacci levels = Price levels calculated from major swing moves.
    - Bullish retracement: From swing low to swing high
    - Bearish retracement: From swing high to swing low

    Common levels: 0%, 23.6%, 38.2%, 50%, 61.8%, 78.6%, 100%

    Output format:
    [
        {
            'type': 'fibonacci_retracement',
            'direction': 'bullish',        # 'bullish' or 'bearish'
            'swing_low_ts': pd.Timestamp,
            'swing_low_price': 65000.0,
            'swing_high_ts': pd.Timestamp,
            'swing_high_price': 66000.0,
            'swing_size_pips': 1000.0,
            'levels': {
                '0': 66000.0,              # 0% = swing high
                '23.6': 65764.0,           # 23.6% retracement
                '38.2': 65618.0,           # 38.2% retracement
                '50': 65500.0,             # 50% retracement
                '61.8': 65382.0,           # 61.8% retracement
                '78.6': 65214.0,           # 78.6% retracement
                '100': 65000.0             # 100% = swing low
            },
            'sd_levels': {                 # ICT Standard Deviation projections
                '-1SD': 64750.0,           # Below swing low (TP targets)
                '-2SD': 64500.0,
                '-2.5SD': 64375.0,
                '-4SD': 64000.0
            },
            'is_tested': False,
            'tested_level': None,
            'test_ts': None
        },
        ...
    ]
    """

    def __init__(
        self,
        fib_levels: List[float] = None,
        min_swing_pips: float = 100.0,
        lookback_swings: int = 3,
        calculate_ict_sd: bool = True,
        sd_multipliers: List[float] = None
    ):
        """
        Initialize FibonacciAnalyzer.

        Args:
            fib_levels: Fibonacci ratios (default: [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0])
            min_swing_pips: Minimum swing size (default: 100 pips)
            lookback_swings: Number of recent swings to analyze (default: 3)
            calculate_ict_sd: Calculate ICT Standard Deviation projections (default: True)
            sd_multipliers: SD multipliers for projections (default: [1, 2, 2.5, 4])
        """
        self.fib_levels = fib_levels or [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0]
        self.min_swing_pips = min_swing_pips
        self.lookback_swings = lookback_swings
        self.calculate_ict_sd = calculate_ict_sd
        self.sd_multipliers = sd_multipliers or [1, 2, 2.5, 4]

        config = {
            'fib_levels': self.fib_levels,
            'min_swing_pips': min_swing_pips,
            'lookback_swings': lookback_swings,
            'calculate_ict_sd': calculate_ict_sd,
            'sd_multipliers': self.sd_multipliers
        }
        super().__init__(**config)

    def analyze(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Detect Fibonacci retracement levels.

        Args:
            df: Processed DataFrame with OHLCV data
            swing_points: Optional swing points from SwingPointAnalyzer

        Returns:
            List of Fibonacci retracement events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'ts']
        self._validate_required_columns(df, required)

        if swing_points:
            events = self._detect_from_swings(df, swing_points)
        else:
            events = self._detect_simple(df)

        # Check for level tests
        events = self._check_level_tests(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['swing_low_ts'])

        self._log_analysis_complete(
            events,
            total_fibs=len(events),
            bullish=len([e for e in events if e['direction'] == 'bullish']),
            bearish=len([e for e in events if e['direction'] == 'bearish'])
        )

        return events

    def _detect_from_swings(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect Fibonacci levels from swing points."""
        events = []

        # Separate highs and lows
        swing_highs = [s for s in swing_points if s['type'] in ['HH', 'LH', 'High']]
        swing_lows = [s for s in swing_points if s['type'] in ['HL', 'LL', 'Low']]

        # Take most recent swings
        swing_highs = swing_highs[-self.lookback_swings:] if len(swing_highs) > self.lookback_swings else swing_highs
        swing_lows = swing_lows[-self.lookback_swings:] if len(swing_lows) > self.lookback_swings else swing_lows

        # Bullish retracement: From low to high
        for low in swing_lows:
            for high in swing_highs:
                # Only use high that comes after low
                if high['ts'] <= low['ts']:
                    continue

                swing_size = high['price'] - low['price']

                if swing_size >= self.min_swing_pips:
                    # Calculate Fibonacci levels
                    fib_levels_dict = {}
                    for ratio in self.fib_levels:
                        level_price = high['price'] - (swing_size * ratio)
                        fib_levels_dict[str(ratio * 100)] = level_price

                    # Calculate ICT Standard Deviation levels
                    sd_levels_dict = {}
                    if self.calculate_ict_sd:
                        sd_levels_dict = self._calculate_ict_sd_levels(
                            swing_size, low['price'], 'bullish'
                        )

                    events.append({
                        'type': 'fibonacci_retracement',
                        'direction': 'bullish',
                        'swing_low_ts': low['ts'],
                        'swing_low_price': low['price'],
                        'swing_high_ts': high['ts'],
                        'swing_high_price': high['price'],
                        'swing_size_pips': swing_size,
                        'levels': fib_levels_dict,
                        'sd_levels': sd_levels_dict,
                        'is_tested': False,
                        'tested_level': None,
                        'test_ts': None
                    })

        # Bearish retracement: From high to low
        for high in swing_highs:
            for low in swing_lows:
                # Only use low that comes after high
                if low['ts'] <= high['ts']:
                    continue

                swing_size = high['price'] - low['price']

                if swing_size >= self.min_swing_pips:
                    # Calculate Fibonacci levels
                    fib_levels_dict = {}
                    for ratio in self.fib_levels:
                        level_price = low['price'] + (swing_size * ratio)
                        fib_levels_dict[str(ratio * 100)] = level_price

                    # Calculate ICT Standard Deviation levels
                    sd_levels_dict = {}
                    if self.calculate_ict_sd:
                        sd_levels_dict = self._calculate_ict_sd_levels(
                            swing_size, high['price'], 'bearish'
                        )

                    events.append({
                        'type': 'fibonacci_retracement',
                        'direction': 'bearish',
                        'swing_low_ts': low['ts'],
                        'swing_low_price': low['price'],
                        'swing_high_ts': high['ts'],
                        'swing_high_price': high['price'],
                        'swing_size_pips': swing_size,
                        'levels': fib_levels_dict,
                        'sd_levels': sd_levels_dict,
                        'is_tested': False,
                        'tested_level': None,
                        'test_ts': None
                    })

        return events

    def _detect_simple(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Simple Fibonacci detection using rolling highs/lows."""
        events = []
        window = 20

        for i in range(window, len(df) - window):
            # Find local swing high and low in window
            window_df = df.iloc[i - window:i + window]

            swing_high_idx = window_df['high'].idxmax()
            swing_low_idx = window_df['low'].idxmin()

            swing_high = df.loc[swing_high_idx]
            swing_low = df.loc[swing_low_idx]

            swing_size = swing_high['high'] - swing_low['low']

            if swing_size < self.min_swing_pips:
                continue

            # Bullish: Low before high
            if swing_low['ts'] < swing_high['ts']:
                fib_levels_dict = {}
                for ratio in self.fib_levels:
                    level_price = swing_high['high'] - (swing_size * ratio)
                    fib_levels_dict[str(ratio * 100)] = level_price

                # Calculate ICT Standard Deviation levels
                sd_levels_dict = {}
                if self.calculate_ict_sd:
                    sd_levels_dict = self._calculate_ict_sd_levels(
                        swing_size, swing_low['low'], 'bullish'
                    )

                events.append({
                    'type': 'fibonacci_retracement',
                    'direction': 'bullish',
                    'swing_low_ts': swing_low['ts'],
                    'swing_low_price': swing_low['low'],
                    'swing_high_ts': swing_high['ts'],
                    'swing_high_price': swing_high['high'],
                    'swing_size_pips': swing_size,
                    'levels': fib_levels_dict,
                    'sd_levels': sd_levels_dict,
                    'is_tested': False,
                    'tested_level': None,
                    'test_ts': None
                })

            # Bearish: High before low
            else:
                fib_levels_dict = {}
                for ratio in self.fib_levels:
                    level_price = swing_low['low'] + (swing_size * ratio)
                    fib_levels_dict[str(ratio * 100)] = level_price

                # Calculate ICT Standard Deviation levels
                sd_levels_dict = {}
                if self.calculate_ict_sd:
                    sd_levels_dict = self._calculate_ict_sd_levels(
                        swing_size, swing_high['high'], 'bearish'
                    )

                events.append({
                    'type': 'fibonacci_retracement',
                    'direction': 'bearish',
                    'swing_low_ts': swing_low['ts'],
                    'swing_low_price': swing_low['low'],
                    'swing_high_ts': swing_high['ts'],
                    'swing_high_price': swing_high['high'],
                    'swing_size_pips': swing_size,
                    'levels': fib_levels_dict,
                    'sd_levels': sd_levels_dict,
                    'is_tested': False,
                    'tested_level': None,
                    'test_ts': None
                })

        return events

    def _check_level_tests(
        self,
        df: pd.DataFrame,
        fib_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if Fibonacci levels were tested by price."""
        tolerance = 5  # pips

        for fib in fib_events:
            swing_end_ts = fib['swing_high_ts'] if fib['direction'] == 'bullish' else fib['swing_low_ts']

            # Look for tests after swing completes
            future_df = df[df['ts'] > swing_end_ts]

            for _, row in future_df.iterrows():
                # Check each Fibonacci level
                for level_name, level_price in fib['levels'].items():
                    # Skip 0% and 100% levels
                    if level_name in ['0.0', '100.0']:
                        continue

                    # Check if price tested this level
                    if row['low'] - tolerance <= level_price <= row['high'] + tolerance:
                        fib['is_tested'] = True
                        fib['tested_level'] = level_name
                        fib['test_ts'] = row['ts']
                        break

                if fib['is_tested']:
                    break

        return fib_events

    def _calculate_ict_sd_levels(
        self,
        swing_size: float,
        base_price: float,
        direction: str
    ) -> Dict[str, float]:
        """
        Calculate ICT Standard Deviation projection levels.

        ICT Standard Deviation = Price targets projected BEYOND range extremes.
        Used for Take Profit targets in ICT methodology.

        For bullish: Project DOWN from swing low
        For bearish: Project UP from swing high

        Args:
            swing_size: Size of swing in pips
            base_price: Base price (swing_low for bullish, swing_high for bearish)
            direction: 'bullish' or 'bearish'

        Returns:
            Dictionary of SD levels
        """
        # Calculate standard deviation
        # ICT approximation: SD ≈ swing_size / 4
        std_dev = swing_size / 4

        sd_levels = {}

        if direction == 'bullish':
            # Project DOWN from swing low (TP targets below)
            for multiplier in self.sd_multipliers:
                level_name = f'-{multiplier}SD'
                level_price = base_price - (multiplier * std_dev)
                sd_levels[level_name] = level_price

        elif direction == 'bearish':
            # Project UP from swing high (TP targets above)
            for multiplier in self.sd_multipliers:
                level_name = f'+{multiplier}SD'
                level_price = base_price + (multiplier * std_dev)
                sd_levels[level_name] = level_price

        return sd_levels
