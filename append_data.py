#!/usr/bin/env python3
"""
Script untuk append data2.csv ke data.csv dengan validasi timeframe
Memastikan tidak ada duplikasi timestamp dan data melanjutkan dari terakhir
"""
import pandas as pd
from datetime import datetime
from pathlib import Path

def read_csv_with_metadata(filepath: str) -> tuple[pd.DataFrame, dict]:
    """Baca CSV dengan metadata di header line 1"""
    with open(filepath, 'r') as f:
        header_line = f.readline().strip()

    # Parse metadata dari header
    metadata = {}
    if header_line.startswith('#'):
        parts = header_line[1:].split(',')
        for part in parts:
            if ':' in part:
                key, value = part.split(':', 1)
                metadata[key.strip()] = value.strip()

    # Baca data (skip header line)
    df = pd.read_csv(filepath, skiprows=1)
    return df, metadata

def append_data():
    """Main function untuk append data"""
    base_path = Path('/home/k/PROJECT/TRADING/main/domain/data')
    data_csv = base_path / 'data.csv'
    data2_csv = base_path / 'data2.csv'

    print("📖 Membaca data.csv...")
    df_existing, meta_existing = read_csv_with_metadata(data_csv)
    print(f"   Total bars: {len(df_existing)}")
    print(f"   Last timestamp: {df_existing['timestamp'].iloc[-1]}")
    print(f"   Symbol: {meta_existing.get('Symbol', 'N/A')}")
    print(f"   Timeframe: {meta_existing.get('Timeframe', 'N/A')}")

    print("\n📖 Membaca data2.csv...")
    df_new, meta_new = read_csv_with_metadata(data2_csv)
    print(f"   Total bars: {len(df_new)}")
    print(f"   Last timestamp: {df_new['timestamp'].iloc[-1]}")
    print(f"   Symbol: {meta_new.get('Symbol', 'N/A')}")
    print(f"   Timeframe: {meta_new.get('Timeframe', 'N/A')}")

    # Validasi timeframe match
    if meta_existing.get('Timeframe') != meta_new.get('Timeframe'):
        print(f"\n❌ ERROR: Timeframe tidak match!")
        print(f"   data.csv: {meta_existing.get('Timeframe')}")
        print(f"   data2.csv: {meta_new.get('Timeframe')}")
        return

    # Validasi symbol match
    if meta_existing.get('Symbol') != meta_new.get('Symbol'):
        print(f"\n❌ ERROR: Symbol tidak match!")
        print(f"   data.csv: {meta_existing.get('Symbol')}")
        print(f"   data2.csv: {meta_new.get('Symbol')}")
        return

    # Filter data baru (hanya yang timestamp > last timestamp di data.csv)
    last_timestamp = df_existing['timestamp'].iloc[-1]
    df_to_append = df_new[df_new['timestamp'] > last_timestamp]

    print(f"\n🔍 Filtering data baru...")
    print(f"   Last timestamp di data.csv: {last_timestamp}")
    print(f"   Total rows baru yang akan diappend: {len(df_to_append)}")

    if len(df_to_append) == 0:
        print("\n⚠️  Tidak ada data baru untuk diappend!")
        return

    # Append data
    df_combined = pd.concat([df_existing, df_to_append], ignore_index=True)

    print(f"\n✅ Menggabungkan data...")
    print(f"   Total bars setelah append: {len(df_combined)}")

    # Update metadata
    new_metadata = {
        'Symbol': meta_new.get('Symbol', 'OKX:BTCUSDT'),
        'Timeframe': meta_new.get('Timeframe', '5'),
        'Total Bars': str(len(df_combined)),
        'Fetched At': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }

    # Write to data.csv
    print(f"\n💾 Menyimpan ke data.csv...")
    with open(data_csv, 'w') as f:
        # Write metadata header
        header_parts = [f"{k}: {v}" for k, v in new_metadata.items()]
        f.write(f"# {', '.join(header_parts)}\n")

        # Write dataframe
        df_combined.to_csv(f, index=False)

    print(f"\n✅ BERHASIL!")
    print(f"   File: {data_csv}")
    print(f"   Total bars: {len(df_combined)}")
    print(f"   Bars ditambahkan: {len(df_to_append)}")
    print(f"   First timestamp: {df_combined['timestamp'].iloc[0]}")
    print(f"   Last timestamp: {df_combined['timestamp'].iloc[-1]}")

if __name__ == '__main__':
    append_data()
