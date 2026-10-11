from typing import List, Dict, Any
import plotly.graph_objects as go

from domain.visualizer.drawer.base_visualizer import BaseVisualizer
from domain.visualizer.components import LabelComponent
from core.config import ConfigManager

class BOSVisualizer(BaseVisualizer):
    """
    Render Break of Structure (BOS) dotted lines and labels.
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
        Render BOS patterns on figure.
        """
        self._log_render_start(events)
        rendered_count = 0

        for event in events:
            start_ts = event.get('start_ts')
            end_ts = event.get('end_ts')
            price = event.get('price')
            direction = event.get('direction')
            tf = event.get('tf', '') # Diambil kalau kita passing Timeframe dari main.py

            if not all([start_ts, end_ts, price, direction]):
                continue

            # Konfigurasi Visual Sesuai Arah
            line_color = 'rgba(0, 255, 0, 0.8)' if direction == 'bullish' else 'rgba(255, 0, 0, 0.8)'
            text_color = 'rgba(0, 255, 0, 1)' if direction == 'bullish' else 'rgba(255, 0, 0, 1)'
            
            # Label Format (Contoh: "BOS 4H" atau cuma "BOS")
            label_text = f"BOS {tf}".strip()

            # 1. Gambar Dotted Line dari awal Swing (x) sampai titik di tembus (breakout)
            fig.add_shape(
                type="line",
                x0=start_ts, y0=price,
                x1=end_ts, y1=price,
                line=dict(color=line_color, width=1, dash="dot"),
                row=row, col=col
            )

            # 2. Gambar Label Teks persis di tengah garis
            mid_ts = start_ts + (end_ts - start_ts) / 2

            # Pixel-based offset untuk visual positioning (bukan price-space!)
            pixel_offset = 15  # pixels
            y_shift = pixel_offset if direction == 'bullish' else -pixel_offset

            fig = self.label.draw(
                fig=fig,
                x=mid_ts,
                y=price,  # Price tetap, offset pake yshift aja
                text=label_text,
                color=text_color,
                font_size=10,
                font_family='Arial',
                xanchor='center',
                yanchor='middle',
                yshift=y_shift,  # Shift label secara visual (pixel-based)
                opacity=0.8,
                row=row,
                col=col
            )
            
            rendered_count += 1

        self._log_render_complete(rendered_count)
        return fig