import plotly.graph_objects as go

class FibonacciVisualizer:
    def __init__(self):
        # Filter statis dibuang. Sekarang murni dinamis ngikutin config json lu.
        pass

    def add_historical_fibo(self, fig: go.Figure, historical_fibos: list) -> go.Figure:
        if not historical_fibos:
            return fig

        for fibo in historical_fibos:
            # Looping ini bakal narik SEMUA level yang ada di data config lu
            for label, data in fibo['levels'].items():

                # Biar chart lu tetep elegan dan ga pusing liatnya:
                # Garis 50% (Equilibrium) kita bikin tebel dan solid
                # Garis lainnya (23.6, 38.2, 61.8, dll) kita bikin tipis dan titik-titik (dot)
                line_width = 2 if label == '50.0%' else 1
                dash_style = "solid" if label == '50.0%' else "dot"

                # Gambar garis per area swing
                fig.add_shape(
                    type="line",
                    x0=fibo['start_ts'], y0=data['price'],
                    x1=fibo['end_ts'], y1=data['price'],
                    line=dict(color=data['color'], width=line_width, dash=dash_style),
                    opacity=0.4
                )

                # Label teks di taruh di ujung awal tarikan
                fig.add_annotation(
                    x=fibo['start_ts'],
                    y=data['price'],
                    text=label,
                    showarrow=False,
                    xanchor="left",
                    yshift=7,
                    font=dict(color=data['color'], size=8, family="Arial")
                )

        print("Semua level Fibo dari config berhasil digambar dinamis.")
        return fig