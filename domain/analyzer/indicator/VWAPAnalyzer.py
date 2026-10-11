"""
VWAP Analyzer - Detect VWAP-based trading patterns and signals.

Detects:
- Band touches (upper/lower 1σ, 2σ)
- VWAP crosses (bullish/bearish)
- VWAP bounces (support/resistance)
- VWAP rejections (failed breakout)
- Price distance from VWAP (overextension)
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class VWAPAnalyzer(BaseAnalyzer):
    """
    Detect VWAP-based trading patterns.

    Patterns:
    - Band Touch: Price touches ±1σ or ±2σ bands
    - VWAP Cross: Price crosses above/below VWAP center line
    - VWAP Bounce: Price touches VWAP and reverses (support/resistance)
    - VWAP Rejection: Price breaks VWAP but fails to sustain
    - Overextension: Price distance from VWAP exceeds threshold
    """

    def __init__(
        self,
        detect_band_touches: bool = True,
        detect_vwap_crosses: bool = True,
        detect_bounces: bool = True,
        detect_rejections: bool = True,
        detect_overextension: bool = True,
        bounce_lookback: int = 3,  # Candles to confirm bounce
        rejection_lookback: int = 5,  # Candles to confirm rejection
        overextension_threshold: float = 2.0  # StdDev multiplier
    ):
        """
        Args:
            detect_band_touches: Detect when price touches ±1σ or ±2σ bands
            detect_vwap_crosses: Detect when price crosses VWAP center line
            detect_bounces: Detect VWAP support/resistance bounces
            detect_rejections: Detect failed breakouts
            detect_overextension: Detect excessive price distance from VWAP
            bounce_lookback: Candles to confirm bounce reversal
            rejection_lookback: Candles to confirm rejection
            overextension_threshold: StdDev multiplier for overextension
        """
        self.detect_band_touches = detect_band_touches
        self.detect_vwap_crosses = detect_vwap_crosses
        self.detect_bounces = detect_bounces
        self.detect_rejections = detect_rejections
        self.detect_overextension = detect_overextension
        self.bounce_lookback = bounce_lookback
        self.rejection_lookback = rejection_lookback
        self.overextension_threshold = overextension_threshold

        config = {
            'detect_band_touches': detect_band_touches,
            'detect_vwap_crosses': detect_vwap_crosses,
            'detect_bounces': detect_bounces,
            'detect_rejections': detect_rejections,
            'detect_overextension': detect_overextension,
            'bounce_lookback': bounce_lookback,
            'rejection_lookback': rejection_lookback,
            'overextension_threshold': overextension_threshold
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect VWAP patterns and return events."""
        self._log_analysis_start(df)

        required = ['ts', 'open', 'high', 'low', 'close', 'vwap']
        self._validate_required_columns(df, required)

        events = []

        # Detect band touches
        if self.detect_band_touches and 'vwap_upper_1' in df.columns:
            events.extend(self._detect_band_touches(df))

        # Detect VWAP crosses
        if self.detect_vwap_crosses:
            events.extend(self._detect_vwap_crosses(df))

        # Detect bounces
        if self.detect_bounces:
            events.extend(self._detect_vwap_bounces(df))

        # Detect rejections
        if self.detect_rejections:
            events.extend(self._detect_vwap_rejections(df))

        # Detect overextension
        if self.detect_overextension and 'vwap_upper_2' in df.columns:
            events.extend(self._detect_overextension(df))

        self._log_analysis_complete(events)
        return events

    def _detect_band_touches(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect when price touches VWAP bands."""
        events = []

        for i in range(len(df)):
            ts = df['ts'].iloc[i]
            low = df['low'].iloc[i]
            high = df['high'].iloc[i]
            close = df['close'].iloc[i]
            vwap = df['vwap'].iloc[i]

            # Skip if VWAP is NaN (session break)
            if pd.isna(vwap):
                continue

            # Upper band touches
            if 'vwap_upper_1' in df.columns:
                upper_1 = df['vwap_upper_1'].iloc[i]
                if high >= upper_1 and not pd.isna(upper_1):
                    events.append({
                        'type': 'vwap_upper_1_touch',
                        'ts': ts,
                        'price': upper_1,
                        'close': close,
                        'direction': 'bearish',  # Overbought
                        'band': 'upper_1'
                    })

            if 'vwap_upper_2' in df.columns:
                upper_2 = df['vwap_upper_2'].iloc[i]
                if high >= upper_2 and not pd.isna(upper_2):
                    events.append({
                        'type': 'vwap_upper_2_touch',
                        'ts': ts,
                        'price': upper_2,
                        'close': close,
                        'direction': 'bearish',  # Extreme overbought
                        'band': 'upper_2'
                    })

            # Lower band touches
            if 'vwap_lower_1' in df.columns:
                lower_1 = df['vwap_lower_1'].iloc[i]
                if low <= lower_1 and not pd.isna(lower_1):
                    events.append({
                        'type': 'vwap_lower_1_touch',
                        'ts': ts,
                        'price': lower_1,
                        'close': close,
                        'direction': 'bullish',  # Oversold
                        'band': 'lower_1'
                    })

            if 'vwap_lower_2' in df.columns:
                lower_2 = df['vwap_lower_2'].iloc[i]
                if low <= lower_2 and not pd.isna(lower_2):
                    events.append({
                        'type': 'vwap_lower_2_touch',
                        'ts': ts,
                        'price': lower_2,
                        'close': close,
                        'direction': 'bullish',  # Extreme oversold
                        'band': 'lower_2'
                    })

        return events

    def _detect_vwap_crosses(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect when price crosses VWAP center line."""
        events = []

        for i in range(1, len(df)):
            ts = df['ts'].iloc[i]
            close = df['close'].iloc[i]
            close_prev = df['close'].iloc[i - 1]
            vwap = df['vwap'].iloc[i]
            vwap_prev = df['vwap'].iloc[i - 1]

            # Skip if VWAP is NaN
            if pd.isna(vwap) or pd.isna(vwap_prev):
                continue

            # Bullish cross (close crosses above VWAP)
            if close_prev <= vwap_prev and close > vwap:
                events.append({
                    'type': 'vwap_cross_bullish',
                    'ts': ts,
                    'price': vwap,
                    'close': close,
                    'direction': 'bullish'
                })

            # Bearish cross (close crosses below VWAP)
            elif close_prev >= vwap_prev and close < vwap:
                events.append({
                    'type': 'vwap_cross_bearish',
                    'ts': ts,
                    'price': vwap,
                    'close': close,
                    'direction': 'bearish'
                })

        return events

    def _detect_vwap_bounces(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect VWAP support/resistance bounces."""
        events = []

        for i in range(self.bounce_lookback, len(df)):
            ts = df['ts'].iloc[i]
            vwap = df['vwap'].iloc[i]

            if pd.isna(vwap):
                continue

            # Check if price touched VWAP and reversed
            lookback_slice = df.iloc[i - self.bounce_lookback:i + 1]

            # Bullish bounce (VWAP as support)
            touched_vwap_below = any(
                row['low'] <= row['vwap'] <= row['high']
                for _, row in lookback_slice.iterrows()
                if not pd.isna(row['vwap'])
            )

            if touched_vwap_below:
                # Check if price reversed up
                first_close = lookback_slice['close'].iloc[0]
                last_close = lookback_slice['close'].iloc[-1]

                if first_close < vwap < last_close:
                    events.append({
                        'type': 'vwap_bounce_bullish',
                        'ts': ts,
                        'price': vwap,
                        'close': last_close,
                        'direction': 'bullish',
                        'pattern': 'support'
                    })

            # Bearish bounce (VWAP as resistance)
            if touched_vwap_below:
                first_close = lookback_slice['close'].iloc[0]
                last_close = lookback_slice['close'].iloc[-1]

                if first_close > vwap > last_close:
                    events.append({
                        'type': 'vwap_bounce_bearish',
                        'ts': ts,
                        'price': vwap,
                        'close': last_close,
                        'direction': 'bearish',
                        'pattern': 'resistance'
                    })

        return events

    def _detect_vwap_rejections(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect failed VWAP breakouts (rejections)."""
        events = []

        for i in range(self.rejection_lookback, len(df)):
            ts = df['ts'].iloc[i]
            close = df['close'].iloc[i]
            vwap = df['vwap'].iloc[i]

            if pd.isna(vwap):
                continue

            lookback_slice = df.iloc[i - self.rejection_lookback:i + 1]

            # Bullish rejection (broke above VWAP but failed)
            broke_above = any(
                row['close'] > row['vwap']
                for _, row in lookback_slice.iloc[:-1].iterrows()
                if not pd.isna(row['vwap'])
            )

            if broke_above and close < vwap:
                events.append({
                    'type': 'vwap_rejection_bearish',
                    'ts': ts,
                    'price': vwap,
                    'close': close,
                    'direction': 'bearish',
                    'pattern': 'failed_breakout'
                })

            # Bearish rejection (broke below VWAP but failed)
            broke_below = any(
                row['close'] < row['vwap']
                for _, row in lookback_slice.iloc[:-1].iterrows()
                if not pd.isna(row['vwap'])
            )

            if broke_below and close > vwap:
                events.append({
                    'type': 'vwap_rejection_bullish',
                    'ts': ts,
                    'price': vwap,
                    'close': close,
                    'direction': 'bullish',
                    'pattern': 'failed_breakdown'
                })

        return events

    def _detect_overextension(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect excessive price distance from VWAP."""
        events = []

        for i in range(len(df)):
            ts = df['ts'].iloc[i]
            close = df['close'].iloc[i]
            vwap = df['vwap'].iloc[i]
            upper_2 = df['vwap_upper_2'].iloc[i]
            lower_2 = df['vwap_lower_2'].iloc[i]

            if pd.isna(vwap) or pd.isna(upper_2) or pd.isna(lower_2):
                continue

            # Bullish overextension (above +2σ)
            if close > upper_2:
                distance_stddev = (close - vwap) / (upper_2 - vwap) * 2
                if distance_stddev >= self.overextension_threshold:
                    events.append({
                        'type': 'vwap_overextension_bearish',
                        'ts': ts,
                        'price': close,
                        'vwap': vwap,
                        'distance_stddev': distance_stddev,
                        'direction': 'bearish',  # Mean reversion expected
                        'pattern': 'overextended_upside'
                    })

            # Bearish overextension (below -2σ)
            elif close < lower_2:
                distance_stddev = (vwap - close) / (vwap - lower_2) * 2
                if distance_stddev >= self.overextension_threshold:
                    events.append({
                        'type': 'vwap_overextension_bullish',
                        'ts': ts,
                        'price': close,
                        'vwap': vwap,
                        'distance_stddev': distance_stddev,
                        'direction': 'bullish',  # Mean reversion expected
                        'pattern': 'overextended_downside'
                    })

        return events
