"""
Liquidity Void Analyzer - Areas with no liquidity (volume gaps).

Detects areas where price moved fast with low volume - liquidity voids.
Price tends to fill these voids later (similar to gaps).
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class LiquidityVoidAnalyzer(BaseAnalyzer):
    """
    Detect liquidity void zones.

    Liquidity void = Price area with very low volume / fast movement.
    Price tends to return to fill these voids (like magnets).

    Common in:
    - Fast breakouts
    - News events
    - Low liquidity sessions

    Output format:
    [
        {
            'type': 'void',
            'start_ts': pd.Timestamp,    # Void start timestamp
            'end_ts': pd.Timestamp,      # Void end timestamp
            'top': 65600.0,              # Top of void zone
            'bottom': 65400.0,           # Bottom of void zone
            'volume_avg': 1200.0,        # Average volume in void
            'normal_volume': 3500.0,     # Normal volume baseline
            'is_filled': False,          # Whether void was filled
            'fill_ts': None              # Fill timestamp if filled
        },
        ...
    ]
    """

    def __init__(
        self,
        volume_threshold_pct: float = 0.3,
        min_void_size_pips: float = 30.0,
        volume_ma_period: int = 20
    ):
        """
        Initialize LiquidityVoidAnalyzer.

        Args:
            volume_threshold_pct: Volume must be below X% of MA to qualify (default: 30%)
            min_void_size_pips: Minimum void size in pips (default: 30)
            volume_ma_period: Period for volume MA baseline (default: 20)
        """
        self.volume_threshold_pct = volume_threshold_pct
        self.min_void_size_pips = min_void_size_pips
        self.volume_ma_period = volume_ma_period

        config = {
            'volume_threshold_pct': volume_threshold_pct,
            'min_void_size_pips': min_void_size_pips,
            'volume_ma_period': volume_ma_period
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect liquidity void zones.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of liquidity void events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'volume', 'ts']
        self._validate_required_columns(df, required)

        # Calculate volume MA
        df = df.copy()
        df['volume_ma'] = df['volume'].rolling(window=self.volume_ma_period).mean()

        events = []
        current_void = None

        for i in range(self.volume_ma_period, len(df)):
            current_volume = df['volume'].iloc[i]
            volume_ma = df['volume_ma'].iloc[i]
            volume_threshold = volume_ma * self.volume_threshold_pct

            # Check if volume is low enough for void
            if current_volume < volume_threshold:
                if current_void is None:
                    # Start new void
                    current_void = {
                        'start_ts': df['ts'].iloc[i],
                        'start_idx': i,
                        'top': df['high'].iloc[i],
                        'bottom': df['low'].iloc[i],
                        'volumes': [current_volume],
                        'normal_volume': volume_ma
                    }
                else:
                    # Extend existing void
                    current_void['top'] = max(current_void['top'], df['high'].iloc[i])
                    current_void['bottom'] = min(current_void['bottom'], df['low'].iloc[i])
                    current_void['volumes'].append(current_volume)
            else:
                # End of void
                if current_void is not None:
                    # Calculate void size
                    void_size = current_void['top'] - current_void['bottom']

                    # Check if void is large enough
                    if void_size >= self.min_void_size_pips:
                        events.append({
                            'type': 'void',
                            'start_ts': current_void['start_ts'],
                            'end_ts': df['ts'].iloc[i - 1],
                            'top': current_void['top'],
                            'bottom': current_void['bottom'],
                            'volume_avg': np.mean(current_void['volumes']),
                            'normal_volume': current_void['normal_volume'],
                            'is_filled': False,
                            'fill_ts': None
                        })

                    current_void = None

        # Check for unfilled voids at end
        if current_void is not None:
            void_size = current_void['top'] - current_void['bottom']
            if void_size >= self.min_void_size_pips:
                events.append({
                    'type': 'void',
                    'start_ts': current_void['start_ts'],
                    'end_ts': df['ts'].iloc[-1],
                    'top': current_void['top'],
                    'bottom': current_void['bottom'],
                    'volume_avg': np.mean(current_void['volumes']),
                    'normal_volume': current_void['normal_volume'],
                    'is_filled': False,
                    'fill_ts': None
                })

        # Check if voids were filled later
        events = self._check_void_fills(df, events)

        self._log_analysis_complete(
            events,
            total_voids=len(events),
            filled_voids=len([e for e in events if e['is_filled']])
        )

        return events

    def _check_void_fills(
        self,
        df: pd.DataFrame,
        voids: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if voids were filled by later price action."""
        for void in voids:
            void_end_ts = void['end_ts']
            void_top = void['top']
            void_bottom = void['bottom']
            void_midpoint = (void_top + void_bottom) / 2

            # Look for price returning to void after it ended
            future_df = df[df['ts'] > void_end_ts]

            for _, row in future_df.iterrows():
                # Check if price filled into void zone
                if row['low'] <= void_midpoint <= row['high']:
                    void['is_filled'] = True
                    void['fill_ts'] = row['ts']
                    break

        return voids
