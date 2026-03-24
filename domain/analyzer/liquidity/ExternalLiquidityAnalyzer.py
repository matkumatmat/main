"""
External Liquidity Analyzer - Swing highs/lows outside range.

Detects external liquidity pools (swing highs/lows) that sit outside
the current trading range - prime targets for institutional sweeps.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class ExternalLiquidityAnalyzer(BaseAnalyzer):
    """
    Detect external liquidity pools (swing highs/lows outside range).

    External liquidity = Swing highs/lows that sit outside current trading range.
    These are prime targets for liquidity raids before reversals.

    Output format:
    [
        {
            'type': 'external_high',     # 'external_high' or 'external_low'
            'price': 65500.0,            # Liquidity level
            'ts': pd.Timestamp,          # Swing point timestamp
            'strength': 'major',         # 'minor' or 'major'
            'is_swept': False,           # Whether liquidity was taken
            'sweep_ts': None,            # Sweep timestamp if swept
            'distance_from_range': 150.0 # Pips outside current range
        },
        ...
    ]
    """

    def __init__(
        self,
        lookback_bars: int = 100,
        min_distance_pips: float = 20.0,
        use_swing_points: bool = True
    ):
        """
        Initialize ExternalLiquidityAnalyzer.

        Args:
            lookback_bars: Lookback period for range detection (default: 100)
            min_distance_pips: Minimum distance outside range to qualify (default: 20 pips)
            use_swing_points: Use swing points or simple highs/lows (default: True)
        """
        self.lookback_bars = lookback_bars
        self.min_distance_pips = min_distance_pips
        self.use_swing_points = use_swing_points

        config = {
            'lookback_bars': lookback_bars,
            'min_distance_pips': min_distance_pips,
            'use_swing_points': use_swing_points
        }
        super().__init__(**config)

    def analyze(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Detect external liquidity levels.

        Args:
            df: Processed DataFrame with OHLCV data
            swing_points: Optional swing points from SwingPointAnalyzer

        Returns:
            List of external liquidity events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'ts']
        self._validate_required_columns(df, required)

        if self.use_swing_points and swing_points:
            events = self._detect_from_swings(df, swing_points)
        else:
            events = self._detect_simple(df)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            external_highs=len([e for e in events if e['type'] == 'external_high']),
            external_lows=len([e for e in events if e['type'] == 'external_low'])
        )

        return events

    def _detect_from_swings(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect external liquidity from swing points."""
        events = []

        # Calculate current trading range
        recent_df = df.tail(self.lookback_bars)
        range_high = recent_df['high'].max()
        range_low = recent_df['low'].min()

        for swing in swing_points:
            swing_price = swing['price']
            swing_type = swing['type']

            # Check if swing high is outside range
            if swing_type in ['HH', 'LH', 'High']:
                distance = swing_price - range_high

                if distance >= self.min_distance_pips:
                    events.append({
                        'type': 'external_high',
                        'price': swing_price,
                        'ts': swing['ts'],
                        'strength': swing.get('structure_level', 'minor'),
                        'is_swept': False,
                        'sweep_ts': None,
                        'distance_from_range': distance
                    })

            # Check if swing low is outside range
            elif swing_type in ['HL', 'LL', 'Low']:
                distance = range_low - swing_price

                if distance >= self.min_distance_pips:
                    events.append({
                        'type': 'external_low',
                        'price': swing_price,
                        'ts': swing['ts'],
                        'strength': swing.get('structure_level', 'minor'),
                        'is_swept': False,
                        'sweep_ts': None,
                        'distance_from_range': distance
                    })

        return events

    def _detect_simple(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Simple detection without swing points - use rolling highs/lows."""
        events = []

        for i in range(self.lookback_bars, len(df)):
            # Current range
            range_df = df.iloc[i - self.lookback_bars:i]
            range_high = range_df['high'].max()
            range_low = range_df['low'].min()

            current_high = df['high'].iloc[i]
            current_low = df['low'].iloc[i]
            current_ts = df['ts'].iloc[i]

            # Check for external high
            if current_high > range_high + self.min_distance_pips:
                events.append({
                    'type': 'external_high',
                    'price': current_high,
                    'ts': current_ts,
                    'strength': 'minor',
                    'is_swept': False,
                    'sweep_ts': None,
                    'distance_from_range': current_high - range_high
                })

            # Check for external low
            if current_low < range_low - self.min_distance_pips:
                events.append({
                    'type': 'external_low',
                    'price': current_low,
                    'ts': current_ts,
                    'strength': 'minor',
                    'is_swept': False,
                    'sweep_ts': None,
                    'distance_from_range': range_low - current_low
                })

        return events
