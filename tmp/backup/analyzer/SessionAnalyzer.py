import pandas as pd


class SessionAnalyzer:
    def __init__(self):
        pass

    def get_basic_stats(self, df: pd.DataFrame) -> pd.DataFrame:
        if 'session' not in df.columns:
            print("Error: Kolom 'session' tidak ditemukan. Pastikan cell deteksi sesi sudah dijalankan.")
            return pd.DataFrame()

        # Bikin copy biar nggak ngerusak dataframe utama
        df_eda = df.copy()

        # Hitung rentang harga (volatilitas per candle)
        df_eda['candle_range'] = df_eda['high'] - df_eda['low']

        # Kelompokkan berdasarkan sesi dan hitung statistiknya
        stats = df_eda.groupby('session').agg(
            total_candles=('session', 'count'),
            total_volume=('volume', 'sum'),
            avg_volume=('volume', 'mean'),
            avg_range=('candle_range', 'mean'),
            max_range=('candle_range', 'max')
        ).reset_index()

        # Urutkan berdasarkan volume tertinggi biar lu gampang liat mana sesi paling rame
        stats = stats.sort_values(by='total_volume', ascending=False).reset_index(drop=True)

        return stats

session_analyzer = SessionAnalyzer()
df_session_stats = session_analyzer.get_basic_stats(df_market)

print("Statistik Sesi Market:")
print(df_session_stats.to_string())