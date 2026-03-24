import pandas as pd
import numpy as np

class MarketStructureAnalyzer:
    def __init__(self, minor_window: int = 5, major_window: int = 25):
        self.minor_window = minor_window
        self.major_window = major_window

    def _map_structure(self, df: pd.DataFrame, window: int, col_name: str) -> pd.DataFrame:
        df_res = df.copy()
        window_size = (window * 2) + 1

        # REVISI BUG UJUNG KANAN (RIGHT-EDGE PROBLEM):
        # Tambahin min_periods=1 biar pas di ujung chart yang masa depannya belom ada,
        # dia tetep bisa ngitung titik extrem dari data yang tersisa ke belakang.
        df_res['is_ph'] = df_res['high'] == df_res['high'].rolling(window=window_size, center=True, min_periods=1).max()
        df_res['is_pl'] = df_res['low'] == df_res['low'].rolling(window=window_size, center=True, min_periods=1).min()

        structures = []
        last_ph = None
        last_pl = None

        for index, row in df_res.iterrows():
            struct_label = np.nan
            if row['is_ph']:
                if last_ph is None: struct_label = 'High'
                elif row['high'] > last_ph: struct_label = 'HH'
                else: struct_label = 'LH'
                last_ph = row['high']
            elif row['is_pl']:
                if last_pl is None: struct_label = 'Low'
                elif row['low'] > last_pl: struct_label = 'HL'
                else: struct_label = 'LL'
                last_pl = row['low']
            structures.append(struct_label)

        df_res[col_name] = structures
        df_res.drop(columns=['is_ph', 'is_pl'], inplace=True)
        return df_res

    def analyze(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty or 'high' not in df.columns:
            return df

        # Mapping dua layer struktur sekaligus
        df = self._map_structure(df, self.minor_window, 'structure_minor')
        df = self._map_structure(df, self.major_window, 'structure_major')

        print(f"MTF Structure beres (Fixed Edge Lag): Minor ({self.minor_window}), Major ({self.major_window})")
        return df