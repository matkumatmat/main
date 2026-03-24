"""
Rejection Block Analyzer - Strong rejection zones with long wicks.

Detects zones where price was strongly rejected (long wicks) - indicates
institutional defense of levels, key S/R zones in price action analysis.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class RejectionBlockAnalyzer(BaseAnalyzer):
    """
    Detect Rejection Blocks (strong rejection zones).

    Rejection Block = Candle with long wick showing strong rejection.
    - Bullish rejection: Long lower wick, price rejected down
    - Bearish rejection: Long upper wick, price rejected up

    Pattern:
    1. Candle forms with long wick (>50% of range)
    2. Body small relative to wick
    3. Optional: High volume confirmation

    Output format:
    [
        {
            'type': 'bullish_rejection',
            'ts': pd.Timestamp,
            'top': 65400.0,
            'bottom': 65200.0,
            'rejection_price': 65200.0,
            'wick_pct': 75.0,
            'body_pct': 25.0,
            'volume_confirmed': True,
            'is_retested': False,
            'retest_ts': None,
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_wick_pct: float = 50.0,
        max_body_pct: float = 40.0,
        min_wick_pips: float = 15.0,
        volume_confirmation: bool = False,
        volume_threshold: float = 1.5
    ):
        """
        Initialize RejectionBlockAnalyzer.

        Args:
            min_wick_pct: Minimum wick % of total range (default: 50%)
            max_body_pct: Maximum body % of total range (default: 40%)
            min_wick_pips: Minimum wick size in pips (default: 15)
            volume_confirmation: Require high volume (default: False)
            volume_threshold: Volume multiplier vs average (default: 1.5x)
        """
        self.min_wick_pct = min_wick_pct
        self.max_body_pct = max_body_pct
        self.min_wick_pips = min_wick_pips
        self.volume_confirmation = volume_confirmation
        self.volume_threshold = volume_threshold

        config = {
            'min_wick_pct': min_wick_pct,
            'max_body_pct': max_body_pct,
            'min_wick_pips': min_wick_pips,
            'volume_confirmation': volume_confirmation,
            'volume_threshold': volume_threshold
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect Rejection Blocks.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of rejection block events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        if self.volume_confirmation:
            required.append('volume')

        self._validate_required_columns(df, required)

        # Calculate volume MA if needed
        if self.volume_confirmation:
            df = df.copy()
            df['volume_ma'] = df['volume'].rolling(window=20).mean()

        events = []

        for i in range(len(df)):
            current = df.iloc[i]

            # Calculate candle metrics
            candle_range = current['high'] - current['low']
            if candle_range == 0:
                continue

            body_size = abs(current['close'] - current['open'])
            upper_wick = current['high'] - max(current['open'], current['close'])
            lower_wick = min(current['open'], current['close']) - current['low']

            # Calculate percentages
            upper_wick_pct = (upper_wick / candle_range) * 100
            lower_wick_pct = (lower_wick / candle_range) * 100
            body_pct = (body_size / candle_range) * 100

            # Volume check
            volume_ok = True
            if self.volume_confirmation and i >= 20:
                volume_ok = current['volume'] >= current['volume_ma'] * self.volume_threshold

            # Bullish rejection (long lower wick)
            if (lower_wick_pct >= self.min_wick_pct and
                body_pct <= self.max_body_pct and
                lower_wick >= self.min_wick_pips and
                volume_ok):

                events.append({
                    'type': 'bullish_rejection',
                    'ts': current['ts'],
                    'top': current['high'],
                    'bottom': current['low'],
                    'rejection_price': current['low'],
                    'wick_pct': lower_wick_pct,
                    'body_pct': body_pct,
                    'wick_size_pips': lower_wick,
                    'volume_confirmed': volume_ok if self.volume_confirmation else None,
                    'is_retested': False,
                    'retest_ts': None,
                    'strength': self._calc_strength(lower_wick_pct, body_pct, volume_ok)
                })

            # Bearish rejection (long upper wick)
            elif (upper_wick_pct >= self.min_wick_pct and
                  body_pct <= self.max_body_pct and
                  upper_wick >= self.min_wick_pips and
                  volume_ok):

                events.append({
                    'type': 'bearish_rejection',
                    'ts': current['ts'],
                    'top': current['high'],
                    'bottom': current['low'],
                    'rejection_price': current['high'],
                    'wick_pct': upper_wick_pct,
                    'body_pct': body_pct,
                    'wick_size_pips': upper_wick,
                    'volume_confirmed': volume_ok if self.volume_confirmation else None,
                    'is_retested': False,
                    'retest_ts': None,
                    'strength': self._calc_strength(upper_wick_pct, body_pct, volume_ok)
                })

        # Check for retests
        events = self._check_retests(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            bullish_rejections=len([e for e in events if e['type'] == 'bullish_rejection']),
            bearish_rejections=len([e for e in events if e['type'] == 'bearish_rejection'])
        )

        return events

    def _calc_strength(
        self,
        wick_pct: float,
        body_pct: float,
        volume_confirmed: bool
    ) -> str:
        """Calculate rejection strength."""
        score = 0

        # Wick dominance
        if wick_pct >= 70:
            score += 2
        elif wick_pct >= 60:
            score += 1

        # Small body
        if body_pct <= 20:
            score += 2
        elif body_pct <= 30:
            score += 1

        # Volume
        if volume_confirmed:
            score += 1

        if score >= 4:
            return 'strong'
        elif score >= 2:
            return 'medium'
        else:
            return 'weak'

    def _check_retests(
        self,
        df: pd.DataFrame,
        rejections: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if rejection zones were retested."""
        for rejection in rejections:
            rejection_ts = rejection['ts']
            rejection_price = rejection['rejection_price']
            rejection_type = rejection['type']

            # Look for retest after rejection
            future_df = df[df['ts'] > rejection_ts]

            for _, row in future_df.iterrows():
                # Check if price returned to rejection level
                tolerance = 5  # pips

                if rejection_type == 'bullish_rejection':
                    # Check if price returned to low
                    if abs(row['low'] - rejection_price) <= tolerance:
                        rejection['is_retested'] = True
                        rejection['retest_ts'] = row['ts']
                        break

                elif rejection_type == 'bearish_rejection':
                    # Check if price returned to high
                    if abs(row['high'] - rejection_price) <= tolerance:
                        rejection['is_retested'] = True
                        rejection['retest_ts'] = row['ts']
                        break

        return rejections
