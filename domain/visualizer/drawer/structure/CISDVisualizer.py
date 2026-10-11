from typing import List, Dict, Any
import plotly.graph_objects as go
import pandas as pd

from domain.visualizer.drawer.base_visualizer import BaseVisualizer
from domain.visualizer.components import LabelComponent
from core.config import ConfigManager

class CISDVisualizer(BaseVisualizer):
    """
    Render Change in State of Delivery (CISD) with short, clean subtle lines.
    """

    def __init__(self, config_manager: ConfigManager, **kwargs):
        super().__init__(config_manager, **kwargs)
        self.label = LabelComponent(config_manager)

    def render(
        self,
        fig: go.Figure,
        events: List[Dict[str, Any]],
        row: int = 1,
        col: int = 1,
        **kwargs
    ) -> go.Figure:
        
        self._log_render_start(events)
        rendered_count = 0

        for event in events:
            start_ts = event.get('start_ts')
            end_ts = event.get('end_ts')
            price = event.get('price')
            direction = event.get('direction')
            tf = event.get('tf', '')

            if not all([start_ts, end_ts, price, direction]):
                continue

            line_color = 'rgba(0, 255, 255, 0.7)' if direction == 'bullish' else 'rgba(255, 0, 255, 0.7)'
            text_color = 'rgba(0, 255, 255, 1)' if direction == 'bullish' else 'rgba(255, 0, 255, 1)'
            label_text = f"CISD {tf}".strip()

            # Gambar garis dari start_ts ke end_ts (sama kayak BOS/CHoCH/MSS)
            fig.add_shape(
                type="line",
                x0=start_ts, y0=price,
                x1=end_ts, y1=price,
                line=dict(color=line_color, width=1.5, dash="dash"),
                row=row, col=col
            )

            # Label di tengah garis
            mid_ts = start_ts + (end_ts - start_ts) / 2
            y_shift = 20 if direction == 'bullish' else -20

            fig = self.label.draw(
                fig=fig,
                x=mid_ts,
                y=price,
                text=label_text,
                color=text_color,
                font_size=10,
                font_family='Arial',
                xanchor='center',
                yanchor='middle',
                yshift=y_shift,
                opacity=0.9,
                row=row,
                col=col
            )

            rendered_count += 1

        self._log_render_complete(rendered_count)
        return fig