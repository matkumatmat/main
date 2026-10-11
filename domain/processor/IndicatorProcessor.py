# @title
import pandas as pd
import numpy as np

class IndicatorProcessor:
    def __init__(self, rsi_period=14, bb_period=20, bb_std=2.0, vol_period=20):
        self.rsi_period = rsi_period
        self.bb_period = bb_period
        self.bb_std = bb_std
        self.vol_period = vol_period

    def add_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        df_res = df.copy()

        # 1. Volume Moving Average (Buat ngecek jejak institusi)
        if 'volume' in df_res.columns:
            df_res['vol_ma'] = df_res['volume'].rolling(window=self.vol_period).mean()
        else:
            df_res['vol_ma'] = 0

        # 2. Bollinger Bands (Buat ngukur Standar Deviasi / Ekstrem harga)
        df_res['bb_basis'] = df_res['close'].rolling(window=self.bb_period).mean()
        df_res['bb_dev'] = df_res['close'].rolling(window=self.bb_period).std()
        df_res['bb_upper'] = df_res['bb_basis'] + (self.bb_std * df_res['bb_dev'])
        df_res['bb_lower'] = df_res['bb_basis'] - (self.bb_std * df_res['bb_dev'])

        # 3. Simple RSI (Buat ngecek momentum exhaustion)
        delta = df_res['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=self.rsi_period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=self.rsi_period).mean()
        rs = gain / loss
        df_res['rsi'] = 100 - (100 / (1 + rs))

        print("Indikator RSI, BB (StdDev), dan Volume MA berhasil disuntik ke DataFrame.")
        return df_res
        