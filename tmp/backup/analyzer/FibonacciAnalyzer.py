# @title
import pandas as pd


class FibonacciAnalyzer:
    def __init__(self, fibo_config: dict):
        self.config = fibo_config

    def calculate_historical_levels(self, df: pd.DataFrame, target_col: str = 'structure_major') -> list:
        if target_col not in df.columns: return []
        structs = df.dropna(subset=[target_col])
        historical_fibos = []

        for i in range(len(structs) - 1):
            p1, p2 = structs.iloc[i], structs.iloc[i+1]
            p1_is_high = p1[target_col] in ['High', 'HH', 'LH']
            p2_is_high = p2[target_col] in ['High', 'HH', 'LH']

            if p1_is_high == p2_is_high: continue

            high_price = p1['high'] if p1_is_high else p2['high']
            low_price = p1['low'] if not p1_is_high else p2['low']
            is_bullish_leg = not p1_is_high and p2_is_high
            diff = high_price - low_price
            levels = {}

            for label, data in self.config.items():
                ratio = data['ratio']
                price = high_price - (diff * ratio) if is_bullish_leg else low_price + (diff * ratio)
                levels[label] = {'price': price, 'color': data['color']}

            # REVISI: Simpen waktu asli tarikan (Impulse Leg) buat nge-link FVG
            impulse_start_ts = p1['ts']
            impulse_end_ts = p2['ts']

            # Waktu buat ngegambar di chart (Retracement Leg)
            start_draw_ts = p2['ts']
            end_draw_ts = structs.iloc[i+2]['ts'] if i + 2 < len(structs) else df['ts'].iloc[-1]

            historical_fibos.append({
                'impulse_start_ts': impulse_start_ts, # WAKTU ASLI
                'impulse_end_ts': impulse_end_ts,     # WAKTU ASLI
                'start_ts': start_draw_ts,            # Waktu Gambar
                'end_ts': end_draw_ts,                # Waktu Gambar
                'is_bullish_leg': is_bullish_leg,
                'levels': levels
            })
        return historical_fibos

class SMCAnalyzer:
    def __init__(self):
        pass

    def detect_breaks(self, df: pd.DataFrame, target_col: str = 'structure_minor') -> list:
        if target_col not in df.columns:
            return []

        breaks = []
        pending_levels = []

        for index, row in df.iterrows():
            current_close = row['close']
            current_ts = row['ts']
            still_pending = []

            for level in pending_levels:
                broken = False
                break_type = ""
                direction = ""

                if level['label'] in ['High', 'HH', 'LH'] and current_close > level['price']:
                    broken, direction = True, 'bullish'
                    break_type = 'BOS' if level['label'] in ['High', 'HH'] else 'CHoCH'
                elif level['label'] in ['Low', 'LL', 'HL'] and current_close < level['price']:
                    broken, direction = True, 'bearish'
                    break_type = 'BOS' if level['label'] in ['Low', 'LL'] else 'CHoCH'

                if broken:
                    breaks.append({
                        'start_ts': level['ts'], 'end_ts': current_ts,
                        'price': level['price'], 'type': break_type, 'direction': direction
                    })
                else:
                    still_pending.append(level)

            pending_levels = still_pending

            if pd.notna(row[target_col]):
                price = row['high'] if row[target_col] in ['High', 'HH', 'LH'] else row['low']
                pending_levels.append({'ts': row['ts'], 'price': price, 'label': row[target_col]})

        return breaks