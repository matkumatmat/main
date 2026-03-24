"""
Internal Liquidity Analyzer - Equal highs/lows inside range.

Detects internal liquidity pools (equal highs/lows) that are likely targets
for price to sweep before continuing trend.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class InternalLiquidityAnalyzer(BaseAnalyzer):
    """
    Detect internal liquidity pools (equal highs/lows).

    Internal liquidity = Equal highs/lows formed inside a trading range.
    These are targets for liquidity sweeps before trend continuation.

    Output format:
    [
        {
            'type': 'internal_high',     # 'internal_high' or 'internal_low'
            'price': 65500.0,            # Liquidity level
            'ts_start': pd.Timestamp,    # First touch timestamp
            'ts_end': pd.Timestamp,      # Last touch timestamp
            'touch_count': 3,            # Number of times price touched
            'is_swept': False,           # Whether liquidity was taken
            'sweep_ts': None             # Sweep timestamp if swept
        },
        ...
    ]
    """

    def __init__(
        self,
        tolerance_pips: float = 5.0,
        min_touches: int = 2,
        max_touches: int = 5,
        lookback_bars: int = 50
    ):
        """
        Initialize InternalLiquidityAnalyzer.

        Args:
            tolerance_pips: Price tolerance for equal levels (default: 5 pips)
            min_touches: Minimum touches to form liquidity (default: 2)
            max_touches: Maximum touches before level invalid (default: 5)
            lookback_bars: Lookback period for liquidity detection (default: 50)
        """
        self.tolerance_pips = tolerance_pips
        self.min_touches = min_touches
        self.max_touches = max_touches
        self.lookback_bars = lookback_bars

        config = {
            'tolerance_pips': tolerance_pips,
            'min_touches': min_touches,
            'max_touches': max_touches,
            'lookback_bars': lookback_bars
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect internal liquidity levels.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of internal liquidity events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'ts']
        self._validate_required_columns(df, required)

        events = []

        # Detect equal highs
        high_liquidity = self._detect_equal_levels(
            df, 'high', 'internal_high'
        )
        events.extend(high_liquidity)

        # Detect equal lows
        low_liquidity = self._detect_equal_levels(
            df, 'low', 'internal_low'
        )
        events.extend(low_liquidity)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts_start'])

        self._log_analysis_complete(
            events,
            internal_highs=len([e for e in events if e['type'] == 'internal_high']),
            internal_lows=len([e for e in events if e['type'] == 'internal_low']),
            eqh_count=len([e for e in events if e.get('is_eqh', False)]),
            eql_count=len([e for e in events if e.get('is_eql', False)]),
            double_patterns=len([e for e in events if e.get('pattern_type', '').startswith('double')]),
            triple_patterns=len([e for e in events if e.get('pattern_type', '').startswith('triple')])
        )

        return events

    def _detect_equal_levels(
        self,
        df: pd.DataFrame,
        column: str,
        level_type: str
    ) -> List[Dict[str, Any]]:
        """Detect equal price levels (highs or lows)."""
        events = []
        levels = []

        for i in range(len(df)):
            price = df[column].iloc[i]
            ts = df['ts'].iloc[i]

            # Find matching level
            matched = False
            for level in levels:
                if abs(price - level['price']) <= self.tolerance_pips:
                    # Update level
                    level['touch_count'] += 1
                    level['ts_end'] = ts
                    matched = True
                    break

            if not matched:
                # New level
                levels.append({
                    'price': price,
                    'ts_start': ts,
                    'ts_end': ts,
                    'touch_count': 1
                })

            # Check if we're past lookback window - finalize old levels
            if i >= self.lookback_bars:
                for level in levels[:]:
                    # Check if level has enough touches
                    if (self.min_touches <= level['touch_count'] <= self.max_touches):
                        # Classify pattern type based on touches
                        pattern_type = self._classify_pattern(
                            level['touch_count'], level_type
                        )

                        # Determine if this is EQH or EQL
                        is_eqh = level_type == 'internal_high'
                        is_eql = level_type == 'internal_low'

                        events.append({
                            'type': level_type,
                            'price': level['price'],
                            'ts_start': level['ts_start'],
                            'ts_end': level['ts_end'],
                            'touch_count': level['touch_count'],
                            'is_eqh': is_eqh,
                            'is_eql': is_eql,
                            'pattern_type': pattern_type,
                            'is_swept': False,
                            'sweep_ts': None
                        })
                    levels.remove(level)

        return events

    def _classify_pattern(self, touch_count: int, level_type: str) -> str:
        """
        Classify liquidity pattern based on touch count.

        Pattern classification for EQH (Equal Highs) / EQL (Equal Lows):
        - 2 touches = Double Top/Bottom
        - 3 touches = Triple Top/Bottom
        - 4+ touches = Multiple Touch

        Returns:
            Pattern type string
        """
        is_high = level_type == 'internal_high'

        if touch_count == 2:
            return 'double_top' if is_high else 'double_bottom'
        elif touch_count == 3:
            return 'triple_top' if is_high else 'triple_bottom'
        else:
            return 'multiple_touch'
