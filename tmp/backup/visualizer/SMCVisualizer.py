import plotly.graph_objects as go
import pandas as pd

class SMCVisualizer:
    def __init__(self, smc_config: dict):
        self.config = smc_config

    def add_smc_lines(self, fig: go.Figure, breaks: list) -> go.Figure:
        if not self.config.get('show_markers', True) or not breaks:
            return fig

        for b in breaks:
            b_type_lower = b['type'].lower()
            cfg = self.config.get(b_type_lower, {})

            color = cfg.get('color', '#FFFFFF')
            opacity = cfg.get('opacity', 0.8)
            label_text = cfg.get('label', b['type'])

            # Gambar garis horizontal lurus dari swing point ke candle yang nge-break
            fig.add_shape(
                type="line",
                x0=b['start_ts'], y0=b['price'],
                x1=b['end_ts'], y1=b['price'],
                line=dict(color=color, width=2, dash="dash"),
                opacity=opacity
            )

            # --- REVISI POSISI TEKS KE TENGAH ---
            # Hitung titik tengah waktu (midpoint) antara awal dan akhir garis
            mid_ts = b['start_ts'] + (b['end_ts'] - b['start_ts']) / 2

            # Posisi y_shift tetep sama (atas buat bullish, bawah buat bearish)
            y_shift = 15 if b['direction'] == 'bullish' else -15

            fig.add_annotation(
                x=mid_ts,  # Koordinat X sekarang pake nilai tengah
                y=b['price'],
                text=label_text,
                showarrow=False,
                yshift=y_shift,
                font=dict(color=color, size=10, family="Arial Black")
            )

        print("Garis SMC BOS dan CHoCH berhasil ditimpa ke chart dengan teks di tengah.")
        return fig