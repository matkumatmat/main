"""
Session Range Analyzer - Session high/low detection.

Detects trading session ranges (Asia, London, New York, Sydney) with
high/low levels that often act as key support/resistance zones.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class SessionRangeAnalyzer(BaseAnalyzer):
    """
    Detect session high/low ranges.

    Session Range = High and low price during specific trading session.
    - Asia session (Tokyo): 00:00-09:00 UTC
    - London session: 08:00-17:00 UTC
    - New York session: 13:00-22:00 UTC
    - Sydney session: 22:00-07:00 UTC

    Session highs/lows often act as key levels for breakouts/rejections.

    Output format:
    [
        {
            'type': 'session_range',
            'session': 'london',           # 'asia', 'london', 'ny', 'sydney'
            'start_ts': pd.Timestamp,
            'end_ts': pd.Timestamp,
            'high': 65800.0,
            'low': 65200.0,
            'range_pips': 600.0,
            'open': 65400.0,
            'close': 65700.0,
            'volume': 125000.0,
            'is_high_broken': False,
            'high_break_ts': None,
            'is_low_broken': False,
            'low_break_ts': None,
            'is_cbdr': False,              # Central Bank Dealers Range (Asia session)
            'cbdr_importance': None        # 'high', 'medium', 'low'
        },
        ...
    ]
    """

    def __init__(
        self,
        sessions: Dict[str, Dict[str, Any]] = None,
        timezone: str = 'America/New_York'
    ):
        """
        Initialize SessionRangeAnalyzer.

        Args:
            sessions: Session definitions (default: from config)
            timezone: Timezone for session times (default: America/New_York)
        """
        self.sessions = sessions or self._default_sessions()
        self.timezone = timezone

        config = {
            'sessions': self.sessions,
            'timezone': timezone
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect session ranges.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of session range events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        # Check if 'session' column exists (from SessionProcessor)
        if 'session' in df.columns:
            events = self._detect_from_session_column(df)
        else:
            events = self._detect_from_time(df)

        # Check for session level breaks
        events = self._check_breaks(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['start_ts'])

        self._log_analysis_complete(
            events,
            total_sessions=len(events),
            asia=len([e for e in events if e['session'] == 'asia']),
            london=len([e for e in events if e['session'] == 'london']),
            ny=len([e for e in events if e['session'] == 'ny'])
        )

        return events

    def _detect_from_session_column(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect session ranges using 'session' column from SessionProcessor."""
        events = []

        # Group by date and session
        df['date'] = df['ts'].dt.date

        for date in df['date'].unique():
            day_df = df[df['date'] == date]

            for session_name in ['asia', 'london', 'ny', 'sydney']:
                # Filter candles in this session
                session_df = day_df[day_df['session'].str.contains(session_name, na=False)]

                if len(session_df) == 0:
                    continue

                # Calculate session range
                session_high = session_df['high'].max()
                session_low = session_df['low'].min()
                session_open = session_df['open'].iloc[0]
                session_close = session_df['close'].iloc[-1]
                session_volume = session_df['volume'].sum() if 'volume' in session_df.columns else 0
                session_range = session_high - session_low

                # Check if this is CBDR (Central Bank Dealers Range)
                is_cbdr = session_name == 'asia'
                cbdr_importance = None
                if is_cbdr:
                    cbdr_importance = self._classify_cbdr_importance(session_range)

                events.append({
                    'type': 'session_range',
                    'session': session_name,
                    'start_ts': session_df['ts'].iloc[0],
                    'end_ts': session_df['ts'].iloc[-1],
                    'high': session_high,
                    'low': session_low,
                    'range_pips': session_range,
                    'open': session_open,
                    'close': session_close,
                    'volume': session_volume,
                    'is_high_broken': False,
                    'high_break_ts': None,
                    'is_low_broken': False,
                    'low_break_ts': None,
                    'is_cbdr': is_cbdr,
                    'cbdr_importance': cbdr_importance
                })

        return events

    def _detect_from_time(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect session ranges using time-based logic."""
        events = []

        # Ensure timezone-aware timestamps
        if df['ts'].dt.tz is None:
            df = df.copy()
            df['ts'] = pd.to_datetime(df['ts']).dt.tz_localize('UTC')

        df['date'] = df['ts'].dt.date
        df['hour'] = df['ts'].dt.hour

        for date in df['date'].unique():
            day_df = df[df['date'] == date]

            for session_name, session_info in self.sessions.items():
                # Parse session times
                start_hour = int(session_info['start'].split(':')[0])
                end_hour = int(session_info['end'].split(':')[0])

                # Handle overnight sessions
                if start_hour > end_hour:
                    session_df = day_df[
                        (day_df['hour'] >= start_hour) | (day_df['hour'] < end_hour)
                    ]
                else:
                    session_df = day_df[
                        (day_df['hour'] >= start_hour) & (day_df['hour'] < end_hour)
                    ]

                if len(session_df) == 0:
                    continue

                session_high = session_df['high'].max()
                session_low = session_df['low'].min()
                session_open = session_df['open'].iloc[0]
                session_close = session_df['close'].iloc[-1]
                session_volume = session_df['volume'].sum() if 'volume' in session_df.columns else 0
                session_range = session_high - session_low

                # Check if this is CBDR (Central Bank Dealers Range)
                is_cbdr = session_name == 'asia'
                cbdr_importance = None
                if is_cbdr:
                    cbdr_importance = self._classify_cbdr_importance(session_range)

                events.append({
                    'type': 'session_range',
                    'session': session_name,
                    'start_ts': session_df['ts'].iloc[0],
                    'end_ts': session_df['ts'].iloc[-1],
                    'high': session_high,
                    'low': session_low,
                    'range_pips': session_range,
                    'open': session_open,
                    'close': session_close,
                    'volume': session_volume,
                    'is_high_broken': False,
                    'high_break_ts': None,
                    'is_low_broken': False,
                    'low_break_ts': None,
                    'is_cbdr': is_cbdr,
                    'cbdr_importance': cbdr_importance
                })

        return events

    def _check_breaks(
        self,
        df: pd.DataFrame,
        session_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if session highs/lows were broken."""
        for session in session_events:
            session_end = session['end_ts']
            session_high = session['high']
            session_low = session['low']

            # Look for breaks after session ends
            future_df = df[df['ts'] > session_end]

            for _, row in future_df.iterrows():
                # High broken
                if not session['is_high_broken'] and row['close'] > session_high:
                    session['is_high_broken'] = True
                    session['high_break_ts'] = row['ts']

                # Low broken
                if not session['is_low_broken'] and row['close'] < session_low:
                    session['is_low_broken'] = True
                    session['low_break_ts'] = row['ts']

                # Stop checking if both broken
                if session['is_high_broken'] and session['is_low_broken']:
                    break

        return session_events

    def _classify_cbdr_importance(self, range_pips: float) -> str:
        """
        Classify CBDR importance based on range size.

        CBDR (Central Bank Dealers Range) = Asian session high/low.
        Importance based on range size:
        - High: Wide range (>150 pips) - significant for SD projections
        - Medium: Normal range (75-150 pips)
        - Low: Tight range (<75 pips) - less reliable for projections

        Args:
            range_pips: Asian session range in pips

        Returns:
            Importance classification string
        """
        if range_pips >= 150:
            return 'high'
        elif range_pips >= 75:
            return 'medium'
        else:
            return 'low'

    def _default_sessions(self) -> Dict[str, Dict[str, Any]]:
        """Default session definitions."""
        return {
            'asia': {'start': '00:00', 'end': '09:00'},
            'london': {'start': '08:00', 'end': '17:00'},
            'ny': {'start': '13:00', 'end': '22:00'},
            'sydney': {'start': '22:00', 'end': '07:00'}
        }
