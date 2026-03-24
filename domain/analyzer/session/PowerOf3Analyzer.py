"""
Power of 3 (PO3) Analyzer - Accumulation, Manipulation, Distribution phases.

Detects the ICT Power of 3 pattern at SESSION LEVEL:
- Accumulation: First 1-2 hours of session (consolidation)
- Manipulation: Fake breakout from accumulation range
- Distribution: True move in opposite direction

NO RESAMPLING - works directly on raw data using TIME-BASED detection.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional
from datetime import timedelta

from domain.analyzer.base_analyzer import BaseAnalyzer


class PowerOf3Analyzer(BaseAnalyzer):
    """
    Detect Power of 3 (PO3) pattern phases at SESSION level.

    Time-based detection (not bar-based):
    - Accumulation: First accumulation_hours of session
    - Manipulation: Next manipulation_hours after accumulation
    - Distribution: Remaining session time

    Works directly on raw timeframe data without resampling.
    """

    def __init__(
        self,
        accumulation_hours: float = 1.5,
        manipulation_hours: float = 1.0,
        max_accumulation_range_pct: float = 0.8,
        min_distribution_pct: float = 0.3,
        session_based: bool = True
    ):
        """
        Initialize PowerOf3Analyzer.

        Args:
            accumulation_hours: Hours for accumulation phase (default: 1.5)
            manipulation_hours: Hours for manipulation phase (default: 1.0)
            max_accumulation_range_pct: Max accumulation range as % of price (default: 0.8%)
            min_distribution_pct: Min distribution move as % of price (default: 0.3%)
            session_based: Detect per session or daily (default: True)
        """
        self.accumulation_hours = accumulation_hours
        self.manipulation_hours = manipulation_hours
        self.max_accumulation_range_pct = max_accumulation_range_pct
        self.min_distribution_pct = min_distribution_pct
        self.session_based = session_based

        config = {
            'accumulation_hours': accumulation_hours,
            'manipulation_hours': manipulation_hours,
            'max_accumulation_range_pct': max_accumulation_range_pct,
            'min_distribution_pct': min_distribution_pct,
            'session_based': session_based
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect Power of 3 patterns using TIME-BASED detection.

        Args:
            df: Processed DataFrame with OHLCV data (any timeframe)

        Returns:
            List of PO3 pattern events with 3 BOX coordinates each
        """
        self._log_analysis_start(df)

        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        if self.session_based and 'session' in df.columns:
            events = self._detect_session_based(df)
        else:
            events = self._detect_daily(df)

        events = sorted(events, key=lambda x: x['start_ts'])

        self._log_analysis_complete(
            events,
            total_po3=len(events),
            complete_patterns=len([e for e in events if e['is_complete']])
        )

        return events

    def _detect_session_based(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect PO3 per trading session using TIME-BASED logic."""
        events = []
        df = df.copy()
        df['date'] = df['ts'].dt.date

        for date in df['date'].unique():
            day_df = df[df['date'] == date]

            for session_name in ['london']:  # Only detect in London session
                session_df = day_df[day_df['session'].str.contains(session_name, na=False)]
                # Skip if this data also contains other sessions (overlap period)
                session_df = session_df[~session_df['session'].str.contains(',', na=False)]

                if len(session_df) < 10:  # Need enough data points
                    continue

                session_df = session_df.sort_values('ts').reset_index(drop=True)
                po3_pattern = self._detect_po3_time_based(session_df, session_name)

                if po3_pattern:
                    events.append(po3_pattern)

        return events

    def _detect_daily(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect PO3 on daily basis using TIME-BASED logic."""
        events = []
        df = df.copy()
        df['date'] = df['ts'].dt.date

        for date in df['date'].unique():
            day_df = df[df['date'] == date].sort_values('ts').reset_index(drop=True)

            if len(day_df) < 10:
                continue

            po3_pattern = self._detect_po3_time_based(day_df, 'daily')

            if po3_pattern:
                events.append(po3_pattern)

        return events

    def _detect_po3_time_based(
        self,
        session_df: pd.DataFrame,
        session_name: str
    ) -> Optional[Dict[str, Any]]:
        """
        Detect PO3 pattern using TIME-BASED windows.

        Phases are defined by TIME, not bar count:
        - Accumulation: First accumulation_hours
        - Manipulation: Next manipulation_hours
        - Distribution: Remaining time
        """
        session_start = session_df['ts'].iloc[0]
        session_end = session_df['ts'].iloc[-1]

        # Define time boundaries
        acc_end_time = session_start + timedelta(hours=self.accumulation_hours)
        manip_end_time = acc_end_time + timedelta(hours=self.manipulation_hours)

        # Split data by time phases
        acc_df = session_df[session_df['ts'] < acc_end_time]
        manip_df = session_df[(session_df['ts'] >= acc_end_time) & (session_df['ts'] < manip_end_time)]
        dist_df = session_df[session_df['ts'] >= manip_end_time]

        # Need data in all phases
        if len(acc_df) < 3 or len(manip_df) < 1 or len(dist_df) < 3:
            return None

        # Phase 1: Validate Accumulation (tight range)
        acc_high = acc_df['high'].max()
        acc_low = acc_df['low'].min()
        acc_range = acc_high - acc_low
        price_ref = acc_df['close'].iloc[0]
        max_range = price_ref * (self.max_accumulation_range_pct / 100)

        if acc_range > max_range:
            return None  # Range too wide for accumulation

        # Phase 2: Validate Manipulation (fake breakout)
        manip_high = manip_df['high'].max()
        manip_low = manip_df['low'].min()
        manip_close = manip_df['close'].iloc[-1]

        manipulation_type = None

        # Fake breakout HIGH: price breaks above acc_high but closes back below
        if manip_high > acc_high and manip_close <= acc_high:
            manipulation_type = 'fake_high'

        # Fake breakout LOW: price breaks below acc_low but closes back above
        if manip_low < acc_low and manip_close >= acc_low:
            manipulation_type = 'fake_low'

        if not manipulation_type:
            return None  # No valid manipulation

        # Phase 3: Validate Distribution (true move opposite to fake-out)
        dist_high = dist_df['high'].max()
        dist_low = dist_df['low'].min()
        dist_open = dist_df['open'].iloc[0]
        min_move = price_ref * (self.min_distribution_pct / 100)

        if manipulation_type == 'fake_high':
            # Expect bearish distribution
            move = dist_open - dist_low
            if move < min_move:
                return None
            distribution_direction = 'bearish'
        else:
            # Expect bullish distribution
            move = dist_high - dist_open
            if move < min_move:
                return None
            distribution_direction = 'bullish'

        # Calculate strength
        dist_range = dist_high - dist_low
        strength = self._calc_strength(acc_range, dist_range)

        # Return PO3 pattern with TIME-BASED box coordinates
        return {
            'type': 'po3',
            'session': session_name,
            'start_ts': acc_df['ts'].iloc[0],
            'end_ts': dist_df['ts'].iloc[-1],

            # Accumulation BOX
            'accumulation_start': acc_df['ts'].iloc[0],
            'accumulation_end': acc_df['ts'].iloc[-1],
            'accumulation_high': acc_high,
            'accumulation_low': acc_low,

            # Manipulation BOX
            'manipulation_start': manip_df['ts'].iloc[0],
            'manipulation_end': manip_df['ts'].iloc[-1],
            'manipulation_high': manip_high,
            'manipulation_low': manip_low,
            'manipulation_type': manipulation_type,

            # Distribution BOX
            'distribution_start': dist_df['ts'].iloc[0],
            'distribution_end': dist_df['ts'].iloc[-1],
            'distribution_high': dist_high,
            'distribution_low': dist_low,
            'distribution_direction': distribution_direction,

            'is_complete': True,
            'strength': strength
        }

    def _calc_strength(self, acc_range: float, dist_range: float) -> str:
        """Calculate PO3 pattern strength based on distribution vs accumulation size."""
        ratio = dist_range / acc_range if acc_range > 0 else 0

        if ratio >= 3.0:
            return 'strong'
        elif ratio >= 2.0:
            return 'medium'
        else:
            return 'weak'
