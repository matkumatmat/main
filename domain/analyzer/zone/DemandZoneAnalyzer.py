"""
Demand Zone Analyzer - Fresh demand zones (institutional buying areas).

Detects demand zones where institutions accumulate/buy - areas of strong
bullish price rejection with potential for future support.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class DemandZoneAnalyzer(BaseAnalyzer):
    """
    Detect fresh demand zones (buying pressure areas).

    Demand Zone = Area where strong buying occurred (drop-base-rally pattern).
    - Fresh zone: Not yet retested
    - Tested zone: Price returned and got rejected
    - Broken zone: Price broke through

    Pattern:
    1. Drop into zone (initial selling)
    2. Brief base/consolidation (accumulation)
    3. Strong rally away (buying pressure)

    Output format:
    [
        {
            'type': 'demand',
            'zone_ts': pd.Timestamp,       # Zone formation timestamp
            'top': 65400.0,                # Zone top (base high)
            'bottom': 65200.0,             # Zone bottom (base low)
            'origin_type': 'DBR',          # Drop-Base-Rally
            'drop_size_pips': 200.0,       # Size of drop into zone
            'rally_size_pips': 300.0,      # Size of rally from zone
            'is_fresh': True,              # Not yet retested
            'is_tested': False,
            'test_ts': None,
            'is_broken': False,
            'break_ts': None,
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_drop_pips: float = 80.0,
        min_rally_pips: float = 100.0,
        max_base_pips: float = 50.0,
        min_base_duration: int = 2,
        max_base_duration: int = 20
    ):
        """
        Initialize DemandZoneAnalyzer.

        Args:
            min_drop_pips: Minimum drop into zone (default: 80 pips)
            min_rally_pips: Minimum rally from zone (default: 100 pips)
            max_base_pips: Maximum base range (default: 50 pips)
            min_base_duration: Minimum base candles (default: 2)
            max_base_duration: Maximum base candles (default: 20)
        """
        self.min_drop_pips = min_drop_pips
        self.min_rally_pips = min_rally_pips
        self.max_base_pips = max_base_pips
        self.min_base_duration = min_base_duration
        self.max_base_duration = max_base_duration

        config = {
            'min_drop_pips': min_drop_pips,
            'min_rally_pips': min_rally_pips,
            'max_base_pips': max_base_pips,
            'min_base_duration': min_base_duration,
            'max_base_duration': max_base_duration
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect demand zones.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of demand zone events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = []

        # Scan for Drop-Base-Rally patterns
        i = 0
        while i < len(df) - self.max_base_duration - 10:
            pattern = self._detect_dbr_pattern(df, i)

            if pattern:
                events.append(pattern)
                i = pattern['rally_end_idx'] + 1
            else:
                i += 1

        # Check zone status (fresh/tested/broken)
        events = self._check_zone_status(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['zone_ts'])

        self._log_analysis_complete(
            events,
            total_zones=len(events),
            fresh_zones=len([e for e in events if e['is_fresh']]),
            tested_zones=len([e for e in events if e['is_tested']]),
            broken_zones=len([e for e in events if e['is_broken']])
        )

        return events

    def _detect_dbr_pattern(
        self,
        df: pd.DataFrame,
        start_idx: int
    ) -> Dict[str, Any]:
        """Detect Drop-Base-Rally demand zone pattern."""

        # Phase 1: Find Drop
        drop_result = self._find_drop(df, start_idx)
        if not drop_result:
            return None

        drop_start_idx = drop_result['start_idx']
        drop_end_idx = drop_result['end_idx']
        drop_size = drop_result['size']

        # Phase 2: Find Base (accumulation zone)
        base_result = self._find_base(df, drop_end_idx)
        if not base_result:
            return None

        base_start_idx = base_result['start_idx']
        base_end_idx = base_result['end_idx']
        base_high = base_result['high']
        base_low = base_result['low']
        base_size = base_high - base_low

        # Phase 3: Find Rally (buying pressure)
        rally_result = self._find_rally(df, base_end_idx)
        if not rally_result:
            return None

        rally_start_idx = rally_result['start_idx']
        rally_end_idx = rally_result['end_idx']
        rally_size = rally_result['size']

        # Construct demand zone
        return {
            'type': 'demand',
            'zone_ts': df.iloc[base_start_idx]['ts'],
            'top': base_high,
            'bottom': base_low,
            'origin_type': 'DBR',
            'drop_start_ts': df.iloc[drop_start_idx]['ts'],
            'drop_end_ts': df.iloc[drop_end_idx]['ts'],
            'base_start_ts': df.iloc[base_start_idx]['ts'],
            'base_end_ts': df.iloc[base_end_idx]['ts'],
            'rally_start_ts': df.iloc[rally_start_idx]['ts'],
            'rally_end_ts': df.iloc[rally_end_idx]['ts'],
            'drop_size_pips': drop_size,
            'rally_size_pips': rally_size,
            'base_size_pips': base_size,
            'rally_end_idx': rally_end_idx,
            'is_fresh': True,
            'is_tested': False,
            'test_ts': None,
            'is_broken': False,
            'break_ts': None,
            'strength': self._calc_strength(drop_size, rally_size, base_size)
        }

    def _find_drop(self, df: pd.DataFrame, start_idx: int) -> Dict[str, Any]:
        """Find initial drop phase."""
        if start_idx + 5 >= len(df):
            return None

        for end_idx in range(start_idx + 3, min(start_idx + 15, len(df))):
            start_price = df.iloc[start_idx]['high']
            end_price = df.iloc[start_idx:end_idx + 1]['low'].min()

            drop_size = start_price - end_price

            if drop_size >= self.min_drop_pips:
                return {
                    'start_idx': start_idx,
                    'end_idx': end_idx,
                    'size': drop_size
                }

        return None

    def _find_base(self, df: pd.DataFrame, drop_end_idx: int) -> Dict[str, Any]:
        """Find consolidation base (accumulation zone)."""
        base_start_idx = drop_end_idx + 1

        if base_start_idx >= len(df):
            return None

        for duration in range(self.min_base_duration, self.max_base_duration + 1):
            base_end_idx = base_start_idx + duration - 1

            if base_end_idx >= len(df):
                break

            base_df = df.iloc[base_start_idx:base_end_idx + 1]
            base_high = base_df['high'].max()
            base_low = base_df['low'].min()
            base_size = base_high - base_low

            if base_size <= self.max_base_pips:
                return {
                    'start_idx': base_start_idx,
                    'end_idx': base_end_idx,
                    'high': base_high,
                    'low': base_low
                }

        return None

    def _find_rally(self, df: pd.DataFrame, base_end_idx: int) -> Dict[str, Any]:
        """Find rally phase (buying pressure)."""
        rally_start_idx = base_end_idx + 1

        if rally_start_idx >= len(df):
            return None

        start_price = df.iloc[rally_start_idx]['low']

        for end_idx in range(rally_start_idx + 3, min(rally_start_idx + 15, len(df))):
            end_price = df.iloc[rally_start_idx:end_idx + 1]['high'].max()
            rally_size = end_price - start_price

            if rally_size >= self.min_rally_pips:
                return {
                    'start_idx': rally_start_idx,
                    'end_idx': end_idx,
                    'size': rally_size
                }

        return None

    def _check_zone_status(
        self,
        df: pd.DataFrame,
        zones: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if zones are fresh, tested, or broken."""
        for zone in zones:
            zone_top = zone['top']
            zone_bottom = zone['bottom']
            zone_end_ts = zone['rally_end_ts']

            # Look for price returning to zone
            future_df = df[df['ts'] > zone_end_ts]

            for _, row in future_df.iterrows():
                # Check if price entered zone
                if row['low'] <= zone_top and row['high'] >= zone_bottom:
                    zone['is_fresh'] = False
                    zone['is_tested'] = True
                    zone['test_ts'] = row['ts']

                    # Check if zone held (rejection) or broken
                    if row['close'] < zone_bottom:
                        zone['is_broken'] = True
                        zone['break_ts'] = row['ts']
                    break

        return zones

    def _calc_strength(
        self,
        drop_size: float,
        rally_size: float,
        base_size: float
    ) -> str:
        """Calculate demand zone strength."""
        # Strong: Large rally, tight base
        if rally_size >= 150 and base_size <= 30:
            return 'strong'
        # Medium
        elif rally_size >= 100 and base_size <= 50:
            return 'medium'
        else:
            return 'weak'
