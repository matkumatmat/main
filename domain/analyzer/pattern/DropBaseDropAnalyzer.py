"""
Drop-Base-Drop (DBD) / Rally-Base-Rally (RBR) Analyzer - Continuation patterns.

Detects 3-phase continuation patterns where price trends, consolidates, then
continues in same direction. Classic institutional accumulation/distribution.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class DropBaseDropAnalyzer(BaseAnalyzer):
    """
    Detect DBD/RBR continuation patterns.

    Pattern structure:
    1. Leg 1: Strong move in one direction (drop/rally)
    2. Base: Consolidation phase (tight range)
    3. Leg 2: Continuation in same direction (drop/rally)

    - DBD (Drop-Base-Drop): Bearish continuation
    - RBR (Rally-Base-Rally): Bullish continuation

    Output format:
    [
        {
            'type': 'DBD',                 # 'DBD' or 'RBR'
            'leg1_start_ts': pd.Timestamp,
            'leg1_end_ts': pd.Timestamp,
            'base_start_ts': pd.Timestamp,
            'base_end_ts': pd.Timestamp,
            'leg2_start_ts': pd.Timestamp,
            'leg2_end_ts': pd.Timestamp,
            'leg1_size_pips': 300.0,
            'base_size_pips': 50.0,
            'leg2_size_pips': 250.0,
            'base_duration': 15,            # Number of candles
            'is_confirmed': True,
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_leg1_pips: float = 100.0,
        max_base_pips: float = 50.0,
        min_base_duration: int = 3,
        max_base_duration: int = 30,
        min_leg2_pips: float = 50.0
    ):
        """
        Initialize DropBaseDropAnalyzer.

        Args:
            min_leg1_pips: Minimum leg 1 size (default: 100 pips)
            max_base_pips: Maximum base range (default: 50 pips)
            min_base_duration: Minimum base candles (default: 3)
            max_base_duration: Maximum base candles (default: 30)
            min_leg2_pips: Minimum leg 2 size (default: 50 pips)
        """
        self.min_leg1_pips = min_leg1_pips
        self.max_base_pips = max_base_pips
        self.min_base_duration = min_base_duration
        self.max_base_duration = max_base_duration
        self.min_leg2_pips = min_leg2_pips

        config = {
            'min_leg1_pips': min_leg1_pips,
            'max_base_pips': max_base_pips,
            'min_base_duration': min_base_duration,
            'max_base_duration': max_base_duration,
            'min_leg2_pips': min_leg2_pips
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect DBD/RBR continuation patterns.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of DBD/RBR pattern events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = []

        # Scan for patterns
        i = 0
        while i < len(df) - self.max_base_duration - 10:
            # Try to detect pattern starting at position i
            pattern = self._detect_pattern_from(df, i)

            if pattern:
                events.append(pattern)
                # Skip past this pattern to avoid overlap
                i = pattern['leg2_end_idx'] + 1
            else:
                i += 1

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['leg1_start_ts'])

        self._log_analysis_complete(
            events,
            dbd_patterns=len([e for e in events if e['type'] == 'DBD']),
            rbr_patterns=len([e for e in events if e['type'] == 'RBR'])
        )

        return events

    def _detect_pattern_from(
        self,
        df: pd.DataFrame,
        start_idx: int
    ) -> Dict[str, Any]:
        """Try to detect DBD/RBR pattern starting from start_idx."""

        # Phase 1: Find Leg 1 (strong directional move)
        leg1_result = self._find_leg1(df, start_idx)
        if not leg1_result:
            return None

        leg1_start_idx = leg1_result['start_idx']
        leg1_end_idx = leg1_result['end_idx']
        leg1_direction = leg1_result['direction']
        leg1_size = leg1_result['size']

        # Phase 2: Find Base (consolidation after leg 1)
        base_result = self._find_base(df, leg1_end_idx, leg1_direction)
        if not base_result:
            return None

        base_start_idx = base_result['start_idx']
        base_end_idx = base_result['end_idx']
        base_size = base_result['size']
        base_duration = base_end_idx - base_start_idx + 1

        # Phase 3: Find Leg 2 (continuation)
        leg2_result = self._find_leg2(df, base_end_idx, leg1_direction)
        if not leg2_result:
            return None

        leg2_start_idx = leg2_result['start_idx']
        leg2_end_idx = leg2_result['end_idx']
        leg2_size = leg2_result['size']

        # Construct pattern event
        pattern_type = 'DBD' if leg1_direction == 'down' else 'RBR'

        return {
            'type': pattern_type,
            'leg1_start_ts': df.iloc[leg1_start_idx]['ts'],
            'leg1_end_ts': df.iloc[leg1_end_idx]['ts'],
            'base_start_ts': df.iloc[base_start_idx]['ts'],
            'base_end_ts': df.iloc[base_end_idx]['ts'],
            'leg2_start_ts': df.iloc[leg2_start_idx]['ts'],
            'leg2_end_ts': df.iloc[leg2_end_idx]['ts'],
            'leg1_size_pips': leg1_size,
            'base_size_pips': base_size,
            'leg2_size_pips': leg2_size,
            'base_duration': base_duration,
            'leg2_end_idx': leg2_end_idx,
            'is_confirmed': True,
            'strength': self._calc_strength(leg1_size, base_size, leg2_size)
        }

    def _find_leg1(self, df: pd.DataFrame, start_idx: int) -> Dict[str, Any]:
        """Find initial strong directional move."""
        if start_idx + 5 >= len(df):
            return None

        # Look for strong move over next 5-20 candles
        for end_idx in range(start_idx + 5, min(start_idx + 20, len(df))):
            start_price = df.iloc[start_idx]['close']
            end_high = df.iloc[start_idx:end_idx + 1]['high'].max()
            end_low = df.iloc[start_idx:end_idx + 1]['low'].min()

            # Check for bullish leg (rally)
            rally_size = end_high - start_price
            if rally_size >= self.min_leg1_pips:
                return {
                    'start_idx': start_idx,
                    'end_idx': end_idx,
                    'direction': 'up',
                    'size': rally_size
                }

            # Check for bearish leg (drop)
            drop_size = start_price - end_low
            if drop_size >= self.min_leg1_pips:
                return {
                    'start_idx': start_idx,
                    'end_idx': end_idx,
                    'direction': 'down',
                    'size': drop_size
                }

        return None

    def _find_base(
        self,
        df: pd.DataFrame,
        leg1_end_idx: int,
        leg1_direction: str
    ) -> Dict[str, Any]:
        """Find consolidation base after leg 1."""
        base_start_idx = leg1_end_idx + 1

        if base_start_idx >= len(df):
            return None

        # Try different base durations
        for duration in range(self.min_base_duration, self.max_base_duration + 1):
            base_end_idx = base_start_idx + duration - 1

            if base_end_idx >= len(df):
                break

            # Calculate base range
            base_df = df.iloc[base_start_idx:base_end_idx + 1]
            base_high = base_df['high'].max()
            base_low = base_df['low'].min()
            base_size = base_high - base_low

            # Check if base is tight enough
            if base_size <= self.max_base_pips:
                return {
                    'start_idx': base_start_idx,
                    'end_idx': base_end_idx,
                    'size': base_size
                }

        return None

    def _find_leg2(
        self,
        df: pd.DataFrame,
        base_end_idx: int,
        direction: str
    ) -> Dict[str, Any]:
        """Find continuation leg 2 after base."""
        leg2_start_idx = base_end_idx + 1

        if leg2_start_idx >= len(df):
            return None

        # Look for continuation move over next 5-20 candles
        start_price = df.iloc[leg2_start_idx]['close']

        for end_idx in range(leg2_start_idx + 3, min(leg2_start_idx + 20, len(df))):
            if direction == 'up':
                # Bullish continuation
                end_high = df.iloc[leg2_start_idx:end_idx + 1]['high'].max()
                leg2_size = end_high - start_price

                if leg2_size >= self.min_leg2_pips:
                    return {
                        'start_idx': leg2_start_idx,
                        'end_idx': end_idx,
                        'size': leg2_size
                    }

            elif direction == 'down':
                # Bearish continuation
                end_low = df.iloc[leg2_start_idx:end_idx + 1]['low'].min()
                leg2_size = start_price - end_low

                if leg2_size >= self.min_leg2_pips:
                    return {
                        'start_idx': leg2_start_idx,
                        'end_idx': end_idx,
                        'size': leg2_size
                    }

        return None

    def _calc_strength(
        self,
        leg1_size: float,
        base_size: float,
        leg2_size: float
    ) -> str:
        """Calculate pattern strength."""
        # Strong: Large legs, tight base
        if leg1_size >= 200 and base_size <= 30 and leg2_size >= 150:
            return 'strong'
        # Medium: Moderate legs, acceptable base
        elif leg1_size >= 100 and base_size <= 50 and leg2_size >= 50:
            return 'medium'
        else:
            return 'weak'
