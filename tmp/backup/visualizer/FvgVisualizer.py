import plotly.graph_objects as go

class FVGVisualizer:
    def __init__(self):
        pass

    def add_fvg_boxes(self, fig: go.Figure, fvgs: list) -> go.Figure:
        if not fvgs:
            return fig

        for fvg in fvgs:
            # Warna dasar
            color = '#00FF00' if fvg['type'] == 'bullish' else '#FF0000'

            # Kalau udah kesentuh (mitigated), kotaknya pudar. Kalau belum, kotaknya tebel terang.
            opacity = 0.15 if fvg['is_mitigated'] else 0.4

            # Gambar kotaknya
            fig.add_shape(
                type="rect",
                x0=fvg['start_ts'], y0=fvg['bottom'],
                x1=fvg['end_ts'], y1=fvg['top'],
                fillcolor=color,
                line=dict(width=0), # Tanpa border biar mulus
                opacity=opacity,
                layer="below"
            )

            # Label teks buat unmitigated FVG
            if not fvg['is_mitigated']:

                # ==========================================
                # REVISI: HITUNG TITIK TENGAH (MIDPOINT) WAKTU
                # ==========================================
                mid_ts = fvg['start_ts'] + (fvg['end_ts'] - fvg['start_ts']) / 2

                fig.add_annotation(
                    x=mid_ts, # Taruh kordinat X di tengah-tengah kotak
                    y=fvg['top'] if fvg['type'] == 'bearish' else fvg['bottom'],
                    text="FVG",
                    showarrow=False,
                    yshift=10 if fvg['type'] == 'bearish' else -10,
                    font=dict(color=color, size=9, family="Arial Black")
                )

        print("Box FVG Golden Zone berhasil digambar (Teks di Tengah).")
        return fig