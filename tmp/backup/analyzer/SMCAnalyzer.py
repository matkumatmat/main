import pandas as pd

class SMCAnalyzer:
    def __init__(self):
        pass

    def detect_breaks(self, df: pd.DataFrame, target_col: str = 'structure_minor') -> list:
        if target_col not in df.columns:
            print(f"Error: Kolom {target_col} belum dibikin.")
            return []

        breaks = []

        # --- STATE MACHINE TRACKER ---
        current_trend = 0  # 1 (Bullish), -1 (Bearish), 0 (Belum ketahuan)
        recent_high = None # Nyimpen dictionary {ts, price} dari resisten terakhir
        recent_low = None  # Nyimpen dictionary {ts, price} dari support terakhir

        for index, row in df.iterrows():
            current_close = row['close']
            current_ts = row['ts']

            # 1. CEK BREAKOUT DULU (Pake body close mutlak)

            # Cek Breakout ke Atas (Nembus Resistance)
            if recent_high is not None and current_close > recent_high['price']:
                # Kalo udah bullish nembus atas = BOS. Kalo tadinya bearish nembus atas = CHoCH.
                break_type = 'BOS' if current_trend == 1 else 'CHoCH'
                breaks.append({
                    'start_ts': recent_high['ts'],
                    'end_ts': current_ts,
                    'price': recent_high['price'],
                    'type': break_type,
                    'direction': 'bullish'
                })
                current_trend = 1       # Sah! Tren sekarang Bullish
                recent_high = None      # Reset resisten biar ga ditarik garis dobel-dobel

            # Cek Breakout ke Bawah (Nembus Support)
            elif recent_low is not None and current_close < recent_low['price']:
                # Kalo udah bearish nembus bawah = BOS. Kalo tadinya bullish nembus bawah = CHoCH.
                break_type = 'BOS' if current_trend == -1 else 'CHoCH'
                breaks.append({
                    'start_ts': recent_low['ts'],
                    'end_ts': current_ts,
                    'price': recent_low['price'],
                    'type': break_type,
                    'direction': 'bearish'
                })
                current_trend = -1      # Sah! Tren sekarang Bearish
                recent_low = None       # Reset support

            # 2. UPDATE TITIK PENTING (Kalo ada ayunan baru kebentuk)
            if pd.notna(row[target_col]):
                label = row[target_col]
                # Update resisten terdekat
                if label in ['High', 'HH', 'LH']:
                    recent_high = {'ts': current_ts, 'price': row['high']}
                # Update support terdekat
                elif label in ['Low', 'LL', 'HL']:
                    recent_low = {'ts': current_ts, 'price': row['low']}

        print(f"Smart SMC Analysis: Ketemu {len(breaks)} valid breaks yang logis secara siklus tren.")
        return breaks