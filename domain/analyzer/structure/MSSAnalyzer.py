"""
MSS Analyzer - Market Structure Shift detection (MODULAR).

CRITICAL: MSS is SEPARATE from BOS and CHoCH analyzers!
User requirement: "BOS, CHOCH, MSS ini harus modular smuaaa coyyy"

MSS = Confirmed reversal (break + new structure formation).
"""

import pandas as pd
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class MSSAnalyzer(BaseAnalyzer):
    """
    Detect Market Structure Shift (MSS) events.

    MSS is a stronger form of CHoCH that confirms trend reversal:
    - Bullish MSS: Price breaks above previous Lower High AND creates a Higher Low.
    - Bearish MSS: Price breaks below previous Higher Low AND creates a Lower High.

    Output format:
    [
        {
            'type': 'bullish_mss',       
            'start_ts': pd.Timestamp,    # Titik struktur yang di-break
            'end_ts': pd.Timestamp,      # Waktu saat di-break (garis putus-putus stop di sini)
            'price': 65500.0,            
            'direction': 'bullish'
        },
        ...
    ]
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
        
        current_trend = None 
        
        # Tracking swings
        last_lower_high = None 
        last_higher_low = None 
        
        # State khusus MSS: nunggu konfirmasi swing baru
        pending_bullish_mss = None # Nyimpen LH yang udah di-break (nunggu HL)
        pending_bearish_mss = None # Nyimpen HL yang udah di-break (nunggu LH)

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
                
                # --- UPDATE STATE & CEK KONFIRMASI MSS ---
                if is_pivot_high:
                    if current_trend == 'downtrend' or current_trend is None:
                        last_lower_high = {'ts': df['ts'].iloc[check_idx], 'price': check_high}
                        current_trend = 'downtrend'
                    
                    # Konfirmasi Bearish MSS: Terbentuk Lower High setelah HL di-break
                    if pending_bearish_mss is not None:
                        if check_high < pending_bearish_mss['price']: # Validasi ini beneran Lower High
                             events.append(pending_bearish_mss['event'])
                        pending_bearish_mss = None # Reset state

                if is_pivot_low:
                    if current_trend == 'uptrend' or current_trend is None:
                        last_higher_low = {'ts': df['ts'].iloc[check_idx], 'price': check_low}
                        current_trend = 'uptrend'
                        
                    # Konfirmasi Bullish MSS: Terbentuk Higher Low setelah LH di-break
                    if pending_bullish_mss is not None:
                        if check_low > pending_bullish_mss['price']: # Validasi ini beneran Higher Low
                            events.append(pending_bullish_mss['event'])
                        pending_bullish_mss = None # Reset state


            # --- 2. CEK PENEMBUSAN (POTENSI MSS) ---
            break_price_up = current_close if self.use_close else current_high
            break_price_down = current_close if self.use_close else current_low

            # Potensi Bullish MSS (Nembus Lower High saat Downtrend)
            if current_trend == 'downtrend' and last_lower_high is not None:
                if break_price_up > last_lower_high['price']:
                    # Jangan langsung emit, simpen sebagai pending buat nunggu konfirmasi HL
                    pending_bullish_mss = {
                        'price': last_lower_high['price'], # Harga LH yang di break (buat acuan konfirmasi HL harus di atas ini? Opsional, tapi SMC ketat minta HL > LH_lama)
                        'event': {
                            'type': 'bullish_mss',
                            'start_ts': last_lower_high['ts'],
                            'end_ts': current_ts, # Titik break
                            'price': last_lower_high['price'],
                            'direction': 'bullish'
                        }
                    }
                    current_trend = 'uptrend' # Asumsi trend berubah
                    last_lower_high = None

            # Potensi Bearish MSS (Nembus Higher Low saat Uptrend)
            elif current_trend == 'uptrend' and last_higher_low is not None:
                if break_price_down < last_higher_low['price']:
                    # Simpen sebagai pending
                    pending_bearish_mss = {
                         'price': last_higher_low['price'],
                         'event': {
                            'type': 'bearish_mss',
                            'start_ts': last_higher_low['ts'],
                            'end_ts': current_ts,
                            'price': last_higher_low['price'],
                            'direction': 'bearish'
                        }
                    }
                    current_trend = 'downtrend'
                    last_higher_low = None

        self._log_analysis_complete(events)
        return events