"""
CHoCH Analyzer - Change of Character detection (MODULAR).

CRITICAL: CHoCH is SEPARATE from BOS and MSS analyzers!
User requirement: "BOS, CHOCH, MSS ini harus modular smuaaa coyyy"

CHoCH = Price breaks counter-trend structure (potential reversal signal).
"""

import pandas as pd
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class CHoCHAnalyzer(BaseAnalyzer):
    """
    Detect Change of Character (CHoCH) events.

    CHoCH occurs when:
    - Bullish CHoCH: In downtrend, price breaks above previous lower high
    - Bearish CHoCH: In uptrend, price breaks below previous higher low

    Output format:
    [
        {
            'type': 'bullish_choch',       
            'start_ts': pd.Timestamp,    # Waktu LH/HL terbentuk (Titik awal garis)
            'end_ts': pd.Timestamp,      # Waktu struktur di-break (Titik akhir garis)
            'price': 65500.0,            # Harga level yang di-break
            'direction': 'bullish'
        },
        ...
    ]
    """

    def __init__(
        self,
        pivot_window: int = 5, # PERUBAHAN: Konsisten menggunakan pivot window seperti BOS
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
        
        # PERUBAHAN: State tracking lebih robust
        current_trend = None # 'uptrend' atau 'downtrend'
        
        # Menyimpan Swing terakhir yang valid untuk di-CHoCH
        last_higher_low = None # Target Bearish CHoCH (saat uptrend)
        last_lower_high = None # Target Bullish CHoCH (saat downtrend)

        for i in range(df_len):
            current_ts = df['ts'].iloc[i]
            current_close = df['close'].iloc[i]
            current_high = df['high'].iloc[i]
            current_low = df['low'].iloc[i]

            # --- 1. DETEKSI SWING PIVOT (Sama persis logikanya kayak BOS) ---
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
                
                # --- UPDATE STATE TREND & STRUKTUR TERAKHIR ---
                # Ini logika basic penentuan trend & pivot apa yang valid di-break
                if is_pivot_high:
                    if current_trend == 'downtrend':
                        # Lagi downtrend bikin swing high -> ini adalah Lower High
                        # Lower High ini yang bakal jadi inceran Bullish CHoCH
                        last_lower_high = {'ts': df['ts'].iloc[check_idx], 'price': check_high}
                    elif current_trend is None or current_trend == 'uptrend':
                        # Konfirmasi kita di uptrend
                        current_trend = 'uptrend'

                if is_pivot_low:
                    if current_trend == 'uptrend':
                        # Lagi uptrend bikin swing low -> ini adalah Higher Low
                        # Higher Low ini yang bakal jadi inceran Bearish CHoCH
                        last_higher_low = {'ts': df['ts'].iloc[check_idx], 'price': check_low}
                    elif current_trend is None or current_trend == 'downtrend':
                        current_trend = 'downtrend'


            # --- 2. CEK PENEMBUSAN (CHoCH) ---
            break_price_up = current_close if self.use_close else current_high
            break_price_down = current_close if self.use_close else current_low

            # Skenario 1: Lagi Downtrend, harga nembus Lower High terakhir (Bullish CHoCH)
            if current_trend == 'downtrend' and last_lower_high is not None:
                if break_price_up > last_lower_high['price']:
                    events.append({
                        'type': 'bullish_choch',
                        'start_ts': last_lower_high['ts'],
                        'end_ts': current_ts,
                        'price': last_lower_high['price'],
                        'direction': 'bullish'
                    })
                    current_trend = 'uptrend' # Trend berubah!
                    last_lower_high = None # Udah mitigated

            # Skenario 2: Lagi Uptrend, harga nembus Higher Low terakhir (Bearish CHoCH)
            elif current_trend == 'uptrend' and last_higher_low is not None:
                if break_price_down < last_higher_low['price']:
                    events.append({
                        'type': 'bearish_choch',
                        'start_ts': last_higher_low['ts'],
                        'end_ts': current_ts,
                        'price': last_higher_low['price'],
                        'direction': 'bearish'
                    })
                    current_trend = 'downtrend' # Trend berubah!
                    last_higher_low = None # Udah mitigated

        self._log_analysis_complete(events)
        return events