"""
Internal Trendline (ITL) Analyzer - Trendlines connecting internal swing points.

Detects trendlines drawn through internal swing points (not just extremes).
These lines often act as dynamic support/resistance during trends.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class ITLAnalyzer(BaseAnalyzer):
    """
    Detect Internal Trendlines connecting internal swing points.

    ITL = Trendline through internal swing highs (downtrend) or lows (uptrend).
    More reactive than external trendlines, breaks earlier in trend changes.

    Output format:
    [
        {
            'type': 'itl_support',         # 'itl_support' or 'itl_resistance'
            'x0': pd.Timestamp,            # Start timestamp
            'y0': 65200.0,                 # Start price
            'x1': pd.Timestamp,            # End timestamp
            'y1': 65800.0,                 # End price
            'slope': 0.0023,               # Price/time slope
            'touch_count': 3,              # Number of touches
            'is_broken': False,
            'break_ts': None,
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_touches: int = 3,
        max_deviation_pips: float = 20.0,
        min_slope_threshold: float = 0.0001,
        max_lookback_bars: int = 100
    ):
        """
        Initialize ITLAnalyzer.

        Args:
            min_touches: Minimum swing point touches (default: 3)
            max_deviation_pips: Max distance from line to qualify (default: 20 pips)
            min_slope_threshold: Minimum slope to avoid flat lines (default: 0.0001)
            max_lookback_bars: Maximum bars to look back (default: 100)
        """
        self.min_touches = min_touches
        self.max_deviation_pips = max_deviation_pips
        self.min_slope_threshold = min_slope_threshold
        self.max_lookback_bars = max_lookback_bars

        config = {
            'min_touches': min_touches,
            'max_deviation_pips': max_deviation_pips,
            'min_slope_threshold': min_slope_threshold,
            'max_lookback_bars': max_lookback_bars
        }
        super().__init__(**config)

    def analyze(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Detect Internal Trendlines.

        Args:
            df: Processed DataFrame with OHLCV data
            swing_points: Optional swing points from SwingPointAnalyzer

        Returns:
            List of ITL events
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
            itl_support=len([e for e in events if e['type'] == 'itl_support']),
            itl_resistance=len([e for e in events if e['type'] == 'itl_resistance'])
        )

        return events

    def _detect_from_swings(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect ITL from swing points."""
        events = []

        # Separate swing highs and lows
        swing_highs = [s for s in swing_points if s['type'] in ['HH', 'LH', 'High']]
        swing_lows = [s for s in swing_points if s['type'] in ['HL', 'LL', 'Low']]

        # Find resistance lines (connecting swing highs)
        for i in range(len(swing_highs) - 1):
            for j in range(i + 1, len(swing_highs)):
                line = self._fit_line(swing_highs[i], swing_highs[j])

                if not line:
                    continue

                # Check if other swing highs touch this line
                touches = self._count_touches(swing_highs, line, 'high')

                if touches >= self.min_touches:
                    events.append({
                        'type': 'itl_resistance',
                        'x0': swing_highs[i]['ts'],
                        'y0': swing_highs[i]['price'],
                        'x1': swing_highs[j]['ts'],
                        'y1': swing_highs[j]['price'],
                        'slope': line['slope'],
                        'intercept': line['intercept'],
                        'touch_count': touches,
                        'is_broken': False,
                        'break_ts': None,
                        'strength': self._calc_strength(touches, abs(line['slope']))
                    })

        # Find support lines (connecting swing lows)
        for i in range(len(swing_lows) - 1):
            for j in range(i + 1, len(swing_lows)):
                line = self._fit_line(swing_lows[i], swing_lows[j])

                if not line:
                    continue

                # Check if other swing lows touch this line
                touches = self._count_touches(swing_lows, line, 'low')

                if touches >= self.min_touches:
                    events.append({
                        'type': 'itl_support',
                        'x0': swing_lows[i]['ts'],
                        'y0': swing_lows[i]['price'],
                        'x1': swing_lows[j]['ts'],
                        'y1': swing_lows[j]['price'],
                        'slope': line['slope'],
                        'intercept': line['intercept'],
                        'touch_count': touches,
                        'is_broken': False,
                        'break_ts': None,
                        'strength': self._calc_strength(touches, abs(line['slope']))
                    })

        return events

    def _detect_simple(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Simple ITL detection using local highs/lows."""
        events = []

        # Find local highs and lows
        local_highs = []
        local_lows = []
        window = 5

        for i in range(window, len(df) - window):
            # Local high
            if df['high'].iloc[i] == df['high'].iloc[i - window:i + window + 1].max():
                local_highs.append({'ts': df['ts'].iloc[i], 'price': df['high'].iloc[i], 'idx': i})

            # Local low
            if df['low'].iloc[i] == df['low'].iloc[i - window:i + window + 1].min():
                local_lows.append({'ts': df['ts'].iloc[i], 'price': df['low'].iloc[i], 'idx': i})

        # Connect local highs (resistance)
        for i in range(len(local_highs) - 1):
            for j in range(i + 1, min(i + 10, len(local_highs))):
                line = self._fit_line(local_highs[i], local_highs[j])

                if not line:
                    continue

                touches = self._count_touches(local_highs, line, 'high')

                if touches >= self.min_touches:
                    events.append({
                        'type': 'itl_resistance',
                        'x0': local_highs[i]['ts'],
                        'y0': local_highs[i]['price'],
                        'x1': local_highs[j]['ts'],
                        'y1': local_highs[j]['price'],
                        'slope': line['slope'],
                        'intercept': line['intercept'],
                        'touch_count': touches,
                        'is_broken': False,
                        'break_ts': None,
                        'strength': self._calc_strength(touches, abs(line['slope']))
                    })

        # Connect local lows (support)
        for i in range(len(local_lows) - 1):
            for j in range(i + 1, min(i + 10, len(local_lows))):
                line = self._fit_line(local_lows[i], local_lows[j])

                if not line:
                    continue

                touches = self._count_touches(local_lows, line, 'low')

                if touches >= self.min_touches:
                    events.append({
                        'type': 'itl_support',
                        'x0': local_lows[i]['ts'],
                        'y0': local_lows[i]['price'],
                        'x1': local_lows[j]['ts'],
                        'y1': local_lows[j]['price'],
                        'slope': line['slope'],
                        'intercept': line['intercept'],
                        'touch_count': touches,
                        'is_broken': False,
                        'break_ts': None,
                        'strength': self._calc_strength(touches, abs(line['slope']))
                    })

        return events

    def _fit_line(self, point1: Dict[str, Any], point2: Dict[str, Any]) -> Dict[str, float]:
        """Fit line through two points."""
        # Convert timestamps to numeric (index positions work too)
        x1, y1 = 0, point1['price']
        x2, y2 = 1, point2['price']

        # Calculate slope
        slope = (y2 - y1) / (x2 - x1) if x2 != x1 else 0

        # Check minimum slope
        if abs(slope) < self.min_slope_threshold:
            return None

        # y = mx + b
        intercept = y1 - slope * x1

        return {'slope': slope, 'intercept': intercept}

    def _count_touches(
        self,
        points: List[Dict[str, Any]],
        line: Dict[str, float],
        point_type: str
    ) -> int:
        """Count how many points touch the line."""
        touches = 0

        for i, point in enumerate(points):
            # Calculate expected price on line at this point
            expected_price = line['slope'] * i + line['intercept']

            # Check if point is close to line
            deviation = abs(point['price'] - expected_price)

            if deviation <= self.max_deviation_pips:
                touches += 1

        return touches

    def _check_breaks(
        self,
        df: pd.DataFrame,
        itl_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if trendlines were broken."""
        for itl in itl_events:
            itl_type = itl['type']
            x1 = itl['x1']

            # Look for breaks after trendline end
            future_df = df[df['ts'] > x1]

            for _, row in future_df.iterrows():
                # Calculate expected price on line at this timestamp
                # (simplified - using slope and last known point)
                expected_price = itl['y1'] + itl['slope'] * 10  # Rough projection

                if itl_type == 'itl_support':
                    # Support broken when price closes below line
                    if row['close'] < expected_price - self.max_deviation_pips:
                        itl['is_broken'] = True
                        itl['break_ts'] = row['ts']
                        break

                elif itl_type == 'itl_resistance':
                    # Resistance broken when price closes above line
                    if row['close'] > expected_price + self.max_deviation_pips:
                        itl['is_broken'] = True
                        itl['break_ts'] = row['ts']
                        break

        return itl_events

    def _calc_strength(self, touch_count: int, slope: float) -> str:
        """Calculate ITL strength."""
        # More touches = stronger
        if touch_count >= 5:
            return 'strong'
        elif touch_count >= 3:
            return 'medium'
        else:
            return 'weak'
