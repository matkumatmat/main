"""
Session Visualizer - Render session range boxes with labels.

Renders trading session ranges (Asia, London, NY, Sydney) as colored boxes
with session name labels. Supports filtering by session names.
"""

from typing import List, Dict, Any, Optional
import plotly.graph_objects as go

from domain.visualizer.drawer.base_visualizer import BaseVisualizer
from domain.visualizer.components import BoxComponent, LabelComponent
from core.config import ConfigManager


class SessionVisualizer(BaseVisualizer):
    """
    Render session range boxes with labels.

    Visualizes trading session ranges from SessionRangeAnalyzer events.
    Each session box shows:
    - Colored box spanning session high/low range
    - Border matching session color
    - Label at center of box showing session name

    Supports filtering to show specific sessions only.
    """

    def __init__(self, config_manager: ConfigManager, **kwargs):
        """
        Initialize SessionVisualizer.

        Args:
            config_manager: ConfigManager instance
            **kwargs: Optional parameters:
                - sessions_filter: List of session names to render (default: all)
                - show_labels: Show session labels (default: True)
                - box_opacity: Box fill opacity (default: 0.2)
                - border_width: Box border width (default: 2)
        """
        super().__init__(config_manager, **kwargs)

        # Initialize components
        self.box = BoxComponent(config_manager)
        self.label = LabelComponent(config_manager)

        # Get SESSIONS config
        self.sessions_config = self.config.get('SESSIONS', {})

    def render(
        self,
        fig: go.Figure,
        events: List[Dict[str, Any]],
        sessions_filter: Optional[List[str]] = None,
        show_labels: bool = True,
        box_opacity: float = 0.2,
        border_width: int = 2,
        row: int = 1,
        col: int = 1,
        **kwargs
    ) -> go.Figure:
        """
        Render session boxes on figure.
        ...
        """
        self._log_render_start(
            events,
            sessions_filter=sessions_filter,
            show_labels=show_labels
        )

        rendered_count = 0

        for event in events:
            session_name = event.get('session')

            # Apply filter if specified
            if sessions_filter and session_name not in sessions_filter:
                continue

            # Extract event data
            start_ts = event.get('start_ts')
            end_ts = event.get('end_ts')
            high = event.get('high')
            low = event.get('low')
            is_cbdr = event.get('is_cbdr', False)

            # Get session styling from config
            session_config = self.sessions_config.get(session_name, {})
            fillcolor = session_config.get('color', 'rgba(128, 128, 128, 0.1)')

            # Extract RGB from rgba for border color
            line_color = self._extract_rgb_from_rgba(fillcolor)

            # Render session box
            fig = self.box.draw(
                fig=fig,
                x0=start_ts,
                y0=low,
                x1=end_ts,
                y1=high,
                fillcolor=fillcolor,
                line_color=line_color,
                line_width=border_width,
                opacity=box_opacity,
                layer='below',
                row=row,
                col=col
            )

            # Render label if enabled (MODIFIKASI DI SINI BOS)
            if show_labels:
                label_text = self._build_label_text(session_name, is_cbdr, event)
                
                # Cari titik koordinat paling tengah dari box
                mid_y = (high + low) / 2
                # Karena ts itu Timestamp, lu cari selisihnya terus bagi dua
                mid_x = start_ts + (end_ts - start_ts) / 2

                fig = self.label.draw(
                    fig=fig,
                    x=mid_x,          # X di tengah
                    y=mid_y,          # Y di tengah
                    text=label_text,
                    color=line_color,
                    font_size=24,     # Gedein ukuran fontnya (lu atur aja sendiri kalau kurang gede)
                    font_family='Arial',
                    xanchor='center', # Pastiin jangkar X di tengah
                    yanchor='middle', # Pastiin jangkar Y di tengah
                    textangle=-45,    # Ini yang bikin miring! Pake minus biar miring dari kiri bawah ke kanan atas
                    opacity=0.5,      # Opacity gw tipisin biar ga nutupin candle terlalu parah
                    row=row,
                    col=col
                )

            rendered_count += 1

        self._log_render_complete(rendered_count)

        return fig


    def _extract_rgb_from_rgba(self, rgba_color: str) -> str:
        """
        Extract RGB from rgba color string for solid border.

        Args:
            rgba_color: Color string like 'rgba(255, 165, 0, 0.1)'

        Returns:
            RGB color string like 'rgb(255, 165, 0)'
        """
        if rgba_color.startswith('rgba('):
            parts = rgba_color.replace('rgba(', '').replace(')', '').split(',')
            return f"rgb({parts[0]},{parts[1]},{parts[2]})"
        return rgba_color

    def _build_label_text(
        self,
        session_name: str,
        is_cbdr: bool,
        event: Dict[str, Any]
    ) -> str:
        """
        Build label text for session.

        Args:
            session_name: Session name ('asia', 'london', 'ny', 'sydney')
            is_cbdr: Whether session is CBDR (Central Bank Dealers Range)
            event: Full event dict with metadata

        Returns:
            Label text string
        """
        if is_cbdr:
            cbdr_importance = event.get('cbdr_importance', 'medium')
            return f"CBDR ({cbdr_importance.upper()})"
        else:
            return session_name.upper()
