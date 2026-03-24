"""
Single Institutional Price Point (SIPP) Analyzer - 1-candle gap pattern.

Detects single candles that create price gaps (no overlap with previous candle).
Smaller version of FVG, often occurs during fast institutional moves.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class SIPPAnalyzer(BaseAnalyzer):
    """
    Detect Single Institutional Price Points (SIPP).

    SIPP = Single candle creates gap with previous candle.
    - Bullish SIPP: current.low > previous.high (gap up)
    - Bearish SIPP: current.high < previous.low (gap down)

    Smaller, faster version of FVG (1-candle vs 3-candle pattern).

    Output format:
    [
        {
            'type': 'bullish',
            'ts': pd.Timestamp,
            'top': 65400.0,              # Current candle low
            'bottom': 65200.0,           # Previous candle high
            'gap_size_pips': 200.0,
            'previous_ts': pd.Timestamp,
            'is_filled': False,
            'fill_ts': None
        },
        ...
    ]
    """

    def __init__(
        self,
        min_gap_pips: float = 3.0,
        require_volume_spike: bool = False,
        volume_threshold: float = 1.5
    ):
        """
        Initialize SIPPAnalyzer.

        Args:
            min_gap_pips: Minimum gap size to qualify (default: 3 pips)
            require_volume_spike: Require high volume (default: False)
            volume_threshold: Volume multiplier vs average (default: 1.5x)
        """
        self.min_gap_pips = min_gap_pips
        self.require_volume_spike = require_volume_spike
        self.volume_threshold = volume_threshold

        config = {
            'min_gap_pips': min_gap_pips,
            'require_volume_spike': require_volume_spike,
            'volume_threshold': volume_threshold
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect Single Institutional Price Points.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of SIPP events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'ts']
        if self.require_volume_spike:
            required.append('volume')

        self._validate_required_columns(df, required)

        # Calculate volume MA if needed
        if self.require_volume_spike:
            df = df.copy()
            df['volume_ma'] = df['volume'].rolling(window=20).mean()

        events = []

        for i in range(1, len(df)):
            current = df.iloc[i]
            previous = df.iloc[i - 1]

            # Volume check
            volume_ok = True
            if self.require_volume_spike and i >= 20:
                volume_ok = current['volume'] >= current['volume_ma'] * self.volume_threshold

            # Bullish SIPP: gap up (current.low > previous.high)
            if current['low'] > previous['high']:
                gap_bottom = previous['high']
                gap_top = current['low']
                gap_size = gap_top - gap_bottom

                if gap_size >= self.min_gap_pips and volume_ok:
                    events.append({
                        'type': 'bullish',
                        'ts': current['ts'],
                        'top': gap_top,
                        'bottom': gap_bottom,
                        'gap_size_pips': gap_size,
                        'previous_ts': previous['ts'],
                        'volume_confirmed': volume_ok if self.require_volume_spike else None,
                        'is_filled': False,
                        'fill_ts': None
                    })

            # Bearish SIPP: gap down (current.high < previous.low)
            elif current['high'] < previous['low']:
                gap_top = previous['low']
                gap_bottom = current['high']
                gap_size = gap_top - gap_bottom

                if gap_size >= self.min_gap_pips and volume_ok:
                    events.append({
                        'type': 'bearish',
                        'ts': current['ts'],
                        'top': gap_top,
                        'bottom': gap_bottom,
                        'gap_size_pips': gap_size,
                        'previous_ts': previous['ts'],
                        'volume_confirmed': volume_ok if self.require_volume_spike else None,
                        'is_filled': False,
                        'fill_ts': None
                    })

        # Check if gaps were filled
        events = self._check_fills(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            bullish_sipp=len([e for e in events if e['type'] == 'bullish']),
            bearish_sipp=len([e for e in events if e['type'] == 'bearish']),
            filled=len([e for e in events if e['is_filled']])
        )

        return events

    def _check_fills(
        self,
        df: pd.DataFrame,
        sipp_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if SIPP gaps were filled by later price action."""
        for sipp in sipp_events:
            sipp_ts = sipp['ts']
            gap_top = sipp['top']
            gap_bottom = sipp['bottom']
            gap_mid = (gap_top + gap_bottom) / 2

            # Look for price filling gap
            future_df = df[df['ts'] > sipp_ts]

            for _, row in future_df.iterrows():
                # Check if price entered gap zone
                if row['low'] <= gap_mid <= row['high']:
                    sipp['is_filled'] = True
                    sipp['fill_ts'] = row['ts']
                    break

        return sipp_events
