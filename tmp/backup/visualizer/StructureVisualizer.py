# @title
import pandas as pd
import plotly.graph_objects as go

class StructureVisualizer:
    def __init__(self):
        pass

    def add_structure_markers(self, fig: go.Figure, df: pd.DataFrame, target_col: str = 'structure_major') -> go.Figure:
        if target_col not in df.columns:
            print(f"Error: Kolom '{target_col}' ga ada. Cek lagi nama kolom lu bos.")
            return fig

        # Filter baris yang strukturnya ga kosong buat kolom yang dipilih
        df_struct = df.dropna(subset=[target_col])

        for _, row in df_struct.iterrows():
            label = row[target_col]

            # Atur posisi teks (di atas high atau di bawah low)
            if label in ['HH', 'High', 'LH']:
                y_pos = row['high']
                # Kalau major kasih jarak agak jauh dikit biar ga nabrak candle
                y_shift = 20 if 'major' in target_col else 10
                # Bikin warna Major beda dikit biar lu bisa bedain kalau ditumpuk
                if 'major' in target_col:
                    font_color = '#00FFCC' if label == 'HH' else ('#FF5555' if label == 'LH' else '#DDDDDD')
                else:
                    font_color = '#00FF00' if label == 'HH' else ('#FF1744' if label == 'LH' else '#FFFFFF')
            else:
                y_pos = row['low']
                y_shift = -20 if 'major' in target_col else -10
                if 'major' in target_col:
                    font_color = '#00FFCC' if label == 'HL' else ('#FF5555' if label == 'LL' else '#DDDDDD')
                else:
                    font_color = '#00FF00' if label == 'HL' else ('#FF1744' if label == 'LL' else '#FFFFFF')

            fig.add_annotation(
                x=row['ts'],
                y=y_pos,
                text=label,
                showarrow=False,
                yshift=y_shift,
                font=dict(color=font_color, size=11 if 'major' in target_col else 9, family="Arial Black")
            )

        print(f"Marker Market Structure buat '{target_col}' berhasil digambar.")
        return fig