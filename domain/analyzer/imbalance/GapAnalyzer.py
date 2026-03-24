"""
Gap Analyzer - Overnight/weekend/session gaps.

Detects traditional gaps (open different from previous close) that occur
during market closures or low liquidity periods. Classic gap trading patterns.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class GapAnalyzer(BaseAnalyzer):
    """
    Detect traditional price gaps (overnight, weekend, session).

    Gap = Current candle opens away from previous candle close.
    - Gap Up: current.open > previous.close (bullish gap)
    - Gap Down: current.open < previous.close (bearish gap)

    Common types:
    - Common Gap: Small gap, fills quickly
    - Breakaway Gap: Large gap, trend start
    - Runaway Gap: Mid-trend continuation
    - Exhaustion Gap: End of trend, reversal signal

    Output format:
    [
        {
            'type': 'gap_up',             # 'gap_up' or 'gap_down'
            'ts': pd.Timestamp,           # Gap candle timestamp
            'open': 65400.0,              # Gap candle open
            'previous_close': 65200.0,    # Previous candle close
            'gap_size_pips': 200.0,
            'gap_pct': 0.31,              # % gap vs previous close
            'is_filled': False,           # Gap filled or not
            'fill_ts': None,
            'fill_type': None,            # 'partial' or 'full'
            'gap_class': 'breakaway'      # 'common', 'breakaway', 'runaway', 'exhaustion'
        },
        ...
    ]
    """

    def __init__(
        self,
        min_gap_pips: float = 10.0,
        min_gap_pct: float = 0.1,
        classify_gaps: bool = True
    ):
        """
        Initialize GapAnalyzer.

        Args:
            min_gap_pips: Minimum gap size in pips (default: 10)
            min_gap_pct: Minimum gap size as % of price (default: 0.1%)
            classify_gaps: Classify gap types (default: True)
        """
        self.min_gap_pips = min_gap_pips
        self.min_gap_pct = min_gap_pct
        self.classify_gaps = classify_gaps

        config = {
            'min_gap_pips': min_gap_pips,
            'min_gap_pct': min_gap_pct,
            'classify_gaps': classify_gaps
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect price gaps.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of gap events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'close', 'high', 'low', 'ts']
        self._validate_required_columns(df, required)

        events = []

        for i in range(1, len(df)):
            current = df.iloc[i]
            previous = df.iloc[i - 1]

            gap_size = abs(current['open'] - previous['close'])
            gap_pct = (gap_size / previous['close']) * 100

            # Check minimum thresholds
            if gap_size < self.min_gap_pips or gap_pct < self.min_gap_pct:
                continue

            # Gap Up
            if current['open'] > previous['close']:
                gap_event = {
                    'type': 'gap_up',
                    'ts': current['ts'],
                    'open': current['open'],
                    'previous_close': previous['close'],
                    'gap_size_pips': gap_size,
                    'gap_pct': gap_pct,
                    'gap_top': current['open'],
                    'gap_bottom': previous['close'],
                    'is_filled': False,
                    'fill_ts': None,
                    'fill_type': None
                }

                if self.classify_gaps:
                    gap_event['gap_class'] = self._classify_gap(df, i, 'up', gap_size, gap_pct)

                events.append(gap_event)

            # Gap Down
            elif current['open'] < previous['close']:
                gap_event = {
                    'type': 'gap_down',
                    'ts': current['ts'],
                    'open': current['open'],
                    'previous_close': previous['close'],
                    'gap_size_pips': gap_size,
                    'gap_pct': gap_pct,
                    'gap_top': previous['close'],
                    'gap_bottom': current['open'],
                    'is_filled': False,
                    'fill_ts': None,
                    'fill_type': None
                }

                if self.classify_gaps:
                    gap_event['gap_class'] = self._classify_gap(df, i, 'down', gap_size, gap_pct)

                events.append(gap_event)

        # Check gap fills
        events = self._check_gap_fills(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            gap_ups=len([e for e in events if e['type'] == 'gap_up']),
            gap_downs=len([e for e in events if e['type'] == 'gap_down']),
            filled=len([e for e in events if e['is_filled']])
        )

        return events

    def _classify_gap(
        self,
        df: pd.DataFrame,
        gap_idx: int,
        direction: str,
        gap_size: float,
        gap_pct: float
    ) -> str:
        """Classify gap type based on context."""
        # Common Gap: Small gap, typically fills quickly
        if gap_pct < 0.3:
            return 'common'

        # Large gaps (>0.5%) - need more context
        if gap_pct >= 0.5:
            # Look at previous trend
            lookback = min(20, gap_idx)
            previous_candles = df.iloc[gap_idx - lookback:gap_idx]

            # Calculate trend direction
            price_change = previous_candles['close'].iloc[-1] - previous_candles['close'].iloc[0]
            trend_direction = 'up' if price_change > 0 else 'down'

            # Breakaway Gap: Gap in opposite direction of previous trend (reversal)
            if (direction == 'up' and trend_direction == 'down') or \
               (direction == 'down' and trend_direction == 'up'):
                return 'breakaway'

            # Runaway Gap: Gap in same direction as trend (continuation)
            elif direction == trend_direction:
                # Check if we're mid-trend (not at extremes)
                recent_high = previous_candles['high'].max()
                recent_low = previous_candles['low'].min()
                current_price = df.iloc[gap_idx]['close']

                if direction == 'up':
                    # Runaway if price not at extreme high
                    if current_price < recent_high * 1.05:
                        return 'runaway'
                    else:
                        return 'exhaustion'
                else:
                    # Runaway if price not at extreme low
                    if current_price > recent_low * 0.95:
                        return 'runaway'
                    else:
                        return 'exhaustion'

        # Default: medium-sized gap
        return 'breakaway'

    def _check_gap_fills(
        self,
        df: pd.DataFrame,
        gap_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if gaps were filled by later price action."""
        for gap in gap_events:
            gap_ts = gap['ts']
            gap_top = gap['gap_top']
            gap_bottom = gap['gap_bottom']
            gap_mid = (gap_top + gap_bottom) / 2

            # Look for price filling gap
            future_df = df[df['ts'] > gap_ts]

            for _, row in future_df.iterrows():
                # Full fill: price crosses entire gap
                if gap['type'] == 'gap_up':
                    if row['low'] <= gap_bottom:
                        gap['is_filled'] = True
                        gap['fill_ts'] = row['ts']
                        gap['fill_type'] = 'full'
                        break
                    # Partial fill: price enters gap but doesn't cross it
                    elif row['low'] <= gap_mid:
                        gap['is_filled'] = True
                        gap['fill_ts'] = row['ts']
                        gap['fill_type'] = 'partial'
                        break

                elif gap['type'] == 'gap_down':
                    if row['high'] >= gap_top:
                        gap['is_filled'] = True
                        gap['fill_ts'] = row['ts']
                        gap['fill_type'] = 'full'
                        break
                    elif row['high'] >= gap_mid:
                        gap['is_filled'] = True
                        gap['fill_ts'] = row['ts']
                        gap['fill_type'] = 'partial'
                        break

        return gap_events
