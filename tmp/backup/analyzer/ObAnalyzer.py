# @title
import pandas as pd

class OBAnalyzer:
    def __init__(self, lookback_window:int=20):
        self.lookback_window = lookback_window

    def detect_ob_from_fvg(self, df: pd.DataFrame, fvgs: list) -> list:
        obs = []
        df_reset = df.reset_index(drop=True)

        for fvg in fvgs:
            # Cari index candle tempat FVG mulai (C2 dari logic FVG kita)
            try:
                start_idx = df_reset[df_reset['ts'] == fvg['start_ts']].index[0]
            except IndexError:
                continue

            # Mundur nyari candle berlawanan arah (Order Block)
            ob_found = False
            for i in range(start_idx - 1, max(-1, start_idx - self.lookback_window), -1):
                c = df_reset.iloc[i]

                # Kalo FVG Bullish, OB-nya adalah candle Bearish terakhir (Close < Open)
                if fvg['type'] == 'bullish' and c['close'] < c['open']:
                    obs.append({
                        'ts': c['ts'],
                        'top': c['high'],
                        'bottom': c['low'],
                        'type': 'bullish_ob',
                        'fvg_start_ts': fvg['start_ts']
                    })
                    ob_found = True
                    break
                # Kalo FVG Bearish, OB-nya adalah candle Bullish terakhir (Close > Open)
                elif fvg['type'] == 'bearish' and c['close'] > c['open']:
                    obs.append({
                        'ts': c['ts'],
                        'top': c['high'],
                        'bottom': c['low'],
                        'type': 'bearish_ob',
                        'fvg_start_ts': fvg['start_ts']
                    })
                    ob_found = True
                    break

            if not ob_found:
                print(f"OB ga ketemu buat FVG di {fvg['start_ts']}, mungkin datanya kepotong.")

        print(f"Ketemu {len(obs)} Order Block valid bersanding sama FVG.")
        return obs


class LiquidityAnalyzer:
    def __init__(self):
        pass

    def detect_sweeps(self, df: pd.DataFrame, target_col: str = 'structure_major') -> list:
        if target_col not in df.columns:
            return []

        sweeps = []
        pending_levels = []

        for index, row in df.iterrows():
            current_high = row['high']
            current_low = row['low']
            current_close = row['close']
            current_ts = row['ts']

            still_pending = []

            for level in pending_levels:
                swept = False
                sweep_type = ""

                # Buy-side Liquidity Sweep (Jarum nembus High, tapi body close di bawah)
                if level['label'] in ['High', 'HH', 'LH']:
                    if current_high > level['price'] and current_close < level['price']:
                        swept = True
                        sweep_type = 'LiqGrab (Sell)'

                # Sell-side Liquidity Sweep (Jarum nembus Low, tapi body close di atas)
                elif level['label'] in ['Low', 'LL', 'HL']:
                    if current_low < level['price'] and current_close > level['price']:
                        swept = True
                        sweep_type = 'LiqGrab (Buy)'

                if swept:
                    sweeps.append({
                        'start_ts': level['ts'],
                        'end_ts': current_ts,
                        'price': level['price'],
                        'type': sweep_type
                    })
                else:
                    # Kalo body nembus beneran (BOS/CHoCH valid), level ini hangus, ga usah dicek lagi
                    if (level['label'] in ['High', 'HH', 'LH'] and current_close > level['price']) or \
                       (level['label'] in ['Low', 'LL', 'HL'] and current_close < level['price']):
                        pass
                    else:
                        still_pending.append(level)

            pending_levels = still_pending

            # Daftarin titik swing Major ke list pending
            if pd.notna(row[target_col]):
                price = row['high'] if row[target_col] in ['High', 'HH', 'LH'] else row['low']
                pending_levels.append({'ts': row['ts'], 'price': price, 'label': row[target_col]})

        print(f"Sadar likuiditas! Ketemu {len(sweeps)} Liquidity Sweeps (Fakeouts).")
        return sweeps