"""
Volatility Expansion Analyzer - ATR expansion detection.

Detects volatility expansion periods - when ATR increases significantly,
often indicating trend acceleration or breakout conditions.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class VolatilityExpansionAnalyzer(BaseAnalyzer):
    """
    Detect volatility expansion events.

    Volatility Expansion = ATR increases significantly above average.
    - Indicates trend acceleration
    - Breakout from consolidation
    - Increased market activity

    Useful for:
    - Identifying breakout conditions
    - Adjusting position sizing
    - Setting wider stops in volatile conditions

    Output format:
    [
        {
            'type': 'volatility_expansion',
            'ts': pd.Timestamp,
            'atr': 180.0,
            'atr_ma': 100.0,
            'expansion_ratio': 1.8,        # atr / atr_ma
            'expansion_pct': 80.0,         # % increase
            'volatility_regime': 'high',   # 'low', 'medium', 'high', 'extreme'
            'duration_bars': 5,            # How long expansion lasted
            'peak_atr': 200.0,
            'is_contracting': False,
            'signal': 'breakout_conditions'
        },
        ...
    ]
    """

    def __init__(
        self,
        atr_period: int = 14,
        atr_ma_period: int = 20,
        expansion_threshold: float = 1.5,
        extreme_threshold: float = 2.5
    ):
        """
        Initialize VolatilityExpansionAnalyzer.

        Args:
            atr_period: ATR calculation period (default: 14)
            atr_ma_period: ATR moving average period (default: 20)
            expansion_threshold: Ratio for expansion (default: 1.5x)
            extreme_threshold: Ratio for extreme expansion (default: 2.5x)
        """
        self.atr_period = atr_period
        self.atr_ma_period = atr_ma_period
        self.expansion_threshold = expansion_threshold
        self.extreme_threshold = extreme_threshold

        config = {
            'atr_period': atr_period,
            'atr_ma_period': atr_ma_period,
            'expansion_threshold': expansion_threshold,
            'extreme_threshold': extreme_threshold
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect volatility expansion events.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of volatility expansion events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        # Calculate ATR if not exists
        if 'atr' not in df.columns:
            df = df.copy()
            df['atr'] = self._calculate_atr(df)

        # Calculate ATR moving average
        df = df.copy()
        df['atr_ma'] = df['atr'].rolling(window=self.atr_ma_period).mean()

        events = self._detect_expansions(df)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            total_expansions=len(events),
            high_volatility=len([e for e in events if e['volatility_regime'] == 'high']),
            extreme_volatility=len([e for e in events if e['volatility_regime'] == 'extreme'])
        )

        return events

    def _calculate_atr(self, df: pd.DataFrame) -> pd.Series:
        """Calculate ATR (Average True Range)."""
        high = df['high']
        low = df['low']
        close = df['close'].shift(1)

        tr1 = high - low
        tr2 = abs(high - close)
        tr3 = abs(low - close)

        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=self.atr_period).mean()

        return atr

    def _detect_expansions(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect volatility expansion periods."""
        events = []
        in_expansion = False
        expansion_start_idx = None

        for i in range(self.atr_ma_period, len(df)):
            current = df.iloc[i]

            # Skip if ATR MA not available
            if pd.isna(current['atr_ma']) or current['atr_ma'] == 0:
                continue

            expansion_ratio = current['atr'] / current['atr_ma']

            # Expansion detected
            if expansion_ratio >= self.expansion_threshold:
                if not in_expansion:
                    # Start of new expansion
                    in_expansion = True
                    expansion_start_idx = i

            # Expansion ended (ATR back to normal)
            elif in_expansion and expansion_ratio < self.expansion_threshold:
                # Calculate expansion metrics
                expansion_df = df.iloc[expansion_start_idx:i]

                if len(expansion_df) > 0:
                    peak_atr = expansion_df['atr'].max()
                    start_atr_ma = df.iloc[expansion_start_idx]['atr_ma']
                    expansion_pct = ((peak_atr - start_atr_ma) / start_atr_ma) * 100

                    # Determine volatility regime
                    max_ratio = expansion_df['atr'].max() / start_atr_ma
                    volatility_regime = self._determine_regime(max_ratio)

                    events.append({
                        'type': 'volatility_expansion',
                        'ts': df.iloc[expansion_start_idx]['ts'],
                        'end_ts': current['ts'],
                        'atr': df.iloc[expansion_start_idx]['atr'],
                        'atr_ma': start_atr_ma,
                        'expansion_ratio': max_ratio,
                        'expansion_pct': expansion_pct,
                        'volatility_regime': volatility_regime,
                        'duration_bars': i - expansion_start_idx,
                        'peak_atr': peak_atr,
                        'is_contracting': True,
                        'signal': self._determine_signal(volatility_regime)
                    })

                in_expansion = False
                expansion_start_idx = None

        # Handle ongoing expansion at end of data
        if in_expansion and expansion_start_idx is not None:
            expansion_df = df.iloc[expansion_start_idx:]
            peak_atr = expansion_df['atr'].max()
            start_atr_ma = df.iloc[expansion_start_idx]['atr_ma']
            expansion_pct = ((peak_atr - start_atr_ma) / start_atr_ma) * 100

            max_ratio = peak_atr / start_atr_ma
            volatility_regime = self._determine_regime(max_ratio)

            events.append({
                'type': 'volatility_expansion',
                'ts': df.iloc[expansion_start_idx]['ts'],
                'end_ts': df.iloc[-1]['ts'],
                'atr': df.iloc[expansion_start_idx]['atr'],
                'atr_ma': start_atr_ma,
                'expansion_ratio': max_ratio,
                'expansion_pct': expansion_pct,
                'volatility_regime': volatility_regime,
                'duration_bars': len(expansion_df),
                'peak_atr': peak_atr,
                'is_contracting': False,
                'signal': self._determine_signal(volatility_regime)
            })

        return events

    def _determine_regime(self, expansion_ratio: float) -> str:
        """Determine volatility regime based on expansion ratio."""
        if expansion_ratio >= self.extreme_threshold:
            return 'extreme'
        elif expansion_ratio >= 2.0:
            return 'high'
        elif expansion_ratio >= self.expansion_threshold:
            return 'medium'
        else:
            return 'low'

    def _determine_signal(self, regime: str) -> str:
        """Determine trading signal based on volatility regime."""
        if regime == 'extreme':
            return 'extreme_conditions'
        elif regime == 'high':
            return 'breakout_conditions'
        elif regime == 'medium':
            return 'increased_activity'
        else:
            return 'normal_conditions'
