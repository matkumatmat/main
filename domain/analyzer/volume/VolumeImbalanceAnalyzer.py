"""
Volume Imbalance Analyzer - Volume spikes and price movement correlation.

Detects volume imbalances - situations where volume spikes significantly
with or without corresponding price movement (divergence signals).
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class VolumeImbalanceAnalyzer(BaseAnalyzer):
    """
    Detect volume imbalances and divergences.

    Volume Imbalance = Unusual volume patterns:
    - High volume + large move = confirmation
    - High volume + small move = potential reversal
    - Low volume + large move = weak move (likely reversal)
    - Low volume + small move = consolidation

    Output format:
    [
        {
            'type': 'volume_imbalance',
            'ts': pd.Timestamp,
            'imbalance_type': 'high_vol_small_move',  # Pattern type
            'volume': 150000.0,
            'volume_ma': 50000.0,
            'volume_spike_ratio': 3.0,     # volume / MA
            'price_move_pips': 30.0,
            'expected_move_pips': 120.0,   # Based on volume
            'imbalance_severity': 'high',  # 'low', 'medium', 'high'
            'signal': 'potential_reversal' # Interpretation
        },
        ...
    ]
    """

    def __init__(
        self,
        volume_ma_period: int = 20,
        volume_spike_threshold: float = 2.0,
        low_volume_threshold: float = 0.5
    ):
        """
        Initialize VolumeImbalanceAnalyzer.

        Args:
            volume_ma_period: Volume MA period (default: 20)
            volume_spike_threshold: Ratio for high volume (default: 2.0x MA)
            low_volume_threshold: Ratio for low volume (default: 0.5x MA)
        """
        self.volume_ma_period = volume_ma_period
        self.volume_spike_threshold = volume_spike_threshold
        self.low_volume_threshold = low_volume_threshold

        config = {
            'volume_ma_period': volume_ma_period,
            'volume_spike_threshold': volume_spike_threshold,
            'low_volume_threshold': low_volume_threshold
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect volume imbalances.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of volume imbalance events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'close', 'volume', 'ts']
        self._validate_required_columns(df, required)

        # Calculate volume MA
        df = df.copy()
        df['volume_ma'] = df['volume'].rolling(window=self.volume_ma_period).mean()

        events = []

        for i in range(self.volume_ma_period, len(df)):
            current = df.iloc[i]

            # Skip if volume MA not available
            if pd.isna(current['volume_ma']) or current['volume_ma'] == 0:
                continue

            volume_ratio = current['volume'] / current['volume_ma']

            # Calculate price move
            price_move = abs(current['close'] - current['open'])

            # Detect imbalance patterns
            imbalance = self._detect_imbalance(
                current, volume_ratio, price_move
            )

            if imbalance:
                events.append(imbalance)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            total_imbalances=len(events),
            high_vol_small_move=len([e for e in events if e['imbalance_type'] == 'high_vol_small_move']),
            low_vol_large_move=len([e for e in events if e['imbalance_type'] == 'low_vol_large_move'])
        )

        return events

    def _detect_imbalance(
        self,
        candle: pd.Series,
        volume_ratio: float,
        price_move: float
    ) -> Dict[str, Any]:
        """Detect volume imbalance patterns."""

        # Calculate expected move based on volume
        # Higher volume should correlate with larger moves
        expected_move = self._calculate_expected_move(volume_ratio)

        # High volume spike
        if volume_ratio >= self.volume_spike_threshold:
            # High volume + small move = potential reversal
            if price_move < expected_move * 0.3:
                return {
                    'type': 'volume_imbalance',
                    'ts': candle['ts'],
                    'imbalance_type': 'high_vol_small_move',
                    'volume': candle['volume'],
                    'volume_ma': candle['volume_ma'],
                    'volume_spike_ratio': volume_ratio,
                    'price_move_pips': price_move,
                    'expected_move_pips': expected_move,
                    'imbalance_severity': self._calc_severity(volume_ratio, price_move, expected_move),
                    'signal': 'potential_reversal'
                }

            # High volume + large move = confirmation
            elif price_move >= expected_move * 0.7:
                return {
                    'type': 'volume_imbalance',
                    'ts': candle['ts'],
                    'imbalance_type': 'high_vol_large_move',
                    'volume': candle['volume'],
                    'volume_ma': candle['volume_ma'],
                    'volume_spike_ratio': volume_ratio,
                    'price_move_pips': price_move,
                    'expected_move_pips': expected_move,
                    'imbalance_severity': 'low',
                    'signal': 'trend_confirmation'
                }

        # Low volume
        elif volume_ratio <= self.low_volume_threshold:
            # Low volume + large move = weak move (likely reversal)
            if price_move > 50:  # Arbitrary threshold
                return {
                    'type': 'volume_imbalance',
                    'ts': candle['ts'],
                    'imbalance_type': 'low_vol_large_move',
                    'volume': candle['volume'],
                    'volume_ma': candle['volume_ma'],
                    'volume_spike_ratio': volume_ratio,
                    'price_move_pips': price_move,
                    'expected_move_pips': expected_move,
                    'imbalance_severity': self._calc_severity(volume_ratio, price_move, expected_move),
                    'signal': 'weak_move'
                }

        return None

    def _calculate_expected_move(self, volume_ratio: float) -> float:
        """Calculate expected price move based on volume."""
        # Simple linear relationship: higher volume = larger expected move
        base_move = 50  # pips
        return base_move * volume_ratio

    def _calc_severity(
        self,
        volume_ratio: float,
        actual_move: float,
        expected_move: float
    ) -> str:
        """Calculate imbalance severity."""

        # Calculate deviation from expected
        if expected_move == 0:
            return 'low'

        deviation = abs(actual_move - expected_move) / expected_move

        if deviation >= 0.7:
            return 'high'
        elif deviation >= 0.4:
            return 'medium'
        else:
            return 'low'
