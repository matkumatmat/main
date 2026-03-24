"""
Institutional Candle Analyzer - Large body candles indicating smart money.

Detects large institutional candles - significant price moves with strong
directional conviction, often indicating institutional order flow.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class InstitutionalCandleAnalyzer(BaseAnalyzer):
    """
    Detect institutional candles (large body candles).

    Institutional Candle = Large directional candle indicating smart money activity.
    Characteristics:
    - Large body (>70% of candle range)
    - Minimal wicks (rejection)
    - Size significantly larger than average
    - Often appears at key levels or breakouts

    Output format:
    [
        {
            'type': 'institutional_candle',
            'direction': 'bullish',        # 'bullish' or 'bearish'
            'ts': pd.Timestamp,
            'open': 65200.0,
            'close': 65800.0,
            'high': 65850.0,
            'low': 65150.0,
            'candle_size_pips': 600.0,
            'body_size_pips': 600.0,
            'body_pct': 85.7,              # Body as % of total range
            'upper_wick_pct': 7.1,
            'lower_wick_pct': 7.1,
            'size_ratio': 3.5,             # Size vs average candle
            'volume': 150000.0,
            'volume_ratio': 2.8,           # Volume vs average
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_body_pct: float = 70.0,
        min_size_ratio: float = 2.0,
        min_candle_pips: float = 50.0,
        volume_confirmation: bool = True,
        volume_ratio_threshold: float = 1.5
    ):
        """
        Initialize InstitutionalCandleAnalyzer.

        Args:
            min_body_pct: Minimum body % of range (default: 70%)
            min_size_ratio: Minimum size vs average (default: 2.0x)
            min_candle_pips: Minimum candle size (default: 50 pips)
            volume_confirmation: Require high volume (default: True)
            volume_ratio_threshold: Volume ratio threshold (default: 1.5x)
        """
        self.min_body_pct = min_body_pct
        self.min_size_ratio = min_size_ratio
        self.min_candle_pips = min_candle_pips
        self.volume_confirmation = volume_confirmation
        self.volume_ratio_threshold = volume_ratio_threshold

        config = {
            'min_body_pct': min_body_pct,
            'min_size_ratio': min_size_ratio,
            'min_candle_pips': min_candle_pips,
            'volume_confirmation': volume_confirmation,
            'volume_ratio_threshold': volume_ratio_threshold
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect institutional candles.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of institutional candle events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        if self.volume_confirmation:
            required.append('volume')

        self._validate_required_columns(df, required)

        # Calculate average candle size
        df = df.copy()
        df['candle_range'] = df['high'] - df['low']
        df['avg_candle_size'] = df['candle_range'].rolling(window=20).mean()

        # Calculate volume MA if needed
        if self.volume_confirmation:
            df['volume_ma'] = df['volume'].rolling(window=20).mean()

        events = []

        for i in range(20, len(df)):
            candle = df.iloc[i]

            # Calculate candle metrics
            candle_range = candle['high'] - candle['low']
            if candle_range == 0:
                continue

            body_size = abs(candle['close'] - candle['open'])
            upper_wick = candle['high'] - max(candle['open'], candle['close'])
            lower_wick = min(candle['open'], candle['close']) - candle['low']

            # Calculate percentages
            body_pct = (body_size / candle_range) * 100
            upper_wick_pct = (upper_wick / candle_range) * 100
            lower_wick_pct = (lower_wick / candle_range) * 100

            # Check body dominance
            if body_pct < self.min_body_pct:
                continue

            # Check candle size
            if candle_range < self.min_candle_pips:
                continue

            # Check size ratio vs average
            avg_size = candle['avg_candle_size']
            if pd.isna(avg_size) or avg_size == 0:
                continue

            size_ratio = candle_range / avg_size
            if size_ratio < self.min_size_ratio:
                continue

            # Volume confirmation
            volume_ratio = None
            volume_ok = True

            if self.volume_confirmation:
                volume_ma = candle['volume_ma']
                if pd.isna(volume_ma) or volume_ma == 0:
                    continue

                volume_ratio = candle['volume'] / volume_ma
                volume_ok = volume_ratio >= self.volume_ratio_threshold

            if not volume_ok:
                continue

            # Determine direction
            direction = 'bullish' if candle['close'] > candle['open'] else 'bearish'

            events.append({
                'type': 'institutional_candle',
                'direction': direction,
                'ts': candle['ts'],
                'open': candle['open'],
                'close': candle['close'],
                'high': candle['high'],
                'low': candle['low'],
                'candle_size_pips': candle_range,
                'body_size_pips': body_size,
                'body_pct': body_pct,
                'upper_wick_pct': upper_wick_pct,
                'lower_wick_pct': lower_wick_pct,
                'size_ratio': size_ratio,
                'volume': candle['volume'] if 'volume' in candle else None,
                'volume_ratio': volume_ratio,
                'strength': self._calc_strength(body_pct, size_ratio, volume_ratio)
            })

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            total_candles=len(events),
            bullish=len([e for e in events if e['direction'] == 'bullish']),
            bearish=len([e for e in events if e['direction'] == 'bearish'])
        )

        return events

    def _calc_strength(
        self,
        body_pct: float,
        size_ratio: float,
        volume_ratio: float
    ) -> str:
        """Calculate institutional candle strength."""

        score = 0

        # Body dominance
        if body_pct >= 90:
            score += 2
        elif body_pct >= 80:
            score += 1

        # Size ratio
        if size_ratio >= 3.0:
            score += 2
        elif size_ratio >= 2.0:
            score += 1

        # Volume confirmation
        if volume_ratio and volume_ratio >= 2.0:
            score += 1

        if score >= 4:
            return 'strong'
        elif score >= 2:
            return 'medium'
        else:
            return 'weak'
