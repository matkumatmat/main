"""
Wick Analyzer - Rejection wicks and engineered liquidity.

Detects significant wicks - price rejection signals where smart money
engineered liquidity sweeps before reversing (stop hunts).
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class WickAnalyzer(BaseAnalyzer):
    """
    Detect rejection wicks (smart money footprint).

    Wick = Price rejection shown by long candle wick.
    - Bullish wick: Long lower wick (buyers rejected sellers)
    - Bearish wick: Long upper wick (sellers rejected buyers)

    Large wicks often indicate:
    - Liquidity engineering (stop hunts)
    - Strong support/resistance
    - Institutional order flow
    - Rejection of price levels

    Output format:
    [
        {
            'type': 'rejection_wick',
            'direction': 'bullish',        # 'bullish' or 'bearish'
            'ts': pd.Timestamp,
            'wick_price': 65150.0,         # Wick extreme (low for bullish)
            'close': 65700.0,
            'wick_size_pips': 150.0,
            'wick_pct': 75.0,              # Wick as % of total range
            'body_pct': 25.0,
            'candle_range_pips': 200.0,
            'wick_ratio': 3.0,             # Wick size vs average wick
            'volume': 125000.0,
            'volume_confirmed': True,
            'rejection_strength': 'strong',
            'signal': 'buy_signal'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_wick_pct: float = 60.0,
        min_wick_pips: float = 30.0,
        max_body_pct: float = 40.0,
        min_wick_ratio: float = 2.0,
        volume_confirmation: bool = False
    ):
        """
        Initialize WickAnalyzer.

        Args:
            min_wick_pct: Minimum wick % of range (default: 60%)
            min_wick_pips: Minimum wick size (default: 30 pips)
            max_body_pct: Maximum body % (default: 40%)
            min_wick_ratio: Minimum wick vs average (default: 2.0x)
            volume_confirmation: Require high volume (default: False)
        """
        self.min_wick_pct = min_wick_pct
        self.min_wick_pips = min_wick_pips
        self.max_body_pct = max_body_pct
        self.min_wick_ratio = min_wick_ratio
        self.volume_confirmation = volume_confirmation

        config = {
            'min_wick_pct': min_wick_pct,
            'min_wick_pips': min_wick_pips,
            'max_body_pct': max_body_pct,
            'min_wick_ratio': min_wick_ratio,
            'volume_confirmation': volume_confirmation
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect rejection wicks.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of rejection wick events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        if self.volume_confirmation:
            required.append('volume')

        self._validate_required_columns(df, required)

        # Calculate average wick sizes
        df = df.copy()
        df['upper_wick'] = df['high'] - df[['open', 'close']].max(axis=1)
        df['lower_wick'] = df[['open', 'close']].min(axis=1) - df['low']
        df['avg_upper_wick'] = df['upper_wick'].rolling(window=20).mean()
        df['avg_lower_wick'] = df['lower_wick'].rolling(window=20).mean()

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
            upper_wick = candle['upper_wick']
            lower_wick = candle['lower_wick']

            # Calculate percentages
            body_pct = (body_size / candle_range) * 100
            upper_wick_pct = (upper_wick / candle_range) * 100
            lower_wick_pct = (lower_wick / candle_range) * 100

            # Body should be small for rejection wicks
            if body_pct > self.max_body_pct:
                continue

            # Volume confirmation
            volume_ok = True
            if self.volume_confirmation:
                volume_ma = candle['volume_ma']
                if pd.isna(volume_ma) or volume_ma == 0:
                    continue
                volume_ok = candle['volume'] >= volume_ma * 1.2

            # Bullish rejection wick (long lower wick)
            if (lower_wick_pct >= self.min_wick_pct and
                lower_wick >= self.min_wick_pips):

                # Check wick ratio
                avg_lower_wick = candle['avg_lower_wick']
                if pd.isna(avg_lower_wick) or avg_lower_wick == 0:
                    wick_ratio = lower_wick / 10  # Default comparison
                else:
                    wick_ratio = lower_wick / avg_lower_wick

                if wick_ratio >= self.min_wick_ratio:
                    events.append({
                        'type': 'rejection_wick',
                        'direction': 'bullish',
                        'ts': candle['ts'],
                        'wick_price': candle['low'],
                        'open': candle['open'],
                        'close': candle['close'],
                        'high': candle['high'],
                        'low': candle['low'],
                        'wick_size_pips': lower_wick,
                        'wick_pct': lower_wick_pct,
                        'body_pct': body_pct,
                        'candle_range_pips': candle_range,
                        'wick_ratio': wick_ratio,
                        'volume': candle['volume'] if 'volume' in candle else None,
                        'volume_confirmed': volume_ok if self.volume_confirmation else None,
                        'rejection_strength': self._calc_strength(lower_wick_pct, wick_ratio, volume_ok),
                        'signal': 'buy_signal'
                    })

            # Bearish rejection wick (long upper wick)
            elif (upper_wick_pct >= self.min_wick_pct and
                  upper_wick >= self.min_wick_pips):

                # Check wick ratio
                avg_upper_wick = candle['avg_upper_wick']
                if pd.isna(avg_upper_wick) or avg_upper_wick == 0:
                    wick_ratio = upper_wick / 10
                else:
                    wick_ratio = upper_wick / avg_upper_wick

                if wick_ratio >= self.min_wick_ratio:
                    events.append({
                        'type': 'rejection_wick',
                        'direction': 'bearish',
                        'ts': candle['ts'],
                        'wick_price': candle['high'],
                        'open': candle['open'],
                        'close': candle['close'],
                        'high': candle['high'],
                        'low': candle['low'],
                        'wick_size_pips': upper_wick,
                        'wick_pct': upper_wick_pct,
                        'body_pct': body_pct,
                        'candle_range_pips': candle_range,
                        'wick_ratio': wick_ratio,
                        'volume': candle['volume'] if 'volume' in candle else None,
                        'volume_confirmed': volume_ok if self.volume_confirmation else None,
                        'rejection_strength': self._calc_strength(upper_wick_pct, wick_ratio, volume_ok),
                        'signal': 'sell_signal'
                    })

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            total_wicks=len(events),
            bullish_wicks=len([e for e in events if e['direction'] == 'bullish']),
            bearish_wicks=len([e for e in events if e['direction'] == 'bearish'])
        )

        return events

    def _calc_strength(
        self,
        wick_pct: float,
        wick_ratio: float,
        volume_confirmed: bool
    ) -> str:
        """Calculate rejection wick strength."""

        score = 0

        # Wick dominance
        if wick_pct >= 80:
            score += 2
        elif wick_pct >= 70:
            score += 1

        # Wick ratio
        if wick_ratio >= 3.0:
            score += 2
        elif wick_ratio >= 2.0:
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
