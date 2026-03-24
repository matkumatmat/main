"""
Drop-Base-Rally (DBR) / Rally-Base-Drop (RBD) Analyzer - Reversal patterns.

Detects 3-phase reversal patterns where price trends, consolidates, then
reverses direction. Classic V-bottom or inverted V-top reversals.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class DropBaseRallyAnalyzer(BaseAnalyzer):
    """
    Detect DBR/RBD reversal patterns.

    Pattern structure:
    1. Leg 1: Strong move in one direction (drop/rally)
    2. Base: Consolidation phase (accumulation/distribution)
    3. Leg 2: Reversal in opposite direction (rally/drop)

    - DBR (Drop-Base-Rally): Bullish reversal (V-bottom)
    - RBD (Rally-Base-Drop): Bearish reversal (inverted V-top)

    Output format:
    [
        {
            'type': 'DBR',                 # 'DBR' or 'RBD'
            'leg1_start_ts': pd.Timestamp,
            'leg1_end_ts': pd.Timestamp,
            'base_start_ts': pd.Timestamp,
            'base_end_ts': pd.Timestamp,
            'leg2_start_ts': pd.Timestamp,
            'leg2_end_ts': pd.Timestamp,
            'leg1_size_pips': 300.0,
            'base_size_pips': 40.0,
            'leg2_size_pips': 280.0,
            'base_duration': 12,
            'reversal_strength': 0.93,     # Leg2/Leg1 ratio
            'is_confirmed': True,
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_leg1_pips: float = 100.0,
        max_base_pips: float = 60.0,
        min_base_duration: int = 3,
        max_base_duration: int = 40,
        min_leg2_pips: float = 80.0,
        min_reversal_ratio: float = 0.5
    ):
        """
        Initialize DropBaseRallyAnalyzer.

        Args:
            min_leg1_pips: Minimum leg 1 size (default: 100 pips)
            max_base_pips: Maximum base range (default: 60 pips)
            min_base_duration: Minimum base candles (default: 3)
            max_base_duration: Maximum base candles (default: 40)
            min_leg2_pips: Minimum leg 2 reversal size (default: 80 pips)
            min_reversal_ratio: Min leg2/leg1 ratio for confirmation (default: 0.5)
        """
        self.min_leg1_pips = min_leg1_pips
        self.max_base_pips = max_base_pips
        self.min_base_duration = min_base_duration
        self.max_base_duration = max_base_duration
        self.min_leg2_pips = min_leg2_pips
        self.min_reversal_ratio = min_reversal_ratio

        config = {
            'min_leg1_pips': min_leg1_pips,
            'max_base_pips': max_base_pips,
            'min_base_duration': min_base_duration,
            'max_base_duration': max_base_duration,
            'min_leg2_pips': min_leg2_pips,
            'min_reversal_ratio': min_reversal_ratio
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect DBR/RBD reversal patterns.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of DBR/RBD pattern events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = []

        # Scan for patterns
        i = 0
        while i < len(df) - self.max_base_duration - 10:
            # Try to detect reversal pattern
            pattern = self._detect_reversal_from(df, i)

            if pattern:
                events.append(pattern)
                # Skip past this pattern
                i = pattern['leg2_end_idx'] + 1
            else:
                i += 1

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['leg1_start_ts'])

        self._log_analysis_complete(
            events,
            dbr_patterns=len([e for e in events if e['type'] == 'DBR']),
            rbd_patterns=len([e for e in events if e['type'] == 'RBD'])
        )

        return events

    def _detect_reversal_from(
        self,
        df: pd.DataFrame,
        start_idx: int
    ) -> Dict[str, Any]:
        """Try to detect DBR/RBD reversal pattern."""

        # Phase 1: Find Leg 1 (initial move)
        leg1_result = self._find_leg1(df, start_idx)
        if not leg1_result:
            return None

        leg1_start_idx = leg1_result['start_idx']
        leg1_end_idx = leg1_result['end_idx']
        leg1_direction = leg1_result['direction']
        leg1_size = leg1_result['size']

        # Phase 2: Find Base (consolidation)
        base_result = self._find_base(df, leg1_end_idx)
        if not base_result:
            return None

        base_start_idx = base_result['start_idx']
        base_end_idx = base_result['end_idx']
        base_size = base_result['size']
        base_duration = base_end_idx - base_start_idx + 1

        # Phase 3: Find Leg 2 (REVERSAL in opposite direction)
        opposite_direction = 'up' if leg1_direction == 'down' else 'down'
        leg2_result = self._find_leg2_reversal(df, base_end_idx, opposite_direction)
        if not leg2_result:
            return None

        leg2_start_idx = leg2_result['start_idx']
        leg2_end_idx = leg2_result['end_idx']
        leg2_size = leg2_result['size']

        # Check reversal strength (leg2 should be significant vs leg1)
        reversal_ratio = leg2_size / leg1_size if leg1_size > 0 else 0
        if reversal_ratio < self.min_reversal_ratio:
            return None

        # Construct pattern event
        pattern_type = 'DBR' if leg1_direction == 'down' else 'RBD'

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
            'reversal_strength': reversal_ratio,
            'leg2_end_idx': leg2_end_idx,
            'is_confirmed': True,
            'strength': self._calc_strength(leg1_size, base_size, leg2_size, reversal_ratio)
        }

    def _find_leg1(self, df: pd.DataFrame, start_idx: int) -> Dict[str, Any]:
        """Find initial directional move."""
        if start_idx + 5 >= len(df):
            return None

        for end_idx in range(start_idx + 5, min(start_idx + 25, len(df))):
            start_price = df.iloc[start_idx]['close']
            end_high = df.iloc[start_idx:end_idx + 1]['high'].max()
            end_low = df.iloc[start_idx:end_idx + 1]['low'].min()

            # Rally
            rally_size = end_high - start_price
            if rally_size >= self.min_leg1_pips:
                return {
                    'start_idx': start_idx,
                    'end_idx': end_idx,
                    'direction': 'up',
                    'size': rally_size
                }

            # Drop
            drop_size = start_price - end_low
            if drop_size >= self.min_leg1_pips:
                return {
                    'start_idx': start_idx,
                    'end_idx': end_idx,
                    'direction': 'down',
                    'size': drop_size
                }

        return None

    def _find_base(self, df: pd.DataFrame, leg1_end_idx: int) -> Dict[str, Any]:
        """Find consolidation base."""
        base_start_idx = leg1_end_idx + 1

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
                    'size': base_size
                }

        return None

    def _find_leg2_reversal(
        self,
        df: pd.DataFrame,
        base_end_idx: int,
        direction: str
    ) -> Dict[str, Any]:
        """Find reversal leg (opposite of leg1)."""
        leg2_start_idx = base_end_idx + 1

        if leg2_start_idx >= len(df):
            return None

        start_price = df.iloc[leg2_start_idx]['close']

        for end_idx in range(leg2_start_idx + 3, min(leg2_start_idx + 25, len(df))):
            if direction == 'up':
                # Bullish reversal
                end_high = df.iloc[leg2_start_idx:end_idx + 1]['high'].max()
                leg2_size = end_high - start_price

                if leg2_size >= self.min_leg2_pips:
                    return {
                        'start_idx': leg2_start_idx,
                        'end_idx': end_idx,
                        'size': leg2_size
                    }

            elif direction == 'down':
                # Bearish reversal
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
        leg2_size: float,
        reversal_ratio: float
    ) -> str:
        """Calculate reversal pattern strength."""
        # Strong: Large reversal, tight base, high ratio
        if reversal_ratio >= 0.8 and base_size <= 40 and leg2_size >= 150:
            return 'strong'
        # Medium
        elif reversal_ratio >= 0.5 and base_size <= 60 and leg2_size >= 80:
            return 'medium'
        else:
            return 'weak'
