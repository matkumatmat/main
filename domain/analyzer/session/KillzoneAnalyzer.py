"""
Killzone Analyzer - ICT killzone timeframes.

Detects ICT (Inner Circle Trader) killzones - specific time windows when
institutional algorithms are most active and price moves aggressively.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class KillzoneAnalyzer(BaseAnalyzer):
    """
    Detect ICT Killzone periods.

    Killzones = High probability time windows for institutional activity.
    - Asian Killzone: 20:00-00:00 EST (01:00-05:00 UTC)
    - London Open Killzone: 02:00-05:00 EST (07:00-10:00 UTC)
    - New York AM Killzone: 08:30-11:00 EST (13:30-16:00 UTC)
    - New York PM Killzone: 13:30-16:00 EST (18:30-21:00 UTC)

    Price often makes key moves during these windows.

    Output format:
    [
        {
            'type': 'killzone',
            'killzone': 'london_open',     # 'asian', 'london_open', 'ny_am', 'ny_pm'
            'start_ts': pd.Timestamp,
            'end_ts': pd.Timestamp,
            'high': 65900.0,
            'low': 65300.0,
            'range_pips': 600.0,
            'open': 65400.0,
            'close': 65850.0,
            'direction': 'bullish',        # 'bullish', 'bearish', 'neutral'
            'volatility': 'high',          # 'low', 'medium', 'high'
            'volume': 85000.0,
            'is_macro': False,             # Is this inside a macro window?
            'macro_type': None             # 'london_macro_1', 'ny_am_macro_1', etc.
        },
        ...
    ]
    """

    def __init__(
        self,
        killzones: Dict[str, Dict[str, str]] = None,
        timezone: str = 'America/New_York',
        detect_macros: bool = True,
        macros: Dict[str, Dict[str, str]] = None
    ):
        """
        Initialize KillzoneAnalyzer.

        Args:
            killzones: Killzone time definitions (default: ICT standard)
            timezone: Timezone for killzone times (default: America/New_York)
            detect_macros: Detect ICT Macro time windows (default: True)
            macros: Macro time definitions (default: ICT macros)
        """
        self.killzones = killzones or self._default_killzones()
        self.timezone = timezone
        self.detect_macros = detect_macros
        self.macros = macros or self._default_macros()

        config = {
            'killzones': self.killzones,
            'timezone': timezone,
            'detect_macros': detect_macros,
            'macros': self.macros
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect killzone periods.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of killzone events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = self._detect_killzones(df)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['start_ts'])

        self._log_analysis_complete(
            events,
            total_killzones=len(events),
            asian=len([e for e in events if e['killzone'] == 'asian']),
            london_open=len([e for e in events if e['killzone'] == 'london_open']),
            ny_am=len([e for e in events if e['killzone'] == 'ny_am']),
            ny_pm=len([e for e in events if e['killzone'] == 'ny_pm'])
        )

        return events

    def _detect_killzones(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect killzone periods from time data."""
        events = []

        # Ensure timezone-aware timestamps
        if df['ts'].dt.tz is None:
            df = df.copy()
            df['ts'] = pd.to_datetime(df['ts']).dt.tz_localize('UTC')

        df['date'] = df['ts'].dt.date
        df['time'] = df['ts'].dt.time

        for date in df['date'].unique():
            day_df = df[df['date'] == date]

            for kz_name, kz_times in self.killzones.items():
                # Parse killzone times
                start_time = pd.to_datetime(kz_times['start']).time()
                end_time = pd.to_datetime(kz_times['end']).time()

                # Handle overnight killzones
                if start_time > end_time:
                    kz_df = day_df[
                        (day_df['time'] >= start_time) | (day_df['time'] < end_time)
                    ]
                else:
                    kz_df = day_df[
                        (day_df['time'] >= start_time) & (day_df['time'] < end_time)
                    ]

                if len(kz_df) == 0:
                    continue

                # Calculate killzone metrics
                kz_high = kz_df['high'].max()
                kz_low = kz_df['low'].min()
                kz_open = kz_df['open'].iloc[0]
                kz_close = kz_df['close'].iloc[-1]
                kz_range = kz_high - kz_low
                kz_volume = kz_df['volume'].sum() if 'volume' in kz_df.columns else 0

                # Determine direction
                direction = self._determine_direction(kz_open, kz_close, kz_range)

                # Determine volatility
                volatility = self._determine_volatility(kz_range)

                # Check if this killzone is within a macro window
                is_macro = False
                macro_type = None
                if self.detect_macros:
                    macro_type = self._check_macro_overlap(kz_df['ts'].iloc[0], kz_df['ts'].iloc[-1])
                    is_macro = macro_type is not None

                events.append({
                    'type': 'killzone',
                    'killzone': kz_name,
                    'start_ts': kz_df['ts'].iloc[0],
                    'end_ts': kz_df['ts'].iloc[-1],
                    'high': kz_high,
                    'low': kz_low,
                    'range_pips': kz_range,
                    'open': kz_open,
                    'close': kz_close,
                    'direction': direction,
                    'volatility': volatility,
                    'volume': kz_volume,
                    'is_macro': is_macro,
                    'macro_type': macro_type
                })

        return events

    def _determine_direction(
        self,
        kz_open: float,
        kz_close: float,
        kz_range: float
    ) -> str:
        """Determine killzone directional bias."""
        move = kz_close - kz_open
        move_pct = (abs(move) / kz_range * 100) if kz_range > 0 else 0

        # Strong directional move (>60% of range)
        if move_pct > 60:
            return 'bullish' if move > 0 else 'bearish'
        else:
            return 'neutral'

    def _determine_volatility(self, kz_range: float) -> str:
        """Determine killzone volatility level."""
        # Simple volatility classification
        if kz_range >= 200:
            return 'high'
        elif kz_range >= 100:
            return 'medium'
        else:
            return 'low'

    def _default_killzones(self) -> Dict[str, Dict[str, str]]:
        """Default ICT killzone definitions (EST timezone)."""
        return {
            'asian': {'start': '20:00', 'end': '00:00'},
            'london_open': {'start': '02:00', 'end': '05:00'},
            'ny_am': {'start': '08:30', 'end': '11:00'},
            'ny_pm': {'start': '13:30', 'end': '16:00'}
        }

    def _default_macros(self) -> Dict[str, Dict[str, str]]:
        """
        Default ICT Macro time windows (EST timezone).

        Macros = Precision 20-minute windows when algorithmic hunt for liquidity.
        - London Macros: During London killzone
        - NY AM Macros: During NY AM killzone
        - NY PM Macro: Silver Bullet time (15:15-15:45)
        """
        return {
            'london_macro_1': {'start': '02:00', 'end': '02:20'},  # London open
            'london_macro_2': {'start': '08:30', 'end': '08:50'},  # London close + NY open
            'ny_am_macro_1': {'start': '09:50', 'end': '10:10'},   # AM session
            'ny_am_macro_2': {'start': '10:50', 'end': '11:10'},   # AM session
            'ny_pm_macro': {'start': '15:15', 'end': '15:45'},     # Silver Bullet
        }

    def _check_macro_overlap(self, start_ts: pd.Timestamp, end_ts: pd.Timestamp) -> str:
        """
        Check if killzone period overlaps with any macro window.

        Args:
            start_ts: Killzone start timestamp
            end_ts: Killzone end timestamp

        Returns:
            Macro type string if overlaps, None otherwise
        """
        kz_start_time = start_ts.time()
        kz_end_time = end_ts.time()

        for macro_name, macro_times in self.macros.items():
            macro_start = pd.to_datetime(macro_times['start']).time()
            macro_end = pd.to_datetime(macro_times['end']).time()

            # Check if killzone overlaps with macro window
            if (kz_start_time <= macro_start <= kz_end_time) or \
               (kz_start_time <= macro_end <= kz_end_time) or \
               (macro_start <= kz_start_time <= macro_end):
                return macro_name

        return None
