"""
Label Component - Text annotations for all chart labels.

Used for drawing text labels on charts:
- FVG labels
- Order Block labels
- Structure labels (HH, HL, LH, LL)
- Fibonacci level labels
- Session labels
- Custom strategy labels
"""

import plotly.graph_objects as go
from typing import Any, Optional
from domain.visualizer.components.base_component import BaseComponent


class LabelComponent(BaseComponent):
    """
    Draws text labels/annotations on chart.

    Example:
        label = LabelComponent(config_manager)
        fig = label.draw(
            fig=fig,
            x=ts, y=price,
            text="FVG",
            config_key='FVG_SETTINGS.bullish',
            yshift=20,
            font_size=12
        )
    """

    def draw(
        self,
        fig: go.Figure,
        x: Any,
        y: float,
        text: str,
        config_key: str = None,
        row: int = None,
        col: int = None,
        **kwargs
    ) -> go.Figure:
        """
        Draw text label on figure.

        Args:
            fig: Plotly Figure object
            x: X position (timestamp or x-axis value)
            y: Y position (price)
            text: Label text
            config_key: Dot-notation path to config (e.g., 'FVG_SETTINGS.bullish')
            row: Subplot row
            col: Subplot col
            **kwargs: Override parameters:
                - color: Text color (str)
                - font_size: Font size (int, default: 9)
                - font_family: Font family (str, default: 'Arial')
                - xshift: Horizontal shift in pixels (int, default: 0)
                - yshift: Vertical shift in pixels (int, default: 0)
                - xanchor: 'left', 'center', 'right' (default: 'center')
                - yanchor: 'top', 'middle', 'bottom' (default: 'middle')
                - showarrow: Show arrow pointing to position (bool, default: False)
                - arrowhead: Arrow style (int, 0-8, default: 2)
                - arrowsize: Arrow size multiplier (float, default: 1)
                - arrowwidth: Arrow line width (int, default: 2)
                - arrowcolor: Arrow color (str, default: same as text color)
                - ax: Arrow x offset (int, default: 0)
                - ay: Arrow y offset (int, default: 0)
                - bgcolor: Background color (str, default: None)
                - bordercolor: Border color (str, default: None)
                - borderwidth: Border width (int, default: 0)
                - opacity: Opacity (float, 0-1, default: 1.0)
                - textangle: Text rotation angle in degrees (float, default: 0)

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
        font_size = config.get('font_size', 9)
        font_family = config.get('font_family', 'Arial')
        xshift = config.get('xshift', 0)
        yshift = config.get('yshift', 0)
        xanchor = config.get('xanchor', 'center')
        yanchor = config.get('yanchor', 'middle')
        showarrow = config.get('showarrow', False)
        opacity = config.get('opacity', 1.0)

        # Text angle for diagonal labels
        textangle = config.get('textangle', 0)

        # Build annotation dict
        annotation_dict = dict(
            x=x,
            y=y,
            text=text,
            showarrow=showarrow,
            xshift=xshift,
            yshift=yshift,
            xanchor=xanchor,
            yanchor=yanchor,
            textangle=textangle,
            font=dict(
                color=color,
                size=font_size,
                family=font_family
            ),
            opacity=opacity
        )

        # Add arrow parameters if enabled
        if showarrow:
            annotation_dict['arrowhead'] = config.get('arrowhead', 2)
            annotation_dict['arrowsize'] = config.get('arrowsize', 1)
            annotation_dict['arrowwidth'] = config.get('arrowwidth', 2)
            annotation_dict['arrowcolor'] = config.get('arrowcolor', color)
            annotation_dict['ax'] = config.get('ax', 0)
            annotation_dict['ay'] = config.get('ay', 0)

        # Add background/border if specified
        if 'bgcolor' in config:
            annotation_dict['bgcolor'] = config['bgcolor']
        if 'bordercolor' in config:
            annotation_dict['bordercolor'] = config['bordercolor']
        if 'borderwidth' in config:
            annotation_dict['borderwidth'] = config['borderwidth']

        # Add annotation (plotly uses different method for subplot-specific annotations)
        if row is not None or col is not None:
            annotation_dict['row'] = row
            annotation_dict['col'] = col
            annotation_dict['xref'] = f'x{row if row and row > 1 else ""}'
            annotation_dict['yref'] = f'y{row if row and row > 1 else ""}'

        fig.add_annotation(**annotation_dict)

        return fig
