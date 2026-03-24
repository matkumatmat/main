# @title
import pandas as pd


class AdvancedLiquidityAnalyzer:
    # Lu bisa atur toggle ini ntar di pipeline, RSI gue default False biar ga terlalu strict
    def __init__(self, use_volume=True, use_bb=True, use_rsi=False):
        self.use_volume = use_volume
        self.use_bb = use_bb
        self.use_rsi = use_rsi

    def detect_sweeps(self, df: pd.DataFrame, target_col: str = 'structure_major') -> list:
        if target_col not in df.columns:
            return []

        sweeps = []
        pending_levels = []

        for index, row in df.iterrows():
            c_high, c_low, c_close, c_open, c_ts = row['high'], row['low'], row['close'], row['open'], row['ts']

            still_pending = []

            for level in pending_levels:
                swept = False
                sweep_type = ""

                # Cek Price Action Murni: Wick nembus, body close balik arah
                is_sell_sweep_basic = (level['label'] in ['High', 'HH', 'LH']) and (c_high > level['price']) and (max(c_open, c_close) < level['price'])
                is_buy_sweep_basic = (level['label'] in ['Low', 'LL', 'HL']) and (c_low < level['price']) and (min(c_open, c_close) > level['price'])

                if is_sell_sweep_basic or is_buy_sweep_basic:

                    # FILTER 1: Volume Spike
                    vol_valid = True
                    if self.use_volume and 'volume' in df.columns:
                        vol_valid = (row['volume'] > row['vol_ma'])

                    # FILTER 2: Standar Deviasi Ekstrem (BB)
                    bb_valid = True
                    if self.use_bb and pd.notna(row['bb_upper']):
                        if is_sell_sweep_basic: bb_valid = (c_high >= row['bb_upper'])
                        if is_buy_sweep_basic: bb_valid = (c_low <= row['bb_lower'])

                    # FILTER 3: RSI Exhaustion (Opsional)
                    rsi_valid = True
                    if self.use_rsi and pd.notna(row['rsi']):
                        if is_sell_sweep_basic: rsi_valid = (row['rsi'] > 60) # Anggap mulai jenuh
                        if is_buy_sweep_basic: rsi_valid = (row['rsi'] < 40)

                    # KALAU SEMUA FILTER LOLOS, BARU VALID LIQ GRAB
                    if vol_valid and bb_valid and rsi_valid:
                        swept = True
                        sweep_type = 'LiqGrab (Sell)' if is_sell_sweep_basic else 'LiqGrab (Buy)'

                if swept:
                    sweeps.append({
                        'start_ts': level['ts'],
                        'end_ts': c_ts,
                        'price': level['price'],
                        'type': sweep_type
                    })
                else:
                    # Kalo body nembus beneran jadi BOS, levelnya hangus
                    if (level['label'] in ['High', 'HH', 'LH'] and c_close > level['price']) or \
                       (level['label'] in ['Low', 'LL', 'HL'] and c_close < level['price']):
                        pass
                    else:
                        still_pending.append(level)

            pending_levels = still_pending

            # Daftarin titik swing
            if pd.notna(row[target_col]):
                price = row['high'] if row[target_col] in ['High', 'HH', 'LH'] else row['low']
                pending_levels.append({'ts': c_ts, 'price': price, 'label': row[target_col]})

        print(f"Smart Liquidity Tracker: Ketemu {len(sweeps)} High-Probability Fakeouts yang tervalidasi indikator.")
        return sweeps