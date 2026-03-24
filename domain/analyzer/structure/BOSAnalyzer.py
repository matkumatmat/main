"""
BOS Analyzer - Break of Structure detection (MODULAR).

CRITICAL: BOS is SEPARATE from CHoCH and MSS analyzers!
User requirement: "BOS, CHOCH, MSS ini harus modular smuaaa coyyy"

BOS = Price breaks previous structure high/low in trend direction.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class BOSAnalyzer(BaseAnalyzer):
    """
    Detect Break of Structure (BOS) events.

    BOS occurs when:
    - Bullish BOS: Price breaks above previous swing high (confirming uptrend)
    - Bearish BOS: Price breaks below previous swing low (confirming downtrend)

    Output format:
    [
        {
            'type': 'bullish_bos',       # 'bullish_bos' or 'bearish_bos'
            'ts': pd.Timestamp,          # Break timestamp
            'price': 65500.0,            # Break price
            'previous_high': 65300.0,    # Previous structure high/low broken
            'structure_type': 'minor',   # 'minor' or 'major'
            'candle_index': 42           # DataFrame index
        },
        ...
    ]
    """

    def __init__(
        self,
        use_close: bool = True,
        min_break_pips: float = 0,
        detect_minor: bool = True,
        detect_major: bool = True
    ):
        """
        Initialize BOSAnalyzer.

        Args:
            use_close: Use close price for break confirmation (default: True)
                      If False, uses high for bullish, low for bearish
            min_break_pips: Minimum pips beyond structure for valid break (default: 0)
            detect_minor: Detect breaks on minor structure (default: True)
            detect_major: Detect breaks on major structure (default: True)
        """
        self.use_close = use_close
        self.min_break_pips = min_break_pips
        self.detect_minor = detect_minor
        self.detect_major = detect_major

        config = {
            'use_close': use_close,
            'min_break_pips': min_break_pips,
            'detect_minor': detect_minor,
            'detect_major': detect_major
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame, swing_points: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Detect BOS events from swing points.

        Args:
            df: Processed DataFrame with OHLCV data
            swing_points: Optional list of swing points from SwingPointAnalyzer
                         If None, will use simple high/low detection

        Returns:
            List of BOS events with coordinates
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = []

        if swing_points:
            # Use swing points from SwingPointAnalyzer
            events = self._detect_bos_from_swings(df, swing_points)
        else:
            # Simple detection without swing analyzer
            self._log_warning("No swing points provided - using simple high/low detection")
            events = self._detect_bos_simple(df)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            bullish_bos=len([e for e in events if e['type'] == 'bullish_bos']),
            bearish_bos=len([e for e in events if e['type'] == 'bearish_bos'])
        )

        return events

    def _detect_bos_from_swings(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect BOS using swing points from SwingPointAnalyzer."""
        events = []

        # Filter swings by structure level
        swings = [
            s for s in swing_points
            if (s['structure_level'] == 'minor' and self.detect_minor) or
               (s['structure_level'] == 'major' and self.detect_major)
        ]

        if not swings:
            return events

        # Sort swings by index
        swings = sorted(swings, key=lambda x: x['index'])

        # Track previous highs and lows per structure level
        prev_highs = {'minor': None, 'major': None}
        prev_lows = {'minor': None, 'major': None}

        for i in range(len(df)):
            current_ts = df['ts'].iloc[i]

            # Get price to check for break
            if self.use_close:
                check_price_high = df['close'].iloc[i]
                check_price_low = df['close'].iloc[i]
            else:
                check_price_high = df['high'].iloc[i]
                check_price_low = df['low'].iloc[i]

            # Check for bullish BOS (break above previous high)
            for level in ['minor', 'major']:
                if prev_highs[level] is not None:
                    if check_price_high > prev_highs[level] + self.min_break_pips:
                        events.append({
                            'type': 'bullish_bos',
                            'ts': current_ts,
                            'price': check_price_high,
                            'previous_high': prev_highs[level],
                            'structure_type': level,
                            'candle_index': i
                        })
                        prev_highs[level] = None  # Reset after break

            # Check for bearish BOS (break below previous low)
            for level in ['minor', 'major']:
                if prev_lows[level] is not None:
                    if check_price_low < prev_lows[level] - self.min_break_pips:
                        events.append({
                            'type': 'bearish_bos',
                            'ts': current_ts,
                            'price': check_price_low,
                            'previous_low': prev_lows[level],
                            'structure_type': level,
                            'candle_index': i
                        })
                        prev_lows[level] = None  # Reset after break

            # Update previous highs/lows from swings at this index
            for swing in swings:
                if swing['index'] == i:
                    level = swing['structure_level']
                    if swing['type'] in ['HH', 'LH', 'High']:
                        prev_highs[level] = swing['price']
                    elif swing['type'] in ['HL', 'LL', 'Low']:
                        prev_lows[level] = swing['price']

        return events

    def _detect_bos_simple(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Simple BOS detection without swing analyzer.
        Uses rolling highs/lows.
        """
        events = []
        lookback = 20  # Simple rolling window

        for i in range(lookback, len(df)):
            current_ts = df['ts'].iloc[i]

            if self.use_close:
                check_price = df['close'].iloc[i]
            else:
                check_price_high = df['high'].iloc[i]
                check_price_low = df['low'].iloc[i]

            # Previous window
            prev_window = df.iloc[i - lookback:i]

            # Bullish BOS: Close above highest high in window
            if self.use_close:
                prev_high = prev_window['high'].max()
                if check_price > prev_high + self.min_break_pips:
                    events.append({
                        'type': 'bullish_bos',
                        'ts': current_ts,
                        'price': check_price,
                        'previous_high': prev_high,
                        'structure_type': 'minor',
                        'candle_index': i
                    })

                # Bearish BOS: Close below lowest low in window
                prev_low = prev_window['low'].min()
                if check_price < prev_low - self.min_break_pips:
                    events.append({
                        'type': 'bearish_bos',
                        'ts': current_ts,
                        'price': check_price,
                        'previous_low': prev_low,
                        'structure_type': 'minor',
                        'candle_index': i
                    })

        return events
