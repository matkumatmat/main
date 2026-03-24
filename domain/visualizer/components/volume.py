"""
Volume Component - Volume bars with conditional coloring.

Used for drawing volume bars on charts:
- Standard volume bars (green up, red down)
- Custom conditional coloring
- Volume profile visualization
"""

import pandas as pd
import plotly.graph_objects as go
from typing import Any, Optional
from domain.visualizer.components.base_component import BaseComponent


class VolumeBarComponent(BaseComponent):
    """
    Draws volume bars with conditional coloring.

    Example:
        volume = VolumeBarComponent(config_manager)
        fig = volume.draw(
            fig=fig,
            df=df,
            time_col='ts',
            volume_col='volume',
            open_col='open',
            close_col='close',
            row=2,
            config_key='CHART_SETTINGS.candle_colors'
        )
    """

    def draw(
        self,
        fig: go.Figure,
        df: pd.DataFrame,
        time_col: str = 'ts',
        volume_col: str = 'volume',
        open_col: str = 'open',
        close_col: str = 'close',
        config_key: str = None,
        row: int = None,
        col: int = None,
        **kwargs
    ) -> go.Figure:
        """
        Draw volume bars on figure.

        Args:
            fig: Plotly Figure object
            df: DataFrame with OHLCV data
            time_col: Column name for time/timestamp (default: 'ts')
            volume_col: Column name for volume (default: 'volume')
            open_col: Column name for open price (default: 'open')
            close_col: Column name for close price (default: 'close')
            config_key: Dot-notation path to config (e.g., 'CHART_SETTINGS.candle_colors')
            row: Subplot row (for multi-subplot charts)
            col: Subplot col
            **kwargs: Override parameters:
                - up_color: Color for up bars (str, default: '#00C853')
                - down_color: Color for down bars (str, default: '#FF1744')
                - opacity: Opacity (float, 0-1, default: 0.7)
                - name: Trace name (str, default: 'Volume')

        Returns:
            Modified Figure object
        """
        # Validate required columns
        required_cols = [time_col, volume_col, open_col, close_col]
        missing = [col for col in required_cols if col not in df.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

        # Merge config with kwargs
        if config_key:
            config = self._merge_config(config_key, **kwargs)
        else:
            config = kwargs

        # Extract parameters with defaults
        up_color = config.get('up', config.get('up_color', '#00C853'))
        down_color = config.get('down', config.get('down_color', '#FF1744'))
        opacity = config.get('opacity', 0.7)
        name = config.get('name', 'Volume')

        # Calculate conditional colors (green if close >= open, red otherwise)
        vol_colors = [
            up_color if row[close_col] >= row[open_col] else down_color
            for _, row in df.iterrows()
        ]

        # Add volume bar trace
        fig.add_trace(
            go.Bar(
                x=df[time_col],
                y=df[volume_col],
                marker_color=vol_colors,
                name=name,
                opacity=opacity,
                showlegend=False
            ),
            row=row,
            col=col
        )

        return fig

    def draw_with_ma(
        self,
        fig: go.Figure,
        df: pd.DataFrame,
        time_col: str = 'ts',
        volume_col: str = 'volume',
        volume_ma_col: str = 'volume_ma',
        open_col: str = 'open',
        close_col: str = 'close',
        config_key: str = None,
        row: int = None,
        col: int = None,
        **kwargs
    ) -> go.Figure:
        """
        Draw volume bars with volume moving average overlay.

        Args:
            fig: Plotly Figure object
            df: DataFrame with OHLCV data
            time_col: Column name for time/timestamp
            volume_col: Column name for volume
            volume_ma_col: Column name for volume MA (default: 'volume_ma')
            open_col: Column name for open price
            close_col: Column name for close price
            config_key: Dot-notation path to config
            row: Subplot row
            col: Subplot col
            **kwargs: Override parameters (same as draw, plus):
                - ma_color: Volume MA line color (str, default: '#FFD700')
                - ma_width: Volume MA line width (int, default: 1.5)
                - ma_name: Volume MA trace name (str, default: 'Vol MA')

        Returns:
            Modified Figure object
        """
        # Draw volume bars first
        fig = self.draw(
            fig=fig,
            df=df,
            time_col=time_col,
            volume_col=volume_col,
            open_col=open_col,
            close_col=close_col,
            config_key=config_key,
            row=row,
            col=col,
            **kwargs
        )

        # Add volume MA if column exists
        if volume_ma_col in df.columns:
            # Merge config with kwargs
            if config_key:
                config = self._merge_config(config_key, **kwargs)
            else:
                config = kwargs

            ma_color = config.get('ma_color', '#FFD700')
            ma_width = config.get('ma_width', 1.5)
            ma_name = config.get('ma_name', 'Vol MA')

            # Add volume MA line
            fig.add_trace(
                go.Scatter(
                    x=df[time_col],
                    y=df[volume_ma_col],
                    line=dict(color=ma_color, width=ma_width),
                    name=ma_name,
                    showlegend=False
                ),
                row=row,
                col=col
            )

        return fig
