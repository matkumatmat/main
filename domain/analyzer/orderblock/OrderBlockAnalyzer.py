"""
Order Block Analyzer - Last candle before FVG formation.

Detects institutional order blocks - the last opposite-colored candle
before a Fair Value Gap forms. Key entry zones in SMC/ICT methodology.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class OrderBlockAnalyzer(BaseAnalyzer):
    """
    Detect Order Blocks from FVG formations.

    Order Block = Last opposite candle before FVG.
    - Bullish OB: Last bearish candle before bullish FVG
    - Bearish OB: Last bullish candle before bearish FVG

    Output format:
    [
        {
            'type': 'bullish_ob',
            'ts': pd.Timestamp,
            'top': 65350.0,
            'bottom': 65250.0,
            'fvg_start_ts': pd.Timestamp,
            'is_mitigated': False,
            'strength': 'strong'
        },
        ...
    ]
    """

    def __init__(
        self,
        use_body_only: bool = True,
        min_ob_size_pips: float = 5.0
    ):
        self.use_body_only = use_body_only
        self.min_ob_size_pips = min_ob_size_pips
        config = {'use_body_only': use_body_only, 'min_ob_size_pips': min_ob_size_pips}
        super().__init__(**config)

    def analyze(
        self,
        df: pd.DataFrame,
        fvg_events: List[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Detect Order Blocks from FVG events."""
        self._log_analysis_start(df)
        required = ['open', 'high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        if fvg_events:
            events = self._detect_from_fvg(df, fvg_events)
        else:
            events = self._detect_simple(df)

        events = self._check_mitigation(df, events)
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            bullish_ob=len([e for e in events if e['type'] == 'bullish_ob']),
            bearish_ob=len([e for e in events if e['type'] == 'bearish_ob'])
        )
        return events

    def _detect_from_fvg(self, df: pd.DataFrame, fvg_events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Detect OB from FVG - last opposite candle before FVG."""
        events = []
        for fvg in fvg_events:
            fvg_start_ts = fvg.get('start_ts')
            fvg_start_idx = df[df['ts'] == fvg_start_ts].index
            if len(fvg_start_idx) == 0 or fvg_start_idx[0] < 1:
                continue

            ob_idx = fvg_start_idx[0] - 1
            ob = df.iloc[ob_idx]

            if self.use_body_only:
                ob_top = max(ob['open'], ob['close'])
                ob_bottom = min(ob['open'], ob['close'])
            else:
                ob_top = ob['high']
                ob_bottom = ob['low']

            if ob_top - ob_bottom < self.min_ob_size_pips:
                continue

            ob_type = 'bullish_ob' if fvg['type'] == 'bullish' else 'bearish_ob'
            events.append({
                'type': ob_type,
                'ts': ob['ts'],
                'top': ob_top,
                'bottom': ob_bottom,
                'open': ob['open'],
                'close': ob['close'],
                'fvg_start_ts': fvg_start_ts,
                'is_mitigated': False,
                'mitigation_ts': None,
                'strength': self._calc_strength(ob, ob_top - ob_bottom)
            })
        return events

    def _detect_simple(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Simple OB detection - strong rejection candles."""
        events = []
        for i in range(1, len(df) - 1):
            curr = df.iloc[i]
            next_c = df.iloc[i + 1]
            
            curr_bear = curr['close'] < curr['open']
            next_bull = next_c['close'] > next_c['open']
            
            if curr_bear and next_bull:
                ob_top = max(curr['open'], curr['close']) if self.use_body_only else curr['high']
                ob_bottom = min(curr['open'], curr['close']) if self.use_body_only else curr['low']
                if ob_top - ob_bottom >= self.min_ob_size_pips:
                    events.append({
                        'type': 'bullish_ob',
                        'ts': curr['ts'],
                        'top': ob_top,
                        'bottom': ob_bottom,
                        'open': curr['open'],
                        'close': curr['close'],
                        'fvg_start_ts': next_c['ts'],
                        'is_mitigated': False,
                        'mitigation_ts': None,
                        'strength': 'medium'
                    })
        return events

    def _calc_strength(self, candle: pd.Series, ob_size: float) -> str:
        """Calculate OB strength."""
        body = abs(candle['close'] - candle['open'])
        ratio = body / ob_size if ob_size > 0 else 0
        return 'strong' if ratio > 0.7 else ('medium' if ratio > 0.4 else 'weak')

    def _check_mitigation(self, df: pd.DataFrame, obs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Check if OBs were tested."""
        for ob in obs:
            mid = (ob['top'] + ob['bottom']) / 2
            future = df[df['ts'] > ob['ts']]
            for _, row in future.iterrows():
                if row['low'] <= mid <= row['high']:
                    ob['is_mitigated'] = True
                    ob['mitigation_ts'] = row['ts']
                    break
        return obs
