"""
Channel Analyzer - Parallel trendlines forming price channels.

Detects price channels (parallel support and resistance lines) that contain
price action. Classic trend channels and trading ranges.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class ChannelAnalyzer(BaseAnalyzer):
    """
    Detect price channels (parallel trendlines).

    Channel = Two parallel trendlines (support + resistance) containing price.
    - Ascending channel: Both lines slope up
    - Descending channel: Both lines slope down
    - Horizontal channel: Both lines flat (range)

    Output format:
    [
        {
            'type': 'ascending_channel',   # 'ascending', 'descending', 'horizontal'
            'support_x0': pd.Timestamp,
            'support_y0': 65200.0,
            'support_x1': pd.Timestamp,
            'support_y1': 65800.0,
            'resistance_x0': pd.Timestamp,
            'resistance_y0': 65400.0,
            'resistance_x1': pd.Timestamp,
            'resistance_y1': 66000.0,
            'channel_width_pips': 200.0,
            'slope': 0.0025,
            'touches': 6,                   # Total touches (support + resistance)
            'is_broken': False,
            'break_ts': None,
            'break_direction': None,        # 'up' or 'down'
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_touches: int = 4,
        max_deviation_pips: float = 20.0,
        min_channel_width_pips: float = 50.0,
        max_channel_width_pips: float = 500.0,
        parallel_tolerance: float = 0.0002
    ):
        """
        Initialize ChannelAnalyzer.

        Args:
            min_touches: Minimum total touches (default: 4)
            max_deviation_pips: Max distance from line (default: 20 pips)
            min_channel_width_pips: Min channel width (default: 50 pips)
            max_channel_width_pips: Max channel width (default: 500 pips)
            parallel_tolerance: Slope difference tolerance (default: 0.0002)
        """
        self.min_touches = min_touches
        self.max_deviation_pips = max_deviation_pips
        self.min_channel_width_pips = min_channel_width_pips
        self.max_channel_width_pips = max_channel_width_pips
        self.parallel_tolerance = parallel_tolerance

        config = {
            'min_touches': min_touches,
            'max_deviation_pips': max_deviation_pips,
            'min_channel_width_pips': min_channel_width_pips,
            'max_channel_width_pips': max_channel_width_pips,
            'parallel_tolerance': parallel_tolerance
        }
        super().__init__(**config)

    def analyze(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Detect price channels.

        Args:
            df: Processed DataFrame with OHLCV data
            swing_points: Optional swing points from SwingPointAnalyzer

        Returns:
            List of channel events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'ts']
        self._validate_required_columns(df, required)

        if swing_points:
            events = self._detect_from_swings(df, swing_points)
        else:
            events = self._detect_simple(df)

        # Check for channel breaks
        events = self._check_breaks(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['support_x0'])

        self._log_analysis_complete(
            events,
            ascending=len([e for e in events if e['type'] == 'ascending_channel']),
            descending=len([e for e in events if e['type'] == 'descending_channel']),
            horizontal=len([e for e in events if e['type'] == 'horizontal_channel'])
        )

        return events

    def _detect_from_swings(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect channels from swing points."""
        events = []

        swing_highs = [s for s in swing_points if s['type'] in ['HH', 'LH', 'High']]
        swing_lows = [s for s in swing_points if s['type'] in ['HL', 'LL', 'Low']]

        # Try to pair support and resistance lines
        for i in range(len(swing_lows) - 1):
            for j in range(i + 1, min(i + 5, len(swing_lows))):
                # Fit support line
                support_line = self._fit_line_from_points(df, swing_lows[i], swing_lows[j])
                if not support_line:
                    continue

                # Look for parallel resistance line
                for k in range(len(swing_highs) - 1):
                    for l in range(k + 1, min(k + 5, len(swing_highs))):
                        resistance_line = self._fit_line_from_points(df, swing_highs[k], swing_highs[l])
                        if not resistance_line:
                            continue

                        # Check if lines are parallel
                        slope_diff = abs(support_line['slope'] - resistance_line['slope'])
                        if slope_diff > self.parallel_tolerance:
                            continue

                        # Check channel width
                        channel_width = self._calculate_channel_width(
                            df,
                            support_line,
                            resistance_line,
                            swing_lows[i]['ts'],
                            swing_lows[j]['ts']
                        )

                        if channel_width < self.min_channel_width_pips or \
                           channel_width > self.max_channel_width_pips:
                            continue

                        # Count touches
                        support_touches = self._count_line_touches(df, support_line, swing_lows, 'low')
                        resistance_touches = self._count_line_touches(df, resistance_line, swing_highs, 'high')
                        total_touches = support_touches + resistance_touches

                        if total_touches >= self.min_touches:
                            # Classify channel type
                            channel_type = self._classify_channel(support_line['slope'])

                            events.append({
                                'type': channel_type,
                                'support_x0': swing_lows[i]['ts'],
                                'support_y0': swing_lows[i]['price'],
                                'support_x1': swing_lows[j]['ts'],
                                'support_y1': swing_lows[j]['price'],
                                'resistance_x0': swing_highs[k]['ts'],
                                'resistance_y0': swing_highs[k]['price'],
                                'resistance_x1': swing_highs[l]['ts'],
                                'resistance_y1': swing_highs[l]['price'],
                                'channel_width_pips': channel_width,
                                'slope': support_line['slope'],
                                'support_intercept': support_line['intercept'],
                                'resistance_intercept': resistance_line['intercept'],
                                'touches': total_touches,
                                'is_broken': False,
                                'break_ts': None,
                                'break_direction': None,
                                'strength': self._calc_strength(total_touches, channel_width)
                            })

        return events

    def _detect_simple(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Simple channel detection using highs/lows."""
        events = []

        # Find local highs and lows
        window = 10
        local_highs = []
        local_lows = []

        for i in range(window, len(df) - window):
            if df['high'].iloc[i] == df['high'].iloc[i - window:i + window + 1].max():
                local_highs.append({'ts': df['ts'].iloc[i], 'price': df['high'].iloc[i], 'idx': i})

            if df['low'].iloc[i] == df['low'].iloc[i - window:i + window + 1].min():
                local_lows.append({'ts': df['ts'].iloc[i], 'price': df['low'].iloc[i], 'idx': i})

        # Try to form channels
        for i in range(len(local_lows) - 1):
            for j in range(i + 1, min(i + 8, len(local_lows))):
                support_line = self._fit_line_from_points(df, local_lows[i], local_lows[j])
                if not support_line:
                    continue

                for k in range(len(local_highs) - 1):
                    for l in range(k + 1, min(k + 8, len(local_highs))):
                        resistance_line = self._fit_line_from_points(df, local_highs[k], local_highs[l])
                        if not resistance_line:
                            continue

                        slope_diff = abs(support_line['slope'] - resistance_line['slope'])
                        if slope_diff > self.parallel_tolerance:
                            continue

                        channel_width = self._calculate_channel_width(
                            df, support_line, resistance_line,
                            local_lows[i]['ts'], local_lows[j]['ts']
                        )

                        if channel_width < self.min_channel_width_pips or \
                           channel_width > self.max_channel_width_pips:
                            continue

                        support_touches = self._count_line_touches(df, support_line, local_lows, 'low')
                        resistance_touches = self._count_line_touches(df, resistance_line, local_highs, 'high')
                        total_touches = support_touches + resistance_touches

                        if total_touches >= self.min_touches:
                            channel_type = self._classify_channel(support_line['slope'])

                            events.append({
                                'type': channel_type,
                                'support_x0': local_lows[i]['ts'],
                                'support_y0': local_lows[i]['price'],
                                'support_x1': local_lows[j]['ts'],
                                'support_y1': local_lows[j]['price'],
                                'resistance_x0': local_highs[k]['ts'],
                                'resistance_y0': local_highs[k]['price'],
                                'resistance_x1': local_highs[l]['ts'],
                                'resistance_y1': local_highs[l]['price'],
                                'channel_width_pips': channel_width,
                                'slope': support_line['slope'],
                                'support_intercept': support_line['intercept'],
                                'resistance_intercept': resistance_line['intercept'],
                                'touches': total_touches,
                                'is_broken': False,
                                'break_ts': None,
                                'break_direction': None,
                                'strength': self._calc_strength(total_touches, channel_width)
                            })

        return events

    def _fit_line_from_points(
        self,
        df: pd.DataFrame,
        point1: Dict[str, Any],
        point2: Dict[str, Any]
    ) -> Dict[str, float]:
        """Fit line through two points."""
        idx1 = df[df['ts'] == point1['ts']].index[0] if len(df[df['ts'] == point1['ts']]) > 0 else 0
        idx2 = df[df['ts'] == point2['ts']].index[0] if len(df[df['ts'] == point2['ts']]) > 0 else 1

        x1, y1 = idx1, point1['price']
        x2, y2 = idx2, point2['price']

        slope = (y2 - y1) / (x2 - x1) if x2 != x1 else 0
        intercept = y1 - slope * x1

        return {'slope': slope, 'intercept': intercept}

    def _calculate_channel_width(
        self,
        df: pd.DataFrame,
        support_line: Dict[str, float],
        resistance_line: Dict[str, float],
        start_ts: pd.Timestamp,
        end_ts: pd.Timestamp
    ) -> float:
        """Calculate average channel width."""
        channel_df = df[(df['ts'] >= start_ts) & (df['ts'] <= end_ts)]
        widths = []

        for idx, row in channel_df.iterrows():
            df_idx = df.index.get_loc(idx)
            support_price = support_line['slope'] * df_idx + support_line['intercept']
            resistance_price = resistance_line['slope'] * df_idx + resistance_line['intercept']
            widths.append(resistance_price - support_price)

        return np.mean(widths) if widths else 0

    def _count_line_touches(
        self,
        df: pd.DataFrame,
        line: Dict[str, float],
        points: List[Dict[str, Any]],
        point_type: str
    ) -> int:
        """Count touches to line."""
        touches = 0

        for point in points:
            idx = df[df['ts'] == point['ts']].index[0] if len(df[df['ts'] == point['ts']]) > 0 else 0
            expected_price = line['slope'] * idx + line['intercept']

            if abs(point['price'] - expected_price) <= self.max_deviation_pips:
                touches += 1

        return touches

    def _classify_channel(self, slope: float) -> str:
        """Classify channel type by slope."""
        if abs(slope) < 0.0001:
            return 'horizontal_channel'
        elif slope > 0:
            return 'ascending_channel'
        else:
            return 'descending_channel'

    def _check_breaks(
        self,
        df: pd.DataFrame,
        channel_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if channels were broken."""
        for channel in channel_events:
            end_ts = max(channel['support_x1'], channel['resistance_x1'])
            future_df = df[df['ts'] > end_ts]

            for idx, row in future_df.iterrows():
                df_idx = df.index.get_loc(idx)

                support_price = channel['slope'] * df_idx + channel['support_intercept']
                resistance_price = channel['slope'] * df_idx + channel['resistance_intercept']

                # Break below support
                if row['close'] < support_price - self.max_deviation_pips:
                    channel['is_broken'] = True
                    channel['break_ts'] = row['ts']
                    channel['break_direction'] = 'down'
                    break

                # Break above resistance
                elif row['close'] > resistance_price + self.max_deviation_pips:
                    channel['is_broken'] = True
                    channel['break_ts'] = row['ts']
                    channel['break_direction'] = 'up'
                    break

        return channel_events

    def _calc_strength(self, touches: int, channel_width: float) -> str:
        """Calculate channel strength."""
        if touches >= 6 and channel_width >= 100:
            return 'strong'
        elif touches >= 4:
            return 'medium'
        else:
            return 'weak'
