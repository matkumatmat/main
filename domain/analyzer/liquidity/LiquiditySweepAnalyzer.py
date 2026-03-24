"""
Liquidity Sweep Analyzer - Stop hunts and liquidity grabs.

Detects when price sweeps liquidity pools (internal/external) and reverses.
Classic stop hunt pattern before institutional entry.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class LiquiditySweepAnalyzer(BaseAnalyzer):
    """
    Detect liquidity sweep events (stop hunts).

    Liquidity sweep = Price breaks liquidity level, takes stops, then reverses.
    Common before institutional entries in opposite direction.

    Pattern:
    1. Price approaches liquidity level (high/low)
    2. Price breaks above/below level (sweep)
    3. Price reverses quickly (confirmation)

    Output format:
    [
        {
            'type': 'sweep_high',        # 'sweep_high' or 'sweep_low'
            'sweep_ts': pd.Timestamp,    # Sweep candle timestamp
            'sweep_price': 65520.0,      # Highest point of sweep
            'liquidity_level': 65500.0,  # Level that was swept
            'reversal_ts': pd.Timestamp, # Reversal confirmation timestamp
            'reversal_price': 65450.0,   # Reversal price
            'wick_size_pips': 70.0,      # Size of sweep wick
            'is_confirmed': True         # Reversal confirmed
        },
        ...
    ]
    """

    def __init__(
        self,
        min_wick_pips: float = 10.0,
        reversal_bars: int = 3,
        reversal_threshold_pct: float = 0.5
    ):
        """
        Initialize LiquiditySweepAnalyzer.

        Args:
            min_wick_pips: Minimum wick size to qualify as sweep (default: 10 pips)
            reversal_bars: Bars to confirm reversal (default: 3)
            reversal_threshold_pct: % of sweep that must reverse (default: 50%)
        """
        self.min_wick_pips = min_wick_pips
        self.reversal_bars = reversal_bars
        self.reversal_threshold_pct = reversal_threshold_pct

        config = {
            'min_wick_pips': min_wick_pips,
            'reversal_bars': reversal_bars,
            'reversal_threshold_pct': reversal_threshold_pct
        }
        super().__init__(**config)

    def analyze(
        self,
        df: pd.DataFrame,
        liquidity_levels: List[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Detect liquidity sweep events.

        Args:
            df: Processed DataFrame with OHLCV data
            liquidity_levels: Optional liquidity levels from Internal/External analyzers

        Returns:
            List of liquidity sweep events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        if liquidity_levels:
            events = self._detect_sweeps_with_levels(df, liquidity_levels)
        else:
            events = self._detect_sweeps_simple(df)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['sweep_ts'])

        self._log_analysis_complete(
            events,
            sweep_highs=len([e for e in events if e['type'] == 'sweep_high']),
            sweep_lows=len([e for e in events if e['type'] == 'sweep_low'])
        )

        return events

    def _detect_sweeps_with_levels(
        self,
        df: pd.DataFrame,
        liquidity_levels: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect sweeps at known liquidity levels."""
        events = []

        for i in range(len(df) - self.reversal_bars):
            current = df.iloc[i]

            # Check each liquidity level
            for level in liquidity_levels:
                if level.get('is_swept'):
                    continue

                level_price = level['price']
                level_type = level['type']

                # Sweep low (bullish reversal)
                if 'low' in level_type and current['low'] <= level_price:
                    wick = current['close'] - current['low'] if current['close'] > current['open'] else current['open'] - current['low']

                    if wick >= self.min_wick_pips:
                        reversal = self._check_reversal(df, i, 'bullish', current['low'])
                        if reversal:
                            events.append({
                                'type': 'sweep_low',
                                'sweep_ts': current['ts'],
                                'sweep_price': current['low'],
                                'liquidity_level': level_price,
                                'reversal_ts': reversal['ts'],
                                'reversal_price': reversal['price'],
                                'wick_size_pips': wick,
                                'is_confirmed': True
                            })
                            level['is_swept'] = True
                            level['sweep_ts'] = current['ts']

                # Sweep high (bearish reversal)
                elif 'high' in level_type and current['high'] >= level_price:
                    wick = current['high'] - current['close'] if current['close'] > current['open'] else current['high'] - current['open']

                    if wick >= self.min_wick_pips:
                        reversal = self._check_reversal(df, i, 'bearish', current['high'])
                        if reversal:
                            events.append({
                                'type': 'sweep_high',
                                'sweep_ts': current['ts'],
                                'sweep_price': current['high'],
                                'liquidity_level': level_price,
                                'reversal_ts': reversal['ts'],
                                'reversal_price': reversal['price'],
                                'wick_size_pips': wick,
                                'is_confirmed': True
                            })
                            level['is_swept'] = True
                            level['sweep_ts'] = current['ts']

        return events

    def _detect_sweeps_simple(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Simple sweep detection using wick analysis."""
        events = []
        lookback = 20

        for i in range(lookback, len(df) - self.reversal_bars):
            current = df.iloc[i]
            recent = df.iloc[i - lookback:i]
            recent_high = recent['high'].max()
            recent_low = recent['low'].min()

            # Bullish sweep (long lower wick below recent low)
            lower_wick = current['close'] - current['low'] if current['close'] > current['open'] else current['open'] - current['low']

            if lower_wick >= self.min_wick_pips and current['low'] < recent_low:
                reversal = self._check_reversal(df, i, 'bullish', current['low'])
                if reversal:
                    events.append({
                        'type': 'sweep_low',
                        'sweep_ts': current['ts'],
                        'sweep_price': current['low'],
                        'liquidity_level': recent_low,
                        'reversal_ts': reversal['ts'],
                        'reversal_price': reversal['price'],
                        'wick_size_pips': lower_wick,
                        'is_confirmed': True
                    })

            # Bearish sweep (long upper wick above recent high)
            upper_wick = current['high'] - current['close'] if current['close'] > current['open'] else current['high'] - current['open']

            if upper_wick >= self.min_wick_pips and current['high'] > recent_high:
                reversal = self._check_reversal(df, i, 'bearish', current['high'])
                if reversal:
                    events.append({
                        'type': 'sweep_high',
                        'sweep_ts': current['ts'],
                        'sweep_price': current['high'],
                        'liquidity_level': recent_high,
                        'reversal_ts': reversal['ts'],
                        'reversal_price': reversal['price'],
                        'wick_size_pips': upper_wick,
                        'is_confirmed': True
                    })

        return events

    def _check_reversal(
        self,
        df: pd.DataFrame,
        sweep_index: int,
        direction: str,
        sweep_price: float
    ) -> Dict[str, Any]:
        """Check if price reverses after sweep."""
        next_bars = df.iloc[sweep_index + 1:sweep_index + 1 + self.reversal_bars]

        if direction == 'bullish':
            max_high = next_bars['high'].max()
            reversal_distance = max_high - sweep_price
            required = abs(sweep_price - df.iloc[sweep_index]['close']) * self.reversal_threshold_pct

            if reversal_distance >= required:
                reversal_idx = next_bars['high'].idxmax()
                return {'ts': df.loc[reversal_idx, 'ts'], 'price': max_high}

        elif direction == 'bearish':
            min_low = next_bars['low'].min()
            reversal_distance = sweep_price - min_low
            required = abs(df.iloc[sweep_index]['close'] - sweep_price) * self.reversal_threshold_pct

            if reversal_distance >= required:
                reversal_idx = next_bars['low'].idxmin()
                return {'ts': df.loc[reversal_idx, 'ts'], 'price': min_low}

        return None
