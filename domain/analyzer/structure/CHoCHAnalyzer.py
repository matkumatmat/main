"""
CHoCH Analyzer - Change of Character detection (MODULAR).

CRITICAL: CHoCH is SEPARATE from BOS and MSS analyzers!
User requirement: "BOS, CHOCH, MSS ini harus modular smuaaa coyyy"

CHoCH = Price breaks counter-trend structure (potential reversal signal).
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class CHoCHAnalyzer(BaseAnalyzer):
    """
    Detect Change of Character (CHoCH) events.

    CHoCH occurs when:
    - Bullish CHoCH: In downtrend, price breaks above previous lower high (potential reversal to uptrend)
    - Bearish CHoCH: In uptrend, price breaks below previous higher low (potential reversal to downtrend)

    Difference from BOS:
    - BOS = Break in trend direction (confirmation)
    - CHoCH = Break counter-trend (reversal warning)

    Output format:
    [
        {
            'type': 'bullish_choch',     # 'bullish_choch' or 'bearish_choch'
            'ts': pd.Timestamp,          # Change timestamp
            'price': 65500.0,            # Break price
            'previous_structure': 65300.0, # Previous LH/HL broken
            'structure_type': 'minor',   # 'minor' or 'major'
            'candle_index': 42,          # DataFrame index
            'trend_before': 'downtrend'  # Trend before CHoCH
        },
        ...
    ]
    """

    def __init__(
        self,
        use_close: bool = True,
        min_break_pips: float = 0,
        detect_minor: bool = True,
        detect_major: bool = True,
        confirm_candles: int = 1
    ):
        """
        Initialize CHoCHAnalyzer.

        Args:
            use_close: Use close price for break confirmation (default: True)
            min_break_pips: Minimum pips beyond structure for valid break (default: 0)
            detect_minor: Detect CHoCH on minor structure (default: True)
            detect_major: Detect CHoCH on major structure (default: True)
            confirm_candles: Candles to confirm CHoCH (default: 1)
        """
        self.use_close = use_close
        self.min_break_pips = min_break_pips
        self.detect_minor = detect_minor
        self.detect_major = detect_major
        self.confirm_candles = confirm_candles

        config = {
            'use_close': use_close,
            'min_break_pips': min_break_pips,
            'detect_minor': detect_minor,
            'detect_major': detect_major,
            'confirm_candles': confirm_candles
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame, swing_points: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Detect CHoCH events from swing points.

        Args:
            df: Processed DataFrame with OHLCV data
            swing_points: Optional list of swing points from SwingPointAnalyzer
                         Required for proper CHoCH detection

        Returns:
            List of CHoCH events with coordinates
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        if not swing_points:
            self._log_warning("CHoCH analyzer requires swing points - returning empty")
            return []

        events = self._detect_choch_from_swings(df, swing_points)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            bullish_choch=len([e for e in events if e['type'] == 'bullish_choch']),
            bearish_choch=len([e for e in events if e['type'] == 'bearish_choch'])
        )

        return events

    def _detect_choch_from_swings(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect CHoCH using swing points from SwingPointAnalyzer."""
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

        # Track trend and previous counter-trend structures per level
        trends = {'minor': None, 'major': None}  # 'uptrend' or 'downtrend'
        prev_lower_highs = {'minor': None, 'major': None}  # For bullish CHoCH
        prev_higher_lows = {'minor': None, 'major': None}  # For bearish CHoCH

        for i in range(len(df)):
            current_ts = df['ts'].iloc[i]

            # Get price to check for break
            if self.use_close:
                check_price = df['close'].iloc[i]
            else:
                check_price_high = df['high'].iloc[i]
                check_price_low = df['low'].iloc[i]

            # Check for bullish CHoCH (break above LH in downtrend)
            for level in ['minor', 'major']:
                if trends[level] == 'downtrend' and prev_lower_highs[level] is not None:
                    price = check_price if self.use_close else check_price_high

                    if price > prev_lower_highs[level] + self.min_break_pips:
                        events.append({
                            'type': 'bullish_choch',
                            'ts': current_ts,
                            'price': price,
                            'previous_structure': prev_lower_highs[level],
                            'structure_type': level,
                            'candle_index': i,
                            'trend_before': 'downtrend'
                        })
                        trends[level] = 'uptrend'  # Potential trend change
                        prev_lower_highs[level] = None

            # Check for bearish CHoCH (break below HL in uptrend)
            for level in ['minor', 'major']:
                if trends[level] == 'uptrend' and prev_higher_lows[level] is not None:
                    price = check_price if self.use_close else check_price_low

                    if price < prev_higher_lows[level] - self.min_break_pips:
                        events.append({
                            'type': 'bearish_choch',
                            'ts': current_ts,
                            'price': price,
                            'previous_structure': prev_higher_lows[level],
                            'structure_type': level,
                            'candle_index': i,
                            'trend_before': 'uptrend'
                        })
                        trends[level] = 'downtrend'  # Potential trend change
                        prev_higher_lows[level] = None

            # Update trend and structures from swings at this index
            for swing in swings:
                if swing['index'] == i:
                    level = swing['structure_level']
                    swing_type = swing['type']

                    # Determine trend from swing patterns
                    if swing_type == 'HH':
                        trends[level] = 'uptrend'
                    elif swing_type == 'LL':
                        trends[level] = 'downtrend'
                    elif swing_type == 'LH':
                        # Lower High - store for potential bullish CHoCH
                        prev_lower_highs[level] = swing['price']
                    elif swing_type == 'HL':
                        # Higher Low - store for potential bearish CHoCH
                        prev_higher_lows[level] = swing['price']

        return events
