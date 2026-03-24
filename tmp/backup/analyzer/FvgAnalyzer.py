import pandas as pd

class FVGAnalyzer:
    # Tambahin saklar strict_fibo_zone di sini. Defaultnya True (Galak).
    def __init__(self, strict_fibo_zone: bool = True):
        self.strict_fibo_zone = strict_fibo_zone

    def detect_golden_fvg(self, df: pd.DataFrame, major_fibos: list) -> list:
        fvgs = []
        for i in range(2, len(df)):
            c1 = df.iloc[i-2]
            c2 = df.iloc[i-1]
            c3 = df.iloc[i]

            fvg_type = None
            top = None
            bottom = None

            if c3['low'] > c1['high']:
                fvg_type = 'bullish'
                top = c3['low']
                bottom = c1['high']
            elif c3['high'] < c1['low']:
                fvg_type = 'bearish'
                top = c1['low']
                bottom = c3['high']

            if not fvg_type:
                continue

            # Kalau strict_fibo_zone nyala, kita wajibin dia cek parent fibo
            if self.strict_fibo_zone:
                parent_fibo = next((f for f in major_fibos if f['impulse_start_ts'] <= c2['ts'] <= f['impulse_end_ts']), None)
                if not parent_fibo:
                    continue

                is_valid = False
                eq_price = parent_fibo['levels']['50.0%']['price']

                # Aturan Mutlak SMC: Beli di Discount (< 50%), Jual di Premium (> 50%)
                if fvg_type == 'bullish' and top < eq_price:
                    is_valid = True
                elif fvg_type == 'bearish' and bottom > eq_price:
                    is_valid = True
            else:
                # Kalo saklar dimatiin, bodo amat sama Fibo. Semua FVG valid diangkut!
                is_valid = True

            if is_valid:
                mitigated_ts, is_mitigated = df['ts'].iloc[-1], False
                for j in range(i+1, len(df)):
                    future_c = df.iloc[j]
                    if (fvg_type == 'bullish' and future_c['low'] < top) or (fvg_type == 'bearish' and future_c['high'] > bottom):
                        mitigated_ts, is_mitigated = future_c['ts'], True
                        break

                fvgs.append({
                    'start_ts': c2['ts'], 'end_ts': mitigated_ts,
                    'top': top, 'bottom': bottom,
                    'type': fvg_type, 'is_mitigated': is_mitigated
                })

        mode = "STRICT (Golden Zone)" if self.strict_fibo_zone else "BRUTAL (Semua FVG)"
        print(f"FVG Analyzer [{mode}]: Ketemu {len(fvgs)} FVG.")
        return fvgs