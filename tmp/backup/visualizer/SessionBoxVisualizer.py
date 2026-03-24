import pandas as pd
import plotly.graph_objects as go


class SessionBoxVisualizer:
    def __init__(self, session_config: dict):
        self.session_config = session_config

    def draw_session_boxes(self, fig: go.Figure, df: pd.DataFrame) -> go.Figure:
        if not self.session_config:
            print("Error: Config session kosong.")
            return fig

        tz_info = df['ts'].dt.tz
        unique_dates = df['date'].dropna().unique()

        for session_name, config in self.session_config.items():
            start_str = config.get('start')
            end_str = config.get('end')
            color = config.get('color', 'rgba(128, 128, 128, 0.1)')
            is_overnight = config.get('overnight', False)

            for d in unique_dates:
                try:
                    # Setup batas waktu berdasarkan config
                    start_time = pd.Timestamp(f"{d} {start_str}:00").tz_localize(tz_info)
                    end_time = pd.Timestamp(f"{d} {end_str}:00").tz_localize(tz_info)

                    if is_overnight:
                        end_time += pd.Timedelta(days=1)
                except Exception:
                    continue

                # Filter data di rentang sesi buat nyari high dan low
                mask = (df['ts'] >= start_time) & (df['ts'] <= end_time)
                df_session = df[mask]

                if df_session.empty:
                    continue

                session_high = df_session['high'].max()
                session_low = df_session['low'].min()

                # Gambar kotak di chart
                fig.add_shape(
                    type="rect",
                    x0=start_time,
                    y0=session_low,
                    x1=end_time,
                    y1=session_high,
                    fillcolor=color,
                    line=dict(width=0),  # Dibuat tanpa border biar rapi
                    layer="below"        # Pastiin ada di belakang candle
                )

        return fig