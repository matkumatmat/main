"""
Swing Point Analyzer - Detect Higher Highs, Lower Lows, and swing structure.

Foundation analyzer for all market structure analysis.
Detects swing points on minor and major timeframes: HH, HL, LH, LL.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class SwingPointAnalyzer(BaseAnalyzer):
    """
    Detect swing highs and lows for market structure analysis.

    Swing types:
    - HH (Higher High): New high above previous high
    - HL (Higher Low): New low above previous low (uptrend)
    - LH (Lower High): New high below previous high (downtrend)
    - LL (Lower Low): New low below previous low

    Output format:
    [
        {
            'type': 'HH',                # HH, HL, LH, LL, High, Low
            'structure_level': 'minor',  # 'minor' or 'major'
            'ts': pd.Timestamp,          # Swing point timestamp
            'price': 65500.0,            # Swing point price
            'index': 42                  # DataFrame index
        },
        ...
    ]
    """

    def __init__(
        self,
        minor_left_bars: int = 5,
        minor_right_bars: int = 5,
        major_left_bars: int = 10,
        major_right_bars: int = 10,
        detect_minor: bool = True,
        detect_major: bool = True
    ):
        """
        Initialize SwingPointAnalyzer.

        Args:
            minor_left_bars: Lookback bars for minor swing (default: 5)
            minor_right_bars: Lookahead bars for minor swing (default: 5)
            major_left_bars: Lookback bars for major swing (default: 10)
            major_right_bars: Lookahead bars for major swing (default: 10)
            detect_minor: Detect minor swing points (default: True)
            detect_major: Detect major swing points (default: True)
        """
        self.minor_left = minor_left_bars
        self.minor_right = minor_right_bars
        self.major_left = major_left_bars
        self.major_right = major_right_bars
        self.detect_minor = detect_minor
        self.detect_major = detect_major

        config = {
            'minor_left_bars': minor_left_bars,
            'minor_right_bars': minor_right_bars,
            'major_left_bars': major_left_bars,
            'major_right_bars': major_right_bars,
            'detect_minor': detect_minor,
            'detect_major': detect_major
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect swing points in DataFrame.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of swing point events with coordinates
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'ts']
        self._validate_required_columns(df, required)

        events = []

        # Detect minor swings
        if self.detect_minor:
            minor_highs = self._detect_swing_highs(
                df, self.minor_left, self.minor_right, 'minor'
            )
            minor_lows = self._detect_swing_lows(
                df, self.minor_left, self.minor_right, 'minor'
            )
            events.extend(minor_highs)
            events.extend(minor_lows)

        # Detect major swings
        if self.detect_major:
            major_highs = self._detect_swing_highs(
                df, self.major_left, self.major_right, 'major'
            )
            major_lows = self._detect_swing_lows(
                df, self.major_left, self.major_right, 'major'
            )
            events.extend(major_highs)
            events.extend(major_lows)

        # Label swing structure (HH, HL, LH, LL)
        events = self._label_swing_structure(events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            minor_swings=len([e for e in events if e['structure_level'] == 'minor']),
            major_swings=len([e for e in events if e['structure_level'] == 'major'])
        )

        return events

    def _detect_swing_highs(
        self,
        df: pd.DataFrame,
        left_bars: int,
        right_bars: int,
        level: str
    ) -> List[Dict[str, Any]]:
        """Detect swing highs."""
        swings = []

        for i in range(left_bars, len(df) - right_bars):
            current_high = df['high'].iloc[i]

            # Check if highest in window
            left_window = df['high'].iloc[i - left_bars:i]
            right_window = df['high'].iloc[i + 1:i + right_bars + 1]

            if (current_high > left_window.max() and
                current_high > right_window.max()):

                swings.append({
                    'type': 'High',  # Will be labeled as HH/LH later
                    'structure_level': level,
                    'ts': df['ts'].iloc[i],
                    'price': current_high,
                    'index': i,
                    'swing_direction': 'high'
                })

        return swings

    def _detect_swing_lows(
        self,
        df: pd.DataFrame,
        left_bars: int,
        right_bars: int,
        level: str
    ) -> List[Dict[str, Any]]:
        """Detect swing lows."""
        swings = []

        for i in range(left_bars, len(df) - right_bars):
            current_low = df['low'].iloc[i]

            # Check if lowest in window
            left_window = df['low'].iloc[i - left_bars:i]
            right_window = df['low'].iloc[i + 1:i + right_bars + 1]

            if (current_low < left_window.min() and
                current_low < right_window.min()):

                swings.append({
                    'type': 'Low',  # Will be labeled as HL/LL later
                    'structure_level': level,
                    'ts': df['ts'].iloc[i],
                    'price': current_low,
                    'index': i,
                    'swing_direction': 'low'
                })

        return swings

    def _label_swing_structure(self, swings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Label swings as HH, HL, LH, LL based on previous swings.

        Args:
            swings: List of detected swings (sorted by index)

        Returns:
            Swings with structure labels
        """
        if not swings:
            return swings

        # Sort by index
        swings = sorted(swings, key=lambda x: x['index'])

        # Track previous highs and lows per structure level
        prev_highs = {'minor': None, 'major': None}
        prev_lows = {'minor': None, 'major': None}

        for swing in swings:
            level = swing['structure_level']
            direction = swing['swing_direction']

            if direction == 'high':
                prev_high = prev_highs[level]

                if prev_high is None:
                    swing['type'] = 'High'
                elif swing['price'] > prev_high:
                    swing['type'] = 'HH'  # Higher High
                else:
                    swing['type'] = 'LH'  # Lower High

                prev_highs[level] = swing['price']

            else:  # direction == 'low'
                prev_low = prev_lows[level]

                if prev_low is None:
                    swing['type'] = 'Low'
                elif swing['price'] > prev_low:
                    swing['type'] = 'HL'  # Higher Low
                else:
                    swing['type'] = 'LL'  # Lower Low

                prev_lows[level] = swing['price']

            # Remove internal field
            del swing['swing_direction']

        return swings
