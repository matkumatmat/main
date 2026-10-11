from typing import List, Dict, Any
import plotly.graph_objects as go

from domain.visualizer.drawer.base_visualizer import BaseVisualizer
from domain.visualizer.components import LabelComponent
from core.config import ConfigManager

class MSSVisualizer(BaseVisualizer):
    """
    Render Market Structure Shift (MSS) dotted lines and labels.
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
        """
        Render MSS patterns on figure.
        """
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

            # Konfigurasi Visual Sesuai Arah
            # MSS gua kasih warna solid (ga transparan) biar lebih menonjol karena ini sinyal kuat
            line_color = 'rgba(0, 200, 255, 1)' if direction == 'bullish' else 'rgba(255, 100, 0, 1)'
            text_color = line_color
            
            label_text = f"MSS {tf}".strip()

            # 1. Gambar Dotted Line
            fig.add_shape(
                type="line",
                x0=start_ts, y0=price,
                x1=end_ts, y1=price,
                line=dict(color=line_color, width=3, dash="dot"), # Width gua tebelin dikit
                row=row, col=col
            )

            # 2. Gambar Label Teks persis di tengah
            mid_ts = start_ts + (end_ts - start_ts) / 2

            # Pixel-based offset untuk visual positioning
            pixel_offset = 22  # MSS highest offset (line width 3, most important)
            y_shift = pixel_offset if direction == 'bullish' else -pixel_offset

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
                opacity=1.0,
                row=row,
                col=col
            )
            
            rendered_count += 1

        self._log_render_complete(rendered_count)
        return fig