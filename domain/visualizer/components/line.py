"""
Line Component - Horizontal and diagonal lines for Fib, S/R, Trendlines.

Used for drawing lines on charts:
- Fibonacci retracement levels (horizontal)
- Support/Resistance levels (horizontal)
- ORB high/low levels (horizontal)
- Trendlines (diagonal: ITL, ETL)
- Channels (parallel diagonal lines)
- Rays (infinite lines from one point)
"""

import plotly.graph_objects as go
from typing import Any, Optional
from domain.visualizer.components.base_component import BaseComponent


class LineComponent(BaseComponent):
    """
    Draws horizontal and diagonal lines on chart.

    Example:
        line = LineComponent(config_manager)

        # Horizontal line (Fibonacci, S/R)
        fig = line.draw_horizontal(
            fig=fig,
            x0=start_ts, x1=end_ts,
            y=price,
            config_key='FIBONACCI_SETTINGS',
            color='#FFD700',
            dash='dot'
        )

        # Diagonal line (Trendline)
        fig = line.draw_diagonal(
            fig=fig,
            x0=ts1, y0=price1,
            x1=ts2, y1=price2,
            config_key='TRENDLINE_SETTINGS',
            color='#00FF00',
            width=2
        )
    """

    def draw(self, fig: go.Figure, **kwargs) -> go.Figure:
        """
        Generic draw method - delegates to specific line methods.

        Use draw_horizontal(), draw_diagonal(), or draw_ray() instead.
        This method is here to satisfy abstract base class.

        Args:
            fig: Plotly Figure object
            **kwargs: Must include either:
                - 'y' for horizontal line
                - 'y0' and 'y1' for diagonal line

        Returns:
            Modified Figure object
        """
        # Detect line type from kwargs
        if 'y' in kwargs and 'y0' not in kwargs:
            # Horizontal line
            return self.draw_horizontal(fig=fig, **kwargs)
        elif 'y0' in kwargs and 'y1' in kwargs:
            # Diagonal line
            return self.draw_diagonal(fig=fig, **kwargs)
        else:
            raise ValueError(
                "LineComponent.draw() requires either 'y' (horizontal) or 'y0'/'y1' (diagonal). "
                "Use draw_horizontal() or draw_diagonal() directly for clarity."
            )

    def draw_horizontal(
        self,
        fig: go.Figure,
        x0: Any,
        x1: Any,
        y: float,
        config_key: str = None,
        row: int = None,
        col: int = None,
        **kwargs
    ) -> go.Figure:
        """
        Draw horizontal line on figure.

        Args:
            fig: Plotly Figure object
            x0: Left edge (timestamp or x-axis value)
            x1: Right edge (timestamp or x-axis value)
            y: Y-axis value (price level)
            config_key: Dot-notation path to config
            row: Subplot row
            col: Subplot col
            **kwargs: Override parameters:
                - color: Line color (str)
                - width: Line width (int, default: 1)
                - dash: Line style ('solid', 'dot', 'dash', default: 'solid')
                - opacity: Opacity (float, 0-1, default: 0.8)
                - layer: 'below' or 'above' (default: 'below')

        Returns:
            Modified Figure object
        """
        return self._draw_line(
            fig=fig,
            x0=x0, y0=y,
            x1=x1, y1=y,
            config_key=config_key,
            row=row,
            col=col,
            **kwargs
        )

    def draw_diagonal(
        self,
        fig: go.Figure,
        x0: Any,
        y0: float,
        x1: Any,
        y1: float,
        config_key: str = None,
        row: int = None,
        col: int = None,
        **kwargs
    ) -> go.Figure:
        """
        Draw diagonal line on figure (trendlines, channels).

        Args:
            fig: Plotly Figure object
            x0: Start x (timestamp)
            y0: Start y (price)
            x1: End x (timestamp)
            y1: End y (price)
            config_key: Dot-notation path to config
            row: Subplot row
            col: Subplot col
            **kwargs: Override parameters (same as draw_horizontal)

        Returns:
            Modified Figure object
        """
        return self._draw_line(
            fig=fig,
            x0=x0, y0=y0,
            x1=x1, y1=y1,
            config_key=config_key,
            row=row,
            col=col,
            **kwargs
        )

    def draw_ray(
        self,
        fig: go.Figure,
        x0: Any,
        y0: float,
        angle: float,
        x_end: Any,
        config_key: str = None,
        row: int = None,
        col: int = None,
        **kwargs
    ) -> go.Figure:
        """
        Draw ray (infinite line from one point).

        Args:
            fig: Plotly Figure object
            x0: Start x (timestamp)
            y0: Start y (price)
            angle: Slope angle (rise/run)
            x_end: End x to extend ray to
            config_key: Dot-notation path to config
            row: Subplot row
            col: Subplot col
            **kwargs: Override parameters (same as draw_horizontal)

        Returns:
            Modified Figure object
        """
        # Calculate end y based on angle
        # This is simplified - real implementation would need proper time delta calculation
        y1 = y0 + angle  # Placeholder - adjust based on actual slope calculation

        return self._draw_line(
            fig=fig,
            x0=x0, y0=y0,
            x1=x_end, y1=y1,
            config_key=config_key,
            row=row,
            col=col,
            **kwargs
        )

    def _draw_line(
        self,
        fig: go.Figure,
        x0: Any,
        y0: float,
        x1: Any,
        y1: float,
        config_key: str = None,
        row: int = None,
        col: int = None,
        **kwargs
    ) -> go.Figure:
        """
        Internal method to draw line with given coordinates.

        Args:
            fig: Plotly Figure object
            x0, y0: Start coordinates
            x1, y1: End coordinates
            config_key: Dot-notation path to config
            row: Subplot row
            col: Subplot col
            **kwargs: Override parameters

        Returns:
            Modified Figure object
        """
        # Merge config with kwargs
        if config_key:
            config = self._merge_config(config_key, **kwargs)
        else:
            config = kwargs

        # Extract parameters with defaults
        color = config.get('color', '#FFFFFF')
        width = config.get('width', config.get('line_width', 1))
        dash = config.get('dash', 'solid')
        opacity = config.get('opacity', 0.8)
        layer = config.get('layer', 'below')

        # Add line shape
        fig.add_shape(
            type="line",
            x0=x0, y0=y0,
            x1=x1, y1=y1,
            line=dict(
                color=color,
                width=width,
                dash=dash
            ),
            opacity=opacity,
            layer=layer,
            row=row,
            col=col
        )

        return fig
