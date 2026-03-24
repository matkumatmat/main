"""
Breaker Block Analyzer - Failed Order Blocks that flip to opposite zones.

Detects Order Blocks that failed to hold and flipped into opposite
support/resistance zones - key reversal signals in ICT methodology.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class BreakerBlockAnalyzer(BaseAnalyzer):
    """
    Detect Breaker Blocks (failed OBs that flip).

    Breaker Block = OB that failed to hold, now acts as opposite zone.
    - Bullish OB broken down → Bearish Breaker (resistance)
    - Bearish OB broken up → Bullish Breaker (support)

    Pattern:
    1. Order Block forms
    2. Price breaks through OB (failure)
    3. Price returns to OB zone (now acts as opposite S/R)

    Output format:
    [
        {
            'type': 'bullish_breaker',
            'ts': pd.Timestamp,
            'top': 65350.0,
            'bottom': 65250.0,
            'original_ob_type': 'bearish_ob',
            'break_ts': pd.Timestamp,
            'retest_ts': pd.Timestamp,
            'is_confirmed': True,
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_break_pips: float = 10.0,
        retest_bars: int = 10,
        use_body_only: bool = True
    ):
        """
        Initialize BreakerBlockAnalyzer.

        Args:
            min_break_pips: Minimum break distance to qualify (default: 10 pips)
            retest_bars: Bars to wait for retest confirmation (default: 10)
            use_body_only: Use candle body or full range (default: True)
        """
        self.min_break_pips = min_break_pips
        self.retest_bars = retest_bars
        self.use_body_only = use_body_only

        config = {
            'min_break_pips': min_break_pips,
            'retest_bars': retest_bars,
            'use_body_only': use_body_only
        }
        super().__init__(**config)

    def analyze(
        self,
        df: pd.DataFrame,
        ob_events: List[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Detect Breaker Blocks from Order Block events.

        Args:
            df: Processed DataFrame with OHLCV data
            ob_events: Order Block events from OrderBlockAnalyzer

        Returns:
            List of breaker block events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        if ob_events:
            events = self._detect_from_ob(df, ob_events)
        else:
            events = self._detect_simple(df)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            bullish_breakers=len([e for e in events if e['type'] == 'bullish_breaker']),
            bearish_breakers=len([e for e in events if e['type'] == 'bearish_breaker']),
            with_sweep=len([e for e in events if e.get('has_sweep', False)])
        )

        return events

    def _detect_from_ob(
        self,
        df: pd.DataFrame,
        ob_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect breakers from known Order Blocks."""
        events = []

        for ob in ob_events:
            ob_type = ob['type']
            ob_top = ob['top']
            ob_bottom = ob['bottom']
            ob_ts = ob['ts']

            # Find OB index
            ob_idx = df[df['ts'] == ob_ts].index
            if len(ob_idx) == 0:
                continue

            ob_idx = ob_idx[0]
            future_df = df.iloc[ob_idx + 1:]

            # Check if OB was broken
            break_info = self._check_ob_break(future_df, ob_type, ob_top, ob_bottom)

            if break_info:
                # Check for retest after break
                retest_info = self._check_retest(
                    df,
                    break_info['break_idx'],
                    ob_type,
                    ob_top,
                    ob_bottom
                )

                if retest_info:
                    # Breaker confirmed
                    breaker_type = 'bullish_breaker' if ob_type == 'bearish_ob' else 'bearish_breaker'

                    # Check if there was liquidity sweep before break
                    has_sweep = self._check_liquidity_sweep(
                        df, ob_idx, break_info['break_idx'], ob_type, ob_top, ob_bottom
                    )

                    events.append({
                        'type': breaker_type,
                        'ts': ob_ts,
                        'top': ob_top,
                        'bottom': ob_bottom,
                        'original_ob_type': ob_type,
                        'break_ts': break_info['break_ts'],
                        'break_price': break_info['break_price'],
                        'retest_ts': retest_info['retest_ts'],
                        'retest_price': retest_info['retest_price'],
                        'has_sweep': has_sweep,
                        'is_confirmed': True,
                        'strength': self._calc_strength(break_info, retest_info)
                    })

        return events

    def _detect_simple(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Simple breaker detection - strong rejection + flip pattern."""
        events = []
        lookback = 20

        for i in range(lookback, len(df) - self.retest_bars):
            current = df.iloc[i]
            recent = df.iloc[i - lookback:i]

            # Bullish breaker pattern (resistance flip to support)
            if current['close'] > current['open']:
                recent_high = recent['high'].max()

                # Did price break above recent high?
                if current['high'] > recent_high + self.min_break_pips:
                    # Check for retest as support
                    future = df.iloc[i + 1:i + 1 + self.retest_bars]

                    for idx, row in future.iterrows():
                        # Price returns to breakout level
                        if row['low'] <= recent_high <= row['high']:
                            # Holds as support
                            if row['close'] > recent_high:
                                ob_top = recent_high + 10
                                ob_bottom = recent_high - 10

                                events.append({
                                    'type': 'bullish_breaker',
                                    'ts': current['ts'],
                                    'top': ob_top,
                                    'bottom': ob_bottom,
                                    'original_ob_type': 'bearish_ob',
                                    'break_ts': current['ts'],
                                    'break_price': current['high'],
                                    'retest_ts': row['ts'],
                                    'retest_price': row['low'],
                                    'has_sweep': True,  # Simple detection assumes sweep
                                    'is_confirmed': True,
                                    'strength': 'medium'
                                })
                                break

            # Bearish breaker pattern (support flip to resistance)
            elif current['close'] < current['open']:
                recent_low = recent['low'].min()

                if current['low'] < recent_low - self.min_break_pips:
                    future = df.iloc[i + 1:i + 1 + self.retest_bars]

                    for idx, row in future.iterrows():
                        if row['low'] <= recent_low <= row['high']:
                            if row['close'] < recent_low:
                                ob_top = recent_low + 10
                                ob_bottom = recent_low - 10

                                events.append({
                                    'type': 'bearish_breaker',
                                    'ts': current['ts'],
                                    'top': ob_top,
                                    'bottom': ob_bottom,
                                    'original_ob_type': 'bullish_ob',
                                    'break_ts': current['ts'],
                                    'break_price': current['low'],
                                    'retest_ts': row['ts'],
                                    'retest_price': row['high'],
                                    'has_sweep': True,  # Simple detection assumes sweep
                                    'is_confirmed': True,
                                    'strength': 'medium'
                                })
                                break

        return events

    def _check_ob_break(
        self,
        future_df: pd.DataFrame,
        ob_type: str,
        ob_top: float,
        ob_bottom: float
    ) -> Dict[str, Any]:
        """Check if OB was broken."""
        for idx, row in future_df.iterrows():
            if ob_type == 'bullish_ob':
                # Bullish OB broken when price closes below bottom
                if self.use_body_only:
                    if row['close'] < ob_bottom - self.min_break_pips:
                        return {
                            'break_idx': idx,
                            'break_ts': row['ts'],
                            'break_price': row['close']
                        }
                else:
                    if row['low'] < ob_bottom - self.min_break_pips:
                        return {
                            'break_idx': idx,
                            'break_ts': row['ts'],
                            'break_price': row['low']
                        }

            elif ob_type == 'bearish_ob':
                # Bearish OB broken when price closes above top
                if self.use_body_only:
                    if row['close'] > ob_top + self.min_break_pips:
                        return {
                            'break_idx': idx,
                            'break_ts': row['ts'],
                            'break_price': row['close']
                        }
                else:
                    if row['high'] > ob_top + self.min_break_pips:
                        return {
                            'break_idx': idx,
                            'break_ts': row['ts'],
                            'break_price': row['high']
                        }

        return None

    def _check_retest(
        self,
        df: pd.DataFrame,
        break_idx: int,
        original_ob_type: str,
        ob_top: float,
        ob_bottom: float
    ) -> Dict[str, Any]:
        """Check if price retests OB zone after break."""
        future_df = df.iloc[break_idx + 1:break_idx + 1 + self.retest_bars]
        ob_mid = (ob_top + ob_bottom) / 2

        for idx, row in future_df.iterrows():
            # Check if price returns to OB zone
            if row['low'] <= ob_mid <= row['high']:
                # Check if it holds as opposite zone
                if original_ob_type == 'bullish_ob':
                    # Should now act as resistance
                    if row['close'] < ob_mid:
                        return {
                            'retest_ts': row['ts'],
                            'retest_price': row['high']
                        }
                elif original_ob_type == 'bearish_ob':
                    # Should now act as support
                    if row['close'] > ob_mid:
                        return {
                            'retest_ts': row['ts'],
                            'retest_price': row['low']
                        }

        return None

    def _calc_strength(
        self,
        break_info: Dict[str, Any],
        retest_info: Dict[str, Any]
    ) -> str:
        """Calculate breaker strength based on break and retest."""
        # Simple strength calculation
        # TODO: Add volume, wick analysis, etc for better strength calc
        return 'strong'

    def _check_liquidity_sweep(
        self,
        df: pd.DataFrame,
        ob_idx: int,
        break_idx: int,
        ob_type: str,
        ob_top: float,
        ob_bottom: float
    ) -> bool:
        """
        Check if there was liquidity sweep before OB break.

        Liquidity sweep = Price went beyond recent high/low before breaking OB.
        This differentiates true Breaker Blocks (with sweep) from simple
        Mitigation Blocks (OB failed without sweep).

        Returns:
            True if liquidity sweep detected, False otherwise
        """
        # Get candles between OB formation and break
        between_df = df.iloc[ob_idx + 1:break_idx]

        if len(between_df) == 0:
            return False

        # For bullish OB (broken down), check if price swept above recent highs first
        if ob_type == 'bullish_ob':
            # Get recent highs before OB
            lookback = min(20, ob_idx)
            recent_df = df.iloc[max(0, ob_idx - lookback):ob_idx]
            recent_high = recent_df['high'].max() if len(recent_df) > 0 else ob_top

            # Check if price swept above recent high before breaking OB
            sweep_detected = between_df['high'].max() > recent_high + 5  # 5 pips tolerance

            return sweep_detected

        # For bearish OB (broken up), check if price swept below recent lows first
        elif ob_type == 'bearish_ob':
            # Get recent lows before OB
            lookback = min(20, ob_idx)
            recent_df = df.iloc[max(0, ob_idx - lookback):ob_idx]
            recent_low = recent_df['low'].min() if len(recent_df) > 0 else ob_bottom

            # Check if price swept below recent low before breaking OB
            sweep_detected = between_df['low'].min() < recent_low - 5  # 5 pips tolerance

            return sweep_detected

        return False
