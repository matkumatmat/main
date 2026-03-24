"""
Box Component - Rectangle zones for FVG, OB, Sessions, etc.

Used for drawing rectangular zones on charts:
- FVG zones (bullish/bearish)
- Order Block zones
- Session ranges
- Supply/Demand zones
- Premium/Discount zones
"""

import plotly.graph_objects as go
from typing import Any
from domain.visualizer.components.base_component import BaseComponent


class BoxComponent(BaseComponent):
    """
    Draws rectangular boxes/zones on chart.

    Example:
        box = BoxComponent(config_manager)
        fig = box.draw(
            fig=fig,
            x0=start_ts, y0=bottom,
            x1=end_ts, y1=top,
            config_key='FVG_SETTINGS.bullish',
            fillcolor='#00FF00',  # Override
            opacity=0.5
        )
    """

    def draw(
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
        Draw rectangular box on figure.

        Args:
            fig: Plotly Figure object
            x0: Left edge (timestamp or x-axis value)
            y0: Bottom edge (price)
            x1: Right edge (timestamp or x-axis value)
            y1: Top edge (price)
            config_key: Dot-notation path to config (e.g., 'FVG_SETTINGS.bullish')
            row: Subplot row (for multi-subplot charts)
            col: Subplot col (for multi-subplot charts)
            **kwargs: Override parameters:
                - fillcolor: Fill color (str)
                - line_color: Border color (str, default: None for no border)
                - line_width: Border width (int, default: 0)
                - opacity: Opacity (float, 0-1)
                - layer: 'below' or 'above' traces (default: 'below')

        Returns:
            Modified Figure object
        """
        # Merge config with kwargs
        if config_key:
            config = self._merge_config(config_key, **kwargs)
        else:
            config = kwargs

        # Extract parameters with defaults
        fillcolor = config.get('color', config.get('fillcolor', '#888888'))
        line_color = config.get('line_color', None)
        line_width = config.get('line_width', 0)
        opacity = config.get('opacity', config.get('opacity_active', 0.3))
        layer = config.get('layer', 'below')

        # Build line dict
        line_dict = {'width': line_width}
        if line_color:
            line_dict['color'] = line_color

        # Add shape
        fig.add_shape(
            type="rect",
            x0=x0, y0=y0,
            x1=x1, y1=y1,
            fillcolor=fillcolor,
            line=line_dict,
            opacity=opacity,
            layer=layer,
            row=row,
            col=col
        )

        return fig
