import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


class ChartVisualizer:
    def __init__(self, chart_config: dict):
        self.config = chart_config

    def create_base_chart(self, df: pd.DataFrame, time_col: str = 'ts') -> go.Figure:
        # Row 1 (60% layar) buat Price, Row 2 (20%) buat Volume, Row 3 (20%) buat RSI
        fig = make_subplots(
            rows=3, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.6, 0.2, 0.2]
        )

        # -----------------------------------------
        # ROW 1: CANDLESTICK & BOLLINGER BANDS
        # -----------------------------------------
        fig.add_trace(go.Candlestick(
            x=df[time_col], open=df['open'], high=df['high'],
            low=df['low'], close=df['close'], name='Price'
        ), row=1, col=1)

        if 'bb_upper' in df.columns:
            fig.add_trace(go.Scatter(
                x=df[time_col], y=df['bb_upper'],
                line=dict(color='rgba(150, 150, 150, 0.4)', width=1, dash='dot'),
                name='BB Upper'
            ), row=1, col=1)
            fig.add_trace(go.Scatter(
                x=df[time_col], y=df['bb_lower'],
                line=dict(color='rgba(150, 150, 150, 0.4)', width=1, dash='dot'),
                name='BB Lower'
            ), row=1, col=1)

        # ROW 2: VOLUME & VOLUME MA
        if 'volume' in df.columns:
            # Warna volume ijo kalo candle naik, merah kalo turun
            vol_colors = ['#00FF00' if row['close'] >= row['open'] else '#FF1744' for _, row in df.iterrows()]
            fig.add_trace(go.Bar(
                x=df[time_col], y=df['volume'], marker_color=vol_colors, name='Volume', opacity=0.7
            ), row=2, col=1)

            if 'vol_ma' in df.columns:
                fig.add_trace(go.Scatter(
                    x=df[time_col], y=df['vol_ma'],
                    line=dict(color='#FFD700', width=1.5), name='Vol MA 20'
                ), row=2, col=1)

        # ROW 3: RSI
        if 'rsi' in df.columns:
            fig.add_trace(go.Scatter(
                x=df[time_col], y=df['rsi'],
                line=dict(color='#00FFFF', width=1.5), name='RSI 14'
            ), row=3, col=1)

            # Garis Overbought (70) & Oversold (30)
            fig.add_hline(y=70, line_dash="dash", line_color="red", line_width=1, row=3, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="green", line_width=1, row=3, col=1)

        # LAYOUTING
        fig.update_layout(
            template='plotly_dark',
            height=900, # Gue tinggin dikit biar 3 barisnya kaga sempit
            xaxis_rangeslider_visible=False,
            margin=dict(l=50, r=50, t=50, b=50),
            showlegend=False
        )

        # Sembunyin slider yang jelek di row 1
        fig.update_xaxes(rangeslider=dict(visible=False))

        print("Base chart dengan Subplots (Price, Volume, RSI) berhasil dibikin.")
        return fig