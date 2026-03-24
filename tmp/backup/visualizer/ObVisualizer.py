# @title
import plotly.graph_objects as go

class OBVisualizer:
    def __init__(self):
        pass

    def add_ob_boxes(self, fig: go.Figure, obs: list) -> go.Figure:
        if not obs:
            return fig

        for ob in obs:
            color = '#888888'  # Abu-abu netral biar ga tabrakan sama warna FVG

            # Gambar kotak OB dari candle pembentuknya sampe ke awal FVG
            fig.add_shape(
                type="rect",
                x0=ob['ts'], y0=ob['bottom'],
                x1=ob['fvg_start_ts'], y1=ob['top'],
                fillcolor=color,
                line=dict(color=color, width=1),
                opacity=0.3,
                layer="below"
            )

            fig.add_annotation(
                x=ob['ts'],
                y=ob['top'] if ob['type'] == 'bearish_ob' else ob['bottom'],
                text="OB",
                showarrow=False,
                yshift=10 if ob['type'] == 'bearish_ob' else -10,
                font=dict(color=color, size=9, family="Arial Black")
            )
        return fig


