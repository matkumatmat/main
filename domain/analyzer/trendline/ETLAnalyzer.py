"""
External Trendline (ETL) Analyzer - Trendlines connecting extreme swing points.

Detects trendlines drawn through extreme swing points (highs/lows only).
More conservative than ITL, breaks later but more significant when broken.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class ETLAnalyzer(BaseAnalyzer):
    """
    Detect External Trendlines connecting extreme swing points.

    ETL = Trendline through extreme swing highs/lows only (not internal points).
    More conservative than ITL, typically broken later in trend changes.

    Output format:
    [
        {
            'type': 'etl_support',         # 'etl_support' or 'etl_resistance'
            'x0': pd.Timestamp,            # Start timestamp
            'y0': 65100.0,                 # Start price
            'x1': pd.Timestamp,            # End timestamp
            'y1': 65900.0,                 # End price
            'slope': 0.0030,               # Price/time slope
            'touch_count': 2,              # Extreme point touches
            'test_count': 5,               # Total price tests
            'is_broken': False,
            'break_ts': None,
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_extreme_touches: int = 2,
        max_deviation_pips: float = 15.0,
        min_slope_threshold: float = 0.0001,
        lookback_bars: int = 100
    ):
        """
        Initialize ETLAnalyzer.

        Args:
            min_extreme_touches: Minimum extreme touches (default: 2)
            max_deviation_pips: Max distance from line (default: 15 pips)
            min_slope_threshold: Minimum slope (default: 0.0001)
            lookback_bars: Lookback period (default: 100)
        """
        self.min_extreme_touches = min_extreme_touches
        self.max_deviation_pips = max_deviation_pips
        self.min_slope_threshold = min_slope_threshold
        self.lookback_bars = lookback_bars

        config = {
            'min_extreme_touches': min_extreme_touches,
            'max_deviation_pips': max_deviation_pips,
            'min_slope_threshold': min_slope_threshold,
            'lookback_bars': lookback_bars
        }
        super().__init__(**config)

    def analyze(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Detect External Trendlines.

        Args:
            df: Processed DataFrame with OHLCV data
            swing_points: Optional swing points from SwingPointAnalyzer

        Returns:
            List of ETL events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'ts']
        self._validate_required_columns(df, required)

        if swing_points:
            events = self._detect_from_swings(df, swing_points)
        else:
            events = self._detect_simple(df)

        # Check for breaks
        events = self._check_breaks(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['x0'])

        self._log_analysis_complete(
            events,
            etl_support=len([e for e in events if e['type'] == 'etl_support']),
            etl_resistance=len([e for e in events if e['type'] == 'etl_resistance'])
        )

        return events

    def _detect_from_swings(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect ETL from swing points - ONLY use extremes."""
        events = []

        # Filter for extreme swing points only (HH, LL)
        extreme_highs = [s for s in swing_points if s['type'] == 'HH']
        extreme_lows = [s for s in swing_points if s['type'] == 'LL']

        # Resistance lines (connecting extreme highs)
        for i in range(len(extreme_highs) - 1):
            point1 = extreme_highs[i]

            for j in range(i + 1, len(extreme_highs)):
                point2 = extreme_highs[j]

                # Fit line
                line = self._fit_line_with_ts(df, point1, point2)
                if not line:
                    continue

                # Count extreme touches and total tests
                extreme_touches = 2  # Starts with the 2 points we connected
                test_count = self._count_line_tests(df, line, point1['ts'], point2['ts'], 'resistance')

                if extreme_touches >= self.min_extreme_touches and test_count >= 3:
                    events.append({
                        'type': 'etl_resistance',
                        'x0': point1['ts'],
                        'y0': point1['price'],
                        'x1': point2['ts'],
                        'y1': point2['price'],
                        'slope': line['slope'],
                        'intercept': line['intercept'],
                        'touch_count': extreme_touches,
                        'test_count': test_count,
                        'is_broken': False,
                        'break_ts': None,
                        'strength': self._calc_strength(extreme_touches, test_count)
                    })

        # Support lines (connecting extreme lows)
        for i in range(len(extreme_lows) - 1):
            point1 = extreme_lows[i]

            for j in range(i + 1, len(extreme_lows)):
                point2 = extreme_lows[j]

                # Fit line
                line = self._fit_line_with_ts(df, point1, point2)
                if not line:
                    continue

                # Count extreme touches and total tests
                extreme_touches = 2
                test_count = self._count_line_tests(df, line, point1['ts'], point2['ts'], 'support')

                if extreme_touches >= self.min_extreme_touches and test_count >= 3:
                    events.append({
                        'type': 'etl_support',
                        'x0': point1['ts'],
                        'y0': point1['price'],
                        'x1': point2['ts'],
                        'y1': point2['price'],
                        'slope': line['slope'],
                        'intercept': line['intercept'],
                        'touch_count': extreme_touches,
                        'test_count': test_count,
                        'is_broken': False,
                        'break_ts': None,
                        'strength': self._calc_strength(extreme_touches, test_count)
                    })

        return events

    def _detect_simple(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Simple ETL detection - connect extreme highs/lows."""
        events = []

        # Find extreme highs (highest in rolling window)
        window = 20
        extreme_highs = []
        extreme_lows = []

        for i in range(window, len(df) - window):
            # Extreme high
            if df['high'].iloc[i] == df['high'].iloc[max(0, i - window):min(len(df), i + window)].max():
                extreme_highs.append({
                    'ts': df['ts'].iloc[i],
                    'price': df['high'].iloc[i],
                    'idx': i
                })

            # Extreme low
            if df['low'].iloc[i] == df['low'].iloc[max(0, i - window):min(len(df), i + window)].min():
                extreme_lows.append({
                    'ts': df['ts'].iloc[i],
                    'price': df['low'].iloc[i],
                    'idx': i
                })

        # Connect extreme highs
        for i in range(len(extreme_highs) - 1):
            point1 = extreme_highs[i]

            for j in range(i + 1, min(i + 5, len(extreme_highs))):
                point2 = extreme_highs[j]

                line = self._fit_line_with_ts(df, point1, point2)
                if not line:
                    continue

                test_count = self._count_line_tests(df, line, point1['ts'], point2['ts'], 'resistance')

                if test_count >= 3:
                    events.append({
                        'type': 'etl_resistance',
                        'x0': point1['ts'],
                        'y0': point1['price'],
                        'x1': point2['ts'],
                        'y1': point2['price'],
                        'slope': line['slope'],
                        'intercept': line['intercept'],
                        'touch_count': 2,
                        'test_count': test_count,
                        'is_broken': False,
                        'break_ts': None,
                        'strength': self._calc_strength(2, test_count)
                    })

        # Connect extreme lows
        for i in range(len(extreme_lows) - 1):
            point1 = extreme_lows[i]

            for j in range(i + 1, min(i + 5, len(extreme_lows))):
                point2 = extreme_lows[j]

                line = self._fit_line_with_ts(df, point1, point2)
                if not line:
                    continue

                test_count = self._count_line_tests(df, line, point1['ts'], point2['ts'], 'support')

                if test_count >= 3:
                    events.append({
                        'type': 'etl_support',
                        'x0': point1['ts'],
                        'y0': point1['price'],
                        'x1': point2['ts'],
                        'y1': point2['price'],
                        'slope': line['slope'],
                        'intercept': line['intercept'],
                        'touch_count': 2,
                        'test_count': test_count,
                        'is_broken': False,
                        'break_ts': None,
                        'strength': self._calc_strength(2, test_count)
                    })

        return events

    def _fit_line_with_ts(
        self,
        df: pd.DataFrame,
        point1: Dict[str, Any],
        point2: Dict[str, Any]
    ) -> Dict[str, float]:
        """Fit line using actual timestamps."""
        ts1 = point1['ts']
        ts2 = point2['ts']

        # Get indices
        idx1 = df[df['ts'] == ts1].index[0] if len(df[df['ts'] == ts1]) > 0 else 0
        idx2 = df[df['ts'] == ts2].index[0] if len(df[df['ts'] == ts2]) > 0 else 1

        x1, y1 = idx1, point1['price']
        x2, y2 = idx2, point2['price']

        # Calculate slope
        slope = (y2 - y1) / (x2 - x1) if x2 != x1 else 0

        # Check minimum slope
        if abs(slope) < self.min_slope_threshold:
            return None

        intercept = y1 - slope * x1

        return {'slope': slope, 'intercept': intercept}

    def _count_line_tests(
        self,
        df: pd.DataFrame,
        line: Dict[str, float],
        start_ts: pd.Timestamp,
        end_ts: pd.Timestamp,
        line_type: str
    ) -> int:
        """Count how many times price tested the line."""
        test_df = df[(df['ts'] >= start_ts) & (df['ts'] <= end_ts)]
        tests = 0

        for idx, row in test_df.iterrows():
            # Get DataFrame position for slope calculation
            df_idx = df.index.get_loc(idx)
            expected_price = line['slope'] * df_idx + line['intercept']

            if line_type == 'resistance':
                # Check if high tested resistance
                if abs(row['high'] - expected_price) <= self.max_deviation_pips:
                    tests += 1
            elif line_type == 'support':
                # Check if low tested support
                if abs(row['low'] - expected_price) <= self.max_deviation_pips:
                    tests += 1

        return tests

    def _check_breaks(
        self,
        df: pd.DataFrame,
        etl_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if external trendlines were broken."""
        for etl in etl_events:
            etl_type = etl['type']
            x1 = etl['x1']

            future_df = df[df['ts'] > x1]

            for idx, row in future_df.iterrows():
                df_idx = df.index.get_loc(idx)
                expected_price = etl['slope'] * df_idx + etl['intercept']

                if etl_type == 'etl_support':
                    if row['close'] < expected_price - self.max_deviation_pips:
                        etl['is_broken'] = True
                        etl['break_ts'] = row['ts']
                        break

                elif etl_type == 'etl_resistance':
                    if row['close'] > expected_price + self.max_deviation_pips:
                        etl['is_broken'] = True
                        etl['break_ts'] = row['ts']
                        break

        return etl_events

    def _calc_strength(self, extreme_touches: int, test_count: int) -> str:
        """Calculate ETL strength."""
        # More tests = stronger line
        if test_count >= 5:
            return 'strong'
        elif test_count >= 3:
            return 'medium'
        else:
            return 'weak'
