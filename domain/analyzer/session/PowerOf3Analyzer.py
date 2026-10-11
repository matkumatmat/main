"""
Power of 3 (PO3) Analyzer - Accumulation, Manipulation, Distribution phases.

Detects the ICT Power of 3 pattern at SESSION LEVEL.
Uses a HYBRID logic:
1. Time-based baseline (defines the initial accumulation range).
2. Dynamic price-action breakout detection to define phase transitions.
Guarantees seamless, chunky visualization boxes that respect market structure!
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional
from datetime import timedelta

from domain.analyzer.base_analyzer import BaseAnalyzer


class PowerOf3Analyzer(BaseAnalyzer):
    """
    Detect Power of 3 (PO3) pattern phases at SESSION level (Hybrid Logic).
    """

    def __init__(
        self,
        accumulation_hours: float = 1.5,
        manipulation_hours: float = 1.0, # Not strictly used in hybrid, kept for config compatibility
        max_accumulation_range_pct: float = 0.8,
        min_distribution_pct: float = 0.3,
        session_based: bool = True
    ):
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
        events = []
        df = df.copy()
        df['date'] = df['ts'].dt.date

        for date in df['date'].unique():
            day_df = df[df['date'] == date]

            for session_name in ['london', 'ny', 'asia', 'sydney']: 
                session_df = day_df[day_df['session'].str.contains(session_name, na=False, case=False)]
                session_df = session_df[~session_df['session'].str.contains(',', na=False)]

                if len(session_df) < 10:
                    continue

                session_df = session_df.sort_values('ts').reset_index(drop=True)
                # Ganti pake fungsi HYBRID
                po3_pattern = self._detect_po3_hybrid(session_df, session_name)

                if po3_pattern:
                    events.append(po3_pattern)

        return events

    def _detect_daily(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        events = []
        df = df.copy()
        df['date'] = df['ts'].dt.date

        for date in df['date'].unique():
            day_df = df[df['date'] == date].sort_values('ts').reset_index(drop=True)

            if len(day_df) < 10:
                continue

            po3_pattern = self._detect_po3_hybrid(day_df, 'daily')

            if po3_pattern:
                events.append(po3_pattern)

        return events

    def _detect_po3_hybrid(
        self,
        session_df: pd.DataFrame,
        session_name: str
    ) -> Optional[Dict[str, Any]]:
        
        session_start = session_df['ts'].iloc[0]
        
        # 1. Tentukan Baseline Akumulasi (dari durasi awal sesi)
        acc_end_time = session_start + timedelta(hours=self.accumulation_hours)
        baseline_df = session_df[session_df['ts'] <= acc_end_time]
        
        if len(baseline_df) < 3:
            return None

        # Lock High/Low dari masa pembentukan baseline
        acc_high = baseline_df['high'].max()
        acc_low = baseline_df['low'].min()
        price_ref = baseline_df['close'].iloc[0]

        if (acc_high - acc_low) > price_ref * (self.max_accumulation_range_pct / 100):
            return None

        # 2. Tracking Transisi Fase pake Price Action Realtime
        manip_start_idx = None
        dist_start_idx = None
        manipulation_type = None
        
        manip_high = acc_high
        manip_low = acc_low

        for i, row in session_df.iterrows():
            # A. Nyari Breakout Pertama (Awal Manipulasi)
            if manip_start_idx is None:
                # Karena baseline dihitung dari 1.5 jam pertama,
                # Breakout pasti ketemu SETELAH 1.5 jam. Bikin kotak lebar!
                if row['high'] > acc_high:
                    manip_start_idx = i
                    manipulation_type = 'fake_high'
                    manip_high = row['high']
                elif row['low'] < acc_low:
                    manip_start_idx = i
                    manipulation_type = 'fake_low'
                    manip_low = row['low']

            # B. Nyari Transisi Putar Balik (Awal Distribusi)
            elif dist_start_idx is None:
                if manipulation_type == 'fake_high':
                    manip_high = max(manip_high, row['high'])
                    if row['low'] < acc_low:  # Tembus lantai akumulasi -> Distribusi mulai!
                        dist_start_idx = i
                elif manipulation_type == 'fake_low':
                    manip_low = min(manip_low, row['low'])
                    if row['high'] > acc_high: # Tembus atap akumulasi -> Distribusi mulai!
                        dist_start_idx = i
            
            # C. Sisa waktu masuk Fase Distribusi
            else:
                pass

        # Kalau ga ada Breakout / Ga ada Putar Balik, batalin! Bukan PO3 yg sah.
        if manip_start_idx is None or dist_start_idx is None:
            return None

        # 3. Kordinat X-Axis Seamless
        t_start = session_start
        t_manip = session_df.loc[manip_start_idx, 'ts']
        t_dist = session_df.loc[dist_start_idx, 'ts']
        t_end = session_df['ts'].iloc[-1]

        # Cegah box gepeng width=0
        if t_start == t_manip or t_manip == t_dist or t_dist == t_end:
            return None

        # 4. Validasi Kekuatan Distribusi
        dist_df = session_df.loc[dist_start_idx:]
        dist_high = dist_df['high'].max()
        dist_low = dist_df['low'].min()
        
        if manipulation_type == 'fake_high':
            distribution_direction = 'bearish'
            dist_move = acc_low - dist_low
        else:
            distribution_direction = 'bullish'
            dist_move = dist_high - acc_high

        if dist_move < price_ref * (self.min_distribution_pct / 100):
            return None

        acc_range = acc_high - acc_low
        dist_range = dist_high - dist_low
        strength = self._calc_strength(acc_range, dist_range)

        return {
            'type': 'po3',
            'session': session_name,
            'start_ts': t_start,
            'end_ts': t_end,

            'accumulation_start': t_start,
            'accumulation_end': t_manip,     # Nempel sempurna sama Manipulasi
            'accumulation_high': acc_high,
            'accumulation_low': acc_low,

            'manipulation_start': t_manip,   
            'manipulation_end': t_dist,      # Nempel sempurna sama Distribusi
            'manipulation_high': manip_high,
            'manipulation_low': manip_low,
            'manipulation_type': manipulation_type,

            'distribution_start': t_dist,    
            'distribution_end': t_end,       # Narik sampe akhir sesi
            'distribution_high': dist_high,
            'distribution_low': dist_low,
            'distribution_direction': distribution_direction,

            'is_complete': True,
            'strength': strength
        }

    def _calc_strength(self, acc_range: float, dist_range: float) -> str:
        ratio = dist_range / acc_range if acc_range > 0 else 0
        if ratio >= 3.0: return 'strong'
        elif ratio >= 2.0: return 'medium'
        else: return 'weak'