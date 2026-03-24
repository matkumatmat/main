import plotly.graph_objects as go


class LiquidityVisualizer:
    def __init__(self):
        pass

    def add_sweep_markers(self, fig: go.Figure, sweeps: list) -> go.Figure:
        if not sweeps:
            return fig

        for s in sweeps:
            color = '#ed050c' if 'Sell' in s['type'] else '#00FFFF'
            y_shift = 15 if 'Sell' in s['type'] else -15

            # Gambar garis x tanda disapu
            fig.add_annotation(
                x=s['end_ts'],
                y=s['price'],
                text="$$$",
                showarrow=False,
                yshift=y_shift,
                font=dict(color=color, size=10, family="Arial Black")
            )
        return fig