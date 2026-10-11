"""
BOS Analyzer - Break of Structure detection (MODULAR).

CRITICAL: BOS is SEPARATE from CHoCH and MSS analyzers!
User requirement: "BOS, CHOCH, MSS ini harus modular smuaaa coyyy"

BOS = Price breaks previous major structure extreme.
"""

import pandas as pd
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class BOSAnalyzer(BaseAnalyzer):
    """
    Detect Break of Structure (BOS) events with Extreme Tracking.

    BOS occurs when:
    - Bullish BOS: Price breaks above the highest peak established in the current structure.
    - Bearish BOS: Price breaks below the lowest trough established in the current structure.
    
    Minor pullbacks (lower highs / higher lows) will NOT overwrite the main BOS target.
    """

    def __init__(
        self,
        pivot_window: int = 5, 
        use_close: bool = True
    ):
        self.pivot_window = pivot_window
        self.use_close = use_close

        config = {
            'pivot_window': pivot_window,
            'use_close': use_close
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        self._log_analysis_start(df)

        required = ['high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = []
        df_len = len(df)
        
        # EXTREME TARGET TRACKING
        # Ini yang bikin dia ngunci pucuk utama (kayak di panah lu) dan ngabaiin ayunan minor
        bos_high_target = None 
        bos_low_target = None 

        for i in range(df_len):
            current_ts = df['ts'].iloc[i]
            current_close = df['close'].iloc[i]
            current_high = df['high'].iloc[i]
            current_low = df['low'].iloc[i]

            # --- 1. DETEKSI SWING PIVOT ---
            check_idx = i - self.pivot_window
            is_pivot_high = False
            is_pivot_low = False
            
            if check_idx >= self.pivot_window:
                is_pivot_high = True
                is_pivot_low = True
                
                check_high = df['high'].iloc[check_idx]
                check_low = df['low'].iloc[check_idx]
                
                for j in range(check_idx - self.pivot_window, check_idx + self.pivot_window + 1):
                    if j != check_idx:
                        if df['high'].iloc[j] > check_high:
                            is_pivot_high = False
                        if df['low'].iloc[j] < check_low:
                            is_pivot_low = False
                
                # --- 2. UPDATE TARGET BOS (LOGIKA EXTREME KUNCI PUCUK) ---
                if is_pivot_high:
                    # HANYA UPDATE JIKA HIGH BARU INI LEBIH TINGGI DARI TARGET SEBELUMNYA
                    if bos_high_target is None or check_high > bos_high_target['price']:
                        bos_high_target = {'ts': df['ts'].iloc[check_idx], 'price': check_high}
                
                if is_pivot_low:
                    # HANYA UPDATE JIKA LOW BARU INI LEBIH RENDAH DARI TARGET SEBELUMNYA
                    if bos_low_target is None or check_low < bos_low_target['price']:
                        bos_low_target = {'ts': df['ts'].iloc[check_idx], 'price': check_low}

            # --- 3. CEK PENEMBUSAN ---
            break_price_up = current_close if self.use_close else current_high
            break_price_down = current_close if self.use_close else current_low

            # Bullish BOS: Nembus Pucuk Tertinggi
            if bos_high_target is not None and break_price_up > bos_high_target['price']:
                events.append({
                    'type': 'bullish_bos',
                    'start_ts': bos_high_target['ts'],
                    'end_ts': current_ts,
                    'price': bos_high_target['price'],
                    'direction': 'bullish'
                })
                # Reset kedua target setelah struktur utama tembus, mulai dari nol untuk trend leg baru
                bos_high_target = None
                bos_low_target = None 

            # Bearish BOS: Nembus Dasar Terendah
            elif bos_low_target is not None and break_price_down < bos_low_target['price']:
                events.append({
                    'type': 'bearish_bos',
                    'start_ts': bos_low_target['ts'],
                    'end_ts': current_ts,
                    'price': bos_low_target['price'],
                    'direction': 'bearish'
                })
                # Reset kedua target
                bos_low_target = None
                bos_high_target = None

        self._log_analysis_complete(events)
        return events