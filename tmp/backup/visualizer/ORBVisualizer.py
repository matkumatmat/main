# @title
import pandas as pd
import plotly.graph_objects as go

class ORBVisualizer:
    def __init__(self, orb_config: dict, session_config: dict):
        self.orb_config = orb_config
        self.session_config = session_config

    def add_orb(self, fig: go.Figure, df: pd.DataFrame, target_session: str = 'ny', offset_minutes: int = 0) -> go.Figure:
        if target_session not in self.session_config:
            print(f"Error: Sesi '{target_session}' ga nemu di config.")
            return fig

        if not self.orb_config.get('show_markers', True):
            return fig

        session_start_str = self.session_config[target_session]['start']
        session_end_str = self.session_config[target_session]['end']
        is_overnight = self.session_config[target_session].get('overnight', False)
        range_mins = self.orb_config.get('range_minutes', 15)

        unique_dates = df['date'].dropna().unique()
        tz_info = df['ts'].dt.tz

        for d in unique_dates:
            try:
                actual_start_time = pd.Timestamp(f"{d} {session_start_str}:00").tz_localize(tz_info)
                orb_start_time = actual_start_time + pd.Timedelta(minutes=offset_minutes)
                end_range_time = orb_start_time + pd.Timedelta(minutes=range_mins)

                end_time = pd.Timestamp(f"{d} {session_end_str}:00").tz_localize(tz_info)
                if is_overnight:
                    end_time += pd.Timedelta(days=1)

                if end_range_time >= end_time:
                    continue
            except Exception:
                continue

            mask_range = (df['ts'] >= orb_start_time) & (df['ts'] < end_range_time)
            df_range = df[mask_range]

            if df_range.empty:
                continue

            orh = df_range['high'].max()
            orl = df_range['low'].min()

            orh_cfg = self.orb_config.get('orh_line', {})
            orl_cfg = self.orb_config.get('orl_line', {})
            line_color = orh_cfg.get('color', '#FFD700')

            # Gambar garis kuning batas atas & bawah
            fig.add_shape(type="line", x0=end_range_time, y0=orh, x1=end_time, y1=orh, line=dict(color=line_color, width=2, dash="dot"), opacity=orh_cfg.get('opacity', 0.8))
            fig.add_shape(type="line", x0=end_range_time, y0=orl, x1=end_time, y1=orl, line=dict(color=line_color, width=2, dash="dot"), opacity=orl_cfg.get('opacity', 0.8))

            # Warnain candle ORB dengan numpuk trace baru
            fig.add_trace(go.Candlestick(
                x=df_range['ts'],
                open=df_range['open'],
                high=df_range['high'],
                low=df_range['low'],
                close=df_range['close'],
                increasing_line_color=line_color,
                decreasing_line_color=line_color,
                increasing_fillcolor=line_color,
                decreasing_fillcolor=line_color,
                showlegend=False,
                hoverinfo='skip'
            ))

            # Deteksi breakout
            mask_session = (df['ts'] >= end_range_time) & (df['ts'] <= end_time)
            df_session = df[mask_session]

            brk_up_done = False
            brk_dn_done = False

            # for _, row in df_session.iterrows():
            #     if not brk_up_done and row['close'] > orh:
            #         brk_up_cfg = self.orb_config.get('breakout_up', {})
            #         fig.add_annotation(x=row['ts'], y=row['low'], text=brk_up_cfg.get('label', 'BRK UP'), showarrow=True, arrowhead=2, ax=0, ay=40, font=dict(color=brk_up_cfg.get('color', '#00FF00'), size=10))
            #         brk_up_done = True

            #     if not brk_dn_done and row['close'] < orl:
            #         brk_dn_cfg = self.orb_config.get('breakout_down', {})
            #         fig.add_annotation(x=row['ts'], y=row['high'], text=brk_dn_cfg.get('label', 'BRK DOWN'), showarrow=True, arrowhead=2, ax=0, ay=-40, font=dict(color=brk_dn_cfg.get('color', '#FF0000'), size=10))
            #         brk_dn_done = True

            for _, row in df_session.iterrows():
                # INI DIUBAH (Cek body close solid)
                is_bullish = row['close'] > row['open']
                is_bearish = row['close'] < row['open']

                # Harus close di atas ORH DAN candle ijo
                if not brk_up_done and row['close'] > orh and is_bullish:
                    cfg = self.orb_config.get('breakout_up', {})
                    fig.add_annotation(x=row['ts'], y=row['low'], text=cfg.get('label', 'BRK UP'), showarrow=True, arrowhead=2, ax=0, ay=40, font=dict(color=cfg.get('color', '#00FF00'), size=10))
                    brk_up_done = True

                # Harus close di bawah ORL DAN candle merah
                if not brk_dn_done and row['close'] < orl and is_bearish:
                    cfg = self.orb_config.get('breakout_down', {})
                    fig.add_annotation(x=row['ts'], y=row['high'], text=cfg.get('label', 'BRK DOWN'), showarrow=True, arrowhead=2, ax=0, ay=-40, font=dict(color=cfg.get('color', '#FF0000'), size=10))
                    brk_dn_done = True

        return fig