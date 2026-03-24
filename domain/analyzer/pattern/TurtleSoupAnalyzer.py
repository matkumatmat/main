"""
Turtle Soup Analyzer - False breakout trap pattern.

Detects false breakouts where price breaks key level, traps traders,
then reverses quickly. Named after trapping "Turtle Traders" methodology.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class TurtleSoupAnalyzer(BaseAnalyzer):
    """
    Detect Turtle Soup false breakout patterns.

    Pattern structure:
    1. Price approaches key level (support/resistance)
    2. Price breaks level (traps breakout traders)
    3. Price reverses quickly back inside range (trap confirmed)

    Classic stop hunt / liquidity grab pattern.

    Output format:
    [
        {
            'type': 'bullish_soup',        # 'bullish_soup' or 'bearish_soup'
            'level_ts': pd.Timestamp,      # Key level timestamp
            'level_price': 65500.0,        # Broken level
            'breakout_ts': pd.Timestamp,   # Breakout candle
            'breakout_price': 65450.0,     # Lowest point of false break
            'reversal_ts': pd.Timestamp,   # Reversal confirmation
            'reversal_price': 65600.0,     # Reversal target
            'trap_size_pips': 50.0,        # How far below level
            'reversal_size_pips': 150.0,   # Size of reversal move
            'bars_to_reversal': 3,         # Speed of reversal
            'is_confirmed': True,
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        lookback_bars: int = 20,
        min_trap_pips: float = 10.0,
        max_trap_bars: int = 5,
        min_reversal_pips: float = 30.0,
        require_wick: bool = True
    ):
        """
        Initialize TurtleSoupAnalyzer.

        Args:
            lookback_bars: Lookback for key levels (default: 20)
            min_trap_pips: Minimum breakout distance (default: 10 pips)
            max_trap_bars: Max bars before reversal (default: 5)
            min_reversal_pips: Minimum reversal size (default: 30 pips)
            require_wick: Require long wick on breakout candle (default: True)
        """
        self.lookback_bars = lookback_bars
        self.min_trap_pips = min_trap_pips
        self.max_trap_bars = max_trap_bars
        self.min_reversal_pips = min_reversal_pips
        self.require_wick = require_wick

        config = {
            'lookback_bars': lookback_bars,
            'min_trap_pips': min_trap_pips,
            'max_trap_bars': max_trap_bars,
            'min_reversal_pips': min_reversal_pips,
            'require_wick': require_wick
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect Turtle Soup false breakout patterns.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of turtle soup events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = []

        for i in range(self.lookback_bars, len(df) - self.max_trap_bars):
            # Find key levels in recent range
            recent = df.iloc[i - self.lookback_bars:i]
            support_level = recent['low'].min()
            resistance_level = recent['high'].max()

            current = df.iloc[i]

            # Bullish Soup: False breakdown below support, then reversal up
            if current['low'] < support_level - self.min_trap_pips:
                # Check for wick requirement
                if self.require_wick:
                    lower_wick = min(current['open'], current['close']) - current['low']
                    if lower_wick < self.min_trap_pips:
                        continue

                # Check for quick reversal
                reversal = self._check_reversal(
                    df, i, 'bullish', current['low'], support_level
                )

                if reversal:
                    trap_size = support_level - current['low']
                    reversal_size = reversal['price'] - current['low']

                    if reversal_size >= self.min_reversal_pips:
                        events.append({
                            'type': 'bullish_soup',
                            'level_ts': recent.loc[recent['low'].idxmin(), 'ts'],
                            'level_price': support_level,
                            'breakout_ts': current['ts'],
                            'breakout_price': current['low'],
                            'reversal_ts': reversal['ts'],
                            'reversal_price': reversal['price'],
                            'trap_size_pips': trap_size,
                            'reversal_size_pips': reversal_size,
                            'bars_to_reversal': reversal['bars'],
                            'is_confirmed': True,
                            'strength': self._calc_strength(trap_size, reversal_size, reversal['bars'])
                        })

            # Bearish Soup: False breakout above resistance, then reversal down
            elif current['high'] > resistance_level + self.min_trap_pips:
                # Check for wick requirement
                if self.require_wick:
                    upper_wick = current['high'] - max(current['open'], current['close'])
                    if upper_wick < self.min_trap_pips:
                        continue

                # Check for quick reversal
                reversal = self._check_reversal(
                    df, i, 'bearish', current['high'], resistance_level
                )

                if reversal:
                    trap_size = current['high'] - resistance_level
                    reversal_size = current['high'] - reversal['price']

                    if reversal_size >= self.min_reversal_pips:
                        events.append({
                            'type': 'bearish_soup',
                            'level_ts': recent.loc[recent['high'].idxmax(), 'ts'],
                            'level_price': resistance_level,
                            'breakout_ts': current['ts'],
                            'breakout_price': current['high'],
                            'reversal_ts': reversal['ts'],
                            'reversal_price': reversal['price'],
                            'trap_size_pips': trap_size,
                            'reversal_size_pips': reversal_size,
                            'bars_to_reversal': reversal['bars'],
                            'is_confirmed': True,
                            'strength': self._calc_strength(trap_size, reversal_size, reversal['bars'])
                        })

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['breakout_ts'])

        self._log_analysis_complete(
            events,
            bullish_soups=len([e for e in events if e['type'] == 'bullish_soup']),
            bearish_soups=len([e for e in events if e['type'] == 'bearish_soup'])
        )

        return events

    def _check_reversal(
        self,
        df: pd.DataFrame,
        breakout_idx: int,
        direction: str,
        breakout_price: float,
        level_price: float
    ) -> Dict[str, Any]:
        """Check for quick reversal after false breakout."""

        # Look at next few candles
        for bars in range(1, self.max_trap_bars + 1):
            if breakout_idx + bars >= len(df):
                break

            candle = df.iloc[breakout_idx + bars]

            if direction == 'bullish':
                # Check if price reversed back above level
                if candle['close'] > level_price:
                    return {
                        'ts': candle['ts'],
                        'price': candle['high'],
                        'bars': bars
                    }

            elif direction == 'bearish':
                # Check if price reversed back below level
                if candle['close'] < level_price:
                    return {
                        'ts': candle['ts'],
                        'price': candle['low'],
                        'bars': bars
                    }

        return None

    def _calc_strength(
        self,
        trap_size: float,
        reversal_size: float,
        bars_to_reversal: int
    ) -> str:
        """Calculate turtle soup pattern strength."""
        reversal_ratio = reversal_size / trap_size if trap_size > 0 else 0

        # Strong: Large reversal, quick (1-2 bars)
        if reversal_ratio >= 3.0 and bars_to_reversal <= 2:
            return 'strong'
        # Medium: Decent reversal, reasonably quick
        elif reversal_ratio >= 2.0 and bars_to_reversal <= 4:
            return 'medium'
        else:
            return 'weak'
