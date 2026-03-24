"""
Fair Value Gap (FVG) Analyzer - 3-candle imbalance pattern.

Detects Fair Value Gaps where price moved too fast, leaving unfilled zones.
Classic 3-candle pattern: candle 1 high < candle 3 low (bullish FVG).
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class FVGAnalyzer(BaseAnalyzer):
    """
    Detect Fair Value Gaps (FVG) - 3-candle imbalance pattern.

    FVG = Price gap between candle 1 and candle 3 (candle 2 creates gap).
    - Bullish FVG: candle_1.high < candle_3.low (gap between)
    - Bearish FVG: candle_1.low > candle_3.high (gap between)

    Price tends to fill these gaps later (magnets for price).

    Output format:
    [
        {
            'type': 'bullish',
            'start_ts': pd.Timestamp,    # Candle 1 timestamp
            'end_ts': pd.Timestamp,      # Candle 3 timestamp
            'top': 65400.0,              # Gap top (candle_3.low for bullish)
            'bottom': 65200.0,           # Gap bottom (candle_1.high for bullish)
            'gap_size_pips': 200.0,
            'is_mitigated': False,       # Filled or not
            'mitigation_ts': None,
            'mitigation_pct': 0.0        # % of gap filled
        },
        ...
    ]
    """

    def __init__(
        self,
        min_gap_pips: float = 5.0,
        mitigation_threshold: float = 0.5
    ):
        """
        Initialize FVGAnalyzer.

        Args:
            min_gap_pips: Minimum gap size to qualify (default: 5 pips)
            mitigation_threshold: % of gap filled to mark mitigated (default: 50%)
        """
        self.min_gap_pips = min_gap_pips
        self.mitigation_threshold = mitigation_threshold

        config = {
            'min_gap_pips': min_gap_pips,
            'mitigation_threshold': mitigation_threshold
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect Fair Value Gaps.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of FVG events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = []

        # Need at least 3 candles for FVG
        for i in range(2, len(df)):
            candle_1 = df.iloc[i - 2]
            candle_2 = df.iloc[i - 1]
            candle_3 = df.iloc[i]

            # Bullish FVG: candle_1.high < candle_3.low
            if candle_1['high'] < candle_3['low']:
                gap_bottom = candle_1['high']
                gap_top = candle_3['low']
                gap_size = gap_top - gap_bottom

                if gap_size >= self.min_gap_pips:
                    events.append({
                        'type': 'bullish',
                        'start_ts': candle_1['ts'],
                        'end_ts': candle_3['ts'],
                        'top': gap_top,
                        'bottom': gap_bottom,
                        'gap_size_pips': gap_size,
                        'candle_2_high': candle_2['high'],
                        'candle_2_low': candle_2['low'],
                        'is_mitigated': False,
                        'mitigation_ts': None,
                        'mitigation_pct': 0.0,
                        'is_inverted': False,
                        'inversion_ts': None,
                        'inversion_type': None
                    })

            # Bearish FVG: candle_1.low > candle_3.high
            elif candle_1['low'] > candle_3['high']:
                gap_top = candle_1['low']
                gap_bottom = candle_3['high']
                gap_size = gap_top - gap_bottom

                if gap_size >= self.min_gap_pips:
                    events.append({
                        'type': 'bearish',
                        'start_ts': candle_1['ts'],
                        'end_ts': candle_3['ts'],
                        'top': gap_top,
                        'bottom': gap_bottom,
                        'gap_size_pips': gap_size,
                        'candle_2_high': candle_2['high'],
                        'candle_2_low': candle_2['low'],
                        'is_mitigated': False,
                        'mitigation_ts': None,
                        'mitigation_pct': 0.0,
                        'is_inverted': False,
                        'inversion_ts': None,
                        'inversion_type': None
                    })

        # Check mitigation
        events = self._check_mitigation(df, events)

        # Check inversion (FVG broken through)
        events = self._check_inversion(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['start_ts'])

        self._log_analysis_complete(
            events,
            bullish_fvg=len([e for e in events if e['type'] == 'bullish']),
            bearish_fvg=len([e for e in events if e['type'] == 'bearish']),
            mitigated=len([e for e in events if e['is_mitigated']]),
            inverted=len([e for e in events if e['is_inverted']])
        )

        return events

    def _check_mitigation(
        self,
        df: pd.DataFrame,
        fvg_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if FVGs were filled by later price action."""
        for fvg in fvg_events:
            fvg_end_ts = fvg['end_ts']
            gap_top = fvg['top']
            gap_bottom = fvg['bottom']
            gap_size = fvg['gap_size_pips']
            gap_mid = (gap_top + gap_bottom) / 2

            # Look for price filling gap after FVG formed
            future_df = df[df['ts'] > fvg_end_ts]

            for _, row in future_df.iterrows():
                # Check if price entered gap zone
                if row['low'] <= gap_top and row['high'] >= gap_bottom:
                    # Calculate how much of gap was filled
                    if fvg['type'] == 'bullish':
                        # Bullish FVG filled when price goes back down into gap
                        fill_price = min(row['low'], gap_top)
                        mitigation_distance = gap_top - fill_price
                    else:
                        # Bearish FVG filled when price goes back up into gap
                        fill_price = max(row['high'], gap_bottom)
                        mitigation_distance = fill_price - gap_bottom

                    mitigation_pct = (mitigation_distance / gap_size) * 100

                    # Check if threshold met
                    if mitigation_pct >= self.mitigation_threshold * 100:
                        fvg['is_mitigated'] = True
                        fvg['mitigation_ts'] = row['ts']
                        fvg['mitigation_pct'] = mitigation_pct
                        break

        return fvg_events

    def _check_inversion(
        self,
        df: pd.DataFrame,
        fvg_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Check if FVGs were inverted (broken through completely).

        Inversion = FVG fails to hold, price breaks through entire zone.
        - Bullish FVG broken down → Bearish inversion (now acts as resistance)
        - Bearish FVG broken up → Bullish inversion (now acts as support)
        """
        for fvg in fvg_events:
            # Skip if already inverted
            if fvg['is_inverted']:
                continue

            fvg_end_ts = fvg['end_ts']
            gap_top = fvg['top']
            gap_bottom = fvg['bottom']
            fvg_type = fvg['type']

            # Look for price breaking through FVG
            future_df = df[df['ts'] > fvg_end_ts]

            for _, row in future_df.iterrows():
                # Bullish FVG inverted when price closes BELOW gap bottom
                if fvg_type == 'bullish':
                    if row['close'] < gap_bottom:
                        fvg['is_inverted'] = True
                        fvg['inversion_ts'] = row['ts']
                        fvg['inversion_type'] = 'bearish'  # Now acts as resistance
                        break

                # Bearish FVG inverted when price closes ABOVE gap top
                elif fvg_type == 'bearish':
                    if row['close'] > gap_top:
                        fvg['is_inverted'] = True
                        fvg['inversion_ts'] = row['ts']
                        fvg['inversion_type'] = 'bullish'  # Now acts as support
                        break

        return fvg_events
