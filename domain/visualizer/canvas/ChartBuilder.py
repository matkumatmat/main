"""
ChartBuilder - Flexible candlestick chart builder with modular overlay system.
"""

from typing import Optional
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from domain.visualizer.canvas.base_canvas import BaseCanvas


class ChartBuilder(BaseCanvas):
    """
    Flexible candlestick chart builder with modular overlay support.

    Features:
    - Base candlestick chart + volume subplot
    - Time filtering (start_ts, end_ts) for session/daily reports
    - Session filtering (asia, london, ny, sydney)
    - MTF labeling (1H, 4H, 1D)
    - Modular overlay system (add any overlay via add_overlay())
    - Dependency injection (no hardcoded analyzer imports)

    Usage:
        # Basic chart
        chart = ChartBuilder(df, title="BTC/USDT")
        chart.add_overlay(FVGOverlay(fvg_events))
        fig = chart.build()
        fig.show()

        # Session-only chart (London)
        chart = ChartBuilder(
            df,
            title="London Session Analysis",
            start_ts=pd.Timestamp('2026-03-23 08:00:00', tz='UTC'),
            end_ts=pd.Timestamp('2026-03-23 17:00:00', tz='UTC'),
            session='london'
        )
        chart.add_overlay(BOSOverlay(london_bos))
        fig = chart.build()

        # MTF chart (HTF 1H)
        chart = ChartBuilder(df_1h, title="HTF Trend", timeframe='1H', height=600)
        chart.add_overlay(BOSOverlay(htf_bos))
        fig = chart.build()
    """

    def __init__(
        self,
        df: pd.DataFrame,
        title: str = "Price Chart",
        height: int = 800,
        show_volume: bool = True,
        show_vwap: bool = True,
        start_ts: Optional[pd.Timestamp] = None,
        end_ts: Optional[pd.Timestamp] = None,
        session: Optional[str] = None,
        timeframe: Optional[str] = None
    ):
        """
        Initialize ChartBuilder.

        Args:
            df: DataFrame with OHLCV data (must have 'ts', 'open', 'high', 'low', 'close')
            title: Chart title
            height: Chart height in pixels (default: 800)
            show_volume: Show volume subplot (default: True)
            show_vwap: Show VWAP line on price chart (default: True, requires 'vwap' column)
            start_ts: Filter start time (for session/daily reports)
            end_ts: Filter end time
            session: Filter by session name ('asia', 'london', 'ny', 'sydney')
            timeframe: Timeframe label for MTF reports ('5m', '1H', '4H', '1D')
        """
        super().__init__(
            df=df,
            title=title,
            height=height,
            start_ts=start_ts,
            end_ts=end_ts,
            session=session,
            timeframe=timeframe
        )
        self.show_volume = show_volume
        self.show_vwap = show_vwap
        self._original_df = df.copy()  # Keep original for re-zooming

        # Validate required columns
        required_cols = ['ts', 'open', 'high', 'low', 'close']
        missing = [col for col in required_cols if col not in self.df.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

    def zoom_around(
        self,
        ts: pd.Timestamp,
        before_hours: int = 6,
        after_hours: int = 2
    ) -> 'ChartBuilder':
        """
        Zoom centered on specific timestamp.

        Args:
            ts: Center timestamp (e.g., event timestamp from analyzer)
            before_hours: Hours to show before center (default: 6)
            after_hours: Hours to show after center (default: 2)

        Returns:
            Self (for method chaining)

        Example:
            chart = ChartBuilder(df).zoom_around(event['ts'], before_hours=4, after_hours=2)
        """
        self.start_ts = ts - pd.Timedelta(hours=before_hours)
        self.end_ts = ts + pd.Timedelta(hours=after_hours)
        self.df = self._filter_by_time(self._original_df, self.start_ts, self.end_ts)
        return self

    def zoom_range(
        self,
        start: pd.Timestamp,
        end: pd.Timestamp
    ) -> 'ChartBuilder':
        """
        Zoom to specific time range.

        Args:
            start: Start timestamp
            end: End timestamp

        Returns:
            Self (for method chaining)

        Example:
            chart = ChartBuilder(df).zoom_range(session_start, session_end)
        """
        self.start_ts = start
        self.end_ts = end
        self.df = self._filter_by_time(self._original_df, self.start_ts, self.end_ts)
        return self

    def zoom_last(self, days: int = 7) -> 'ChartBuilder':
        """
        Zoom to last N days of data.

        Args:
            days: Number of days to show (default: 7)

        Returns:
            Self (for method chaining)

        Example:
            chart = ChartBuilder(df).zoom_last(days=3)
        """
        self.end_ts = self._original_df['ts'].max()
        self.start_ts = self.end_ts - pd.Timedelta(days=days)
        self.df = self._filter_by_time(self._original_df, self.start_ts, self.end_ts)
        return self

    def zoom_date(self, date: str) -> 'ChartBuilder':
        """
        Zoom to specific date (full 24 hours).

        Args:
            date: Date string in 'YYYY-MM-DD' format

        Returns:
            Self (for method chaining)

        Example:
            chart = ChartBuilder(df).zoom_date('2026-03-10')
        """
        tz = self._original_df['ts'].dt.tz
        self.start_ts = pd.Timestamp(f'{date} 00:00:00', tz=tz)
        self.end_ts = pd.Timestamp(f'{date} 23:59:59', tz=tz)
        self.df = self._filter_by_time(self._original_df, self.start_ts, self.end_ts)
        return self

    def zoom_reset(self) -> 'ChartBuilder':
        """
        Reset zoom to show all data.

        Returns:
            Self (for method chaining)
        """
        self.start_ts = None
        self.end_ts = None
        self.df = self._original_df.copy()
        return self

    def _create_base_chart(self) -> go.Figure:
        """
        Create base candlestick chart with volume subplot.

        Returns:
            Plotly Figure with candlestick and volume (if enabled)
        """
        # Create subplots (price + volume)
        rows = 2 if self.show_volume else 1
        row_heights = [0.7, 0.3] if self.show_volume else [1.0]

        fig = make_subplots(
            rows=rows,
            cols=1,
            shared_xaxes=True,
            row_heights=row_heights,
            vertical_spacing=0.03,
            subplot_titles=None
        )

        # Add candlestick chart
        fig.add_trace(
            go.Candlestick(
                x=self.df['ts'],
                open=self.df['open'],
                high=self.df['high'],
                low=self.df['low'],
                close=self.df['close'],
                name='Price',
                increasing_line_color='green',
                decreasing_line_color='red'
            ),
            row=1, col=1
        )

        # Add VWAP line and bands (if enabled and vwap column exists)
        if self.show_vwap and 'vwap' in self.df.columns:
            # Add VWAP center line
            fig.add_trace(
                go.Scatter(
                    x=self.df['ts'],
                    y=self.df['vwap'],
                    name='VWAP',
                    line=dict(color='rgba(255, 255, 0, 0.9)', width=2, dash='solid'),
                    mode='lines',
                    showlegend=True
                ),
                row=1, col=1
            )

            # Add VWAP bands if they exist
            # Band 1 (1 std dev)
            if 'vwap_upper_1' in self.df.columns and 'vwap_lower_1' in self.df.columns:
                # Upper band 1
                fig.add_trace(
                    go.Scatter(
                        x=self.df['ts'],
                        y=self.df['vwap_upper_1'],
                        name='VWAP +1σ',
                        line=dict(color='rgba(255, 255, 0, 0.3)', width=1, dash='dot'),
                        mode='lines',
                        showlegend=False,
                        hoverinfo='skip'
                    ),
                    row=1, col=1
                )
                # Lower band 1
                fig.add_trace(
                    go.Scatter(
                        x=self.df['ts'],
                        y=self.df['vwap_lower_1'],
                        name='VWAP -1σ',
                        line=dict(color='rgba(255, 255, 0, 0.3)', width=1, dash='dot'),
                        mode='lines',
                        fill='tonexty',  # Fill between upper and lower
                        fillcolor='rgba(255, 255, 0, 0.1)',
                        showlegend=False,
                        hoverinfo='skip'
                    ),
                    row=1, col=1
                )

            # Band 2 (2 std dev)
            if 'vwap_upper_2' in self.df.columns and 'vwap_lower_2' in self.df.columns:
                # Upper band 2
                fig.add_trace(
                    go.Scatter(
                        x=self.df['ts'],
                        y=self.df['vwap_upper_2'],
                        name='VWAP +2σ',
                        line=dict(color='rgba(255, 255, 0, 0.2)', width=1, dash='dash'),
                        mode='lines',
                        showlegend=False,
                        hoverinfo='skip'
                    ),
                    row=1, col=1
                )
                # Lower band 2
                fig.add_trace(
                    go.Scatter(
                        x=self.df['ts'],
                        y=self.df['vwap_lower_2'],
                        name='VWAP -2σ',
                        line=dict(color='rgba(255, 255, 0, 0.2)', width=1, dash='dash'),
                        mode='lines',
                        showlegend=False,
                        hoverinfo='skip'
                    ),
                    row=1, col=1
                )

        # Add volume bars (if enabled and volume column exists)
        if self.show_volume and 'volume' in self.df.columns:
            # Color bars based on price direction
            colors = [
                'red' if row['close'] < row['open'] else 'green'
                for _, row in self.df.iterrows()
            ]

            fig.add_trace(
                go.Bar(
                    x=self.df['ts'],
                    y=self.df['volume'],
                    name='Volume',
                    marker_color=colors,
                    showlegend=False
                ),
                row=2, col=1
            )

        return fig

    def build(self) -> go.Figure:
        """
        Build final chart with all overlays.

        Returns:
            Plotly Figure ready to display
        """
        # Create base chart
        fig = self._create_base_chart()

        # Render all overlays
        for overlay in self.overlays:
            overlay.render(fig)

        # Update layout
        fig.update_layout(
            title=self._get_title_with_metadata(),
            height=self.height,
            xaxis_rangeslider_visible=False,
            template='plotly_dark',
            hovermode='x unified',
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )

        # Update y-axis labels
        fig.update_yaxes(title_text="Price", row=1, col=1)
        if self.show_volume:
            fig.update_yaxes(title_text="Volume", row=2, col=1)

        # Update x-axis label
        xaxis_row = 2 if self.show_volume else 1
        fig.update_xaxes(title_text="Time", row=xaxis_row, col=1)

        # PAKSA ZOOM DAN AUTO-SCALE Y-AXIS BIAR KAGA GEPENG
        if self.start_ts is not None and self.end_ts is not None:
            # 1. Kunci sumbu X
            fig.update_xaxes(range=[self.start_ts, self.end_ts])
            
            # 2. Cari data spesifik di range zoom (Bypass _filter_by_time lu yang ampas)
            mask = (self._original_df['ts'] >= self.start_ts) & (self._original_df['ts'] <= self.end_ts)
            zoom_df = self._original_df[mask]
            
            # 3. Kunci sumbu Y (Harga dan Volume) pake lokal min/max
            if not zoom_df.empty:
                y_min = zoom_df['low'].min()
                y_max = zoom_df['high'].max()
                y_pad = (y_max - y_min) * 0.1 # Kasih nafas 10% atas bawah
                fig.update_yaxes(range=[y_min - y_pad, y_max + y_pad], row=1, col=1)
                
                # Biar volume di bawah juga rapi kaga ikutan rata
                if self.show_volume and 'volume' in zoom_df.columns:
                    v_max = zoom_df['volume'].max()
                    fig.update_yaxes(range=[0, v_max * 1.2], row=2, col=1)

        return fig     

    def add_annotation(
        self,
        text: str,
        x: pd.Timestamp,
        y: float,
        showarrow: bool = True,
        arrowhead: int = 2,
        bgcolor: str = "rgba(255, 255, 255, 0.8)",
        font_size: int = 10,
        font_color: str = "black",
        **kwargs
    ):
        """
        Add text annotation to chart (helper method for reasoning boxes).

        Args:
            text: Annotation text
            x: X-coordinate (timestamp)
            y: Y-coordinate (price)
            showarrow: Show arrow pointing to coordinate
            arrowhead: Arrow style (0-8)
            bgcolor: Background color
            font_size: Font size
            font_color: Font color
            **kwargs: Additional annotation parameters

        Returns:
            Self (for method chaining)
        """
        annotation = {
            'text': text,
            'x': x,
            'y': y,
            'showarrow': showarrow,
            'arrowhead': arrowhead,
            'bgcolor': bgcolor,
            'font': dict(size=font_size, color=font_color),
            'align': 'left',
            'xanchor': 'left',
            'yanchor': 'middle',
            **kwargs
        }

        # Store annotation (will be added in build())
        if not hasattr(self, '_annotations'):
            self._annotations = []
        self._annotations.append(annotation)

        return self

    def add_marker(
        self,
        x: pd.Timestamp,
        y: float,
        color: str = 'blue',
        size: int = 10,
        symbol: str = 'circle',
        name: str = 'Marker'
    ):
        """
        Add marker point to chart (helper method for entry/exit points).

        Args:
            x: X-coordinate (timestamp)
            y: Y-coordinate (price)
            color: Marker color
            size: Marker size
            symbol: Marker symbol ('circle', 'triangle-up', 'triangle-down', etc)
            name: Marker name (for legend)

        Returns:
            Self (for method chaining)
        """
        marker = {
            'x': x,
            'y': y,
            'color': color,
            'size': size,
            'symbol': symbol,
            'name': name
        }

        # Store marker (will be added in build())
        if not hasattr(self, '_markers'):
            self._markers = []
        self._markers.append(marker)

        return self

    def _apply_annotations_and_markers(self, fig: go.Figure):
        """
        Apply stored annotations and markers to figure.

        Args:
            fig: Plotly Figure to modify
        """
        # Add annotations
        if hasattr(self, '_annotations'):
            for ann in self._annotations:
                fig.add_annotation(**ann)

        # Add markers
        if hasattr(self, '_markers'):
            for marker in self._markers:
                fig.add_trace(go.Scatter(
                    x=[marker['x']],
                    y=[marker['y']],
                    mode='markers',
                    marker=dict(
                        color=marker['color'],
                        size=marker['size'],
                        symbol=marker['symbol']
                    ),
                    name=marker['name'],
                    showlegend=False
                ))
