"""
Marker Component - Symbols and markers for special events.

Used for drawing markers/symbols on charts:
- Liquidity sweep markers ($$$)
- BOS/CHoCH arrows
- Entry/Exit markers
- Custom event markers
"""

import plotly.graph_objects as go
from typing import Any, Optional
from domain.visualizer.components.base_component import BaseComponent


class MarkerComponent(BaseComponent):
    """
    Draws markers/symbols on chart.

    Example:
        marker = MarkerComponent(config_manager)
        fig = marker.draw(
            fig=fig,
            x=ts, y=price,
            config_key='LIQUIDITY_SETTINGS.sweep_sell',
            text='$$$',
            show_arrow=False
        )
    """

    def draw(
        self,
        fig: go.Figure,
        x: Any,
        y: float,
        config_key: str = None,
        text: str = None,
        show_arrow: bool = False,
        row: int = None,
        col: int = None,
        **kwargs
    ) -> go.Figure:
        """
        Draw marker/symbol on figure.

        Args:
            fig: Plotly Figure object
            x: X position (timestamp or x-axis value)
            y: Y position (price)
            config_key: Dot-notation path to config
            text: Marker text/symbol (str, default from config 'label')
            show_arrow: Show arrow pointing to position (bool, default: False)
            row: Subplot row
            col: Subplot col
            **kwargs: Override parameters:
                - color: Marker color (str)
                - font_size: Font size (int, default: 10)
                - font_family: Font family (str, default: 'Arial Black')
                - yshift: Vertical shift in pixels (int, default: 0)
                - arrowhead: Arrow style if show_arrow (int, 0-8, default: 2)
                - ax: Arrow x offset (int, default: 0)
                - ay: Arrow y offset (int, default: 40)

        Returns:
            Modified Figure object
        """
        # Merge config with kwargs
        if config_key:
            config = self._merge_config(config_key, **kwargs)
        else:
            config = kwargs

        # Extract parameters with defaults
        if text is None:
            text = config.get('label', '●')

        color = config.get('color', '#FFFFFF')
        font_size = config.get('font_size', 10)
        font_family = config.get('font_family', 'Arial Black')
        yshift = config.get('yshift', 0)

        # Build annotation dict
        annotation_dict = dict(
            x=x,
            y=y,
            text=text,
            showarrow=show_arrow,
            yshift=yshift,
            font=dict(
                color=color,
                size=font_size,
                family=font_family
            )
        )

        # Add arrow parameters if enabled
        if show_arrow:
            annotation_dict['arrowhead'] = config.get('arrowhead', 2)
            annotation_dict['ax'] = config.get('ax', 0)
            annotation_dict['ay'] = config.get('ay', 40)
            annotation_dict['arrowcolor'] = config.get('arrowcolor', color)

        # Add for subplots
        if row is not None or col is not None:
            annotation_dict['row'] = row
            annotation_dict['col'] = col
            annotation_dict['xref'] = f'x{row if row and row > 1 else ""}'
            annotation_dict['yref'] = f'y{row if row and row > 1 else ""}'

        fig.add_annotation(**annotation_dict)

        return fig

    def draw_scatter(
        self,
        fig: go.Figure,
        x_values: list,
        y_values: list,
        config_key: str = None,
        mode: str = 'markers',
        marker_symbol: str = 'circle',
        marker_size: int = 8,
        name: str = None,
        row: int = None,
        col: int = None,
        **kwargs
    ) -> go.Figure:
        """
        Draw scatter plot markers (for multiple points at once).

        Args:
            fig: Plotly Figure object
            x_values: List of x positions
            y_values: List of y positions
            config_key: Dot-notation path to config
            mode: 'markers', 'lines', 'lines+markers' (default: 'markers')
            marker_symbol: Plotly marker symbol (default: 'circle')
            marker_size: Marker size (int, default: 8)
            name: Trace name for legend
            row: Subplot row
            col: Subplot col
            **kwargs: Override parameters:
                - color: Marker color (str)
                - line_width: Line width if mode includes 'lines' (int)
                - line_dash: Line dash style ('solid', 'dot', 'dash')
                - opacity: Opacity (float, 0-1)

        Returns:
            Modified Figure object
        """
        # Merge config with kwargs
        if config_key:
            config = self._merge_config(config_key, **kwargs)
        else:
            config = kwargs

        # Extract parameters
        color = config.get('color', '#FFFFFF')
        opacity = config.get('opacity', 1.0)
        line_width = config.get('line_width', 2)
        line_dash = config.get('line_dash', 'solid')

        # Build marker dict
        marker_dict = dict(
            color=color,
            size=marker_size,
            symbol=marker_symbol
        )

        # Build line dict if needed
        line_dict = None
        if 'lines' in mode:
            line_dict = dict(
                color=color,
                width=line_width,
                dash=line_dash
            )

        # Create scatter trace
        trace = go.Scatter(
            x=x_values,
            y=y_values,
            mode=mode,
            marker=marker_dict,
            line=line_dict,
            name=name,
            opacity=opacity,
            showlegend=name is not None
        )

        # Add trace
        fig.add_trace(trace, row=row, col=col)

        return fig
