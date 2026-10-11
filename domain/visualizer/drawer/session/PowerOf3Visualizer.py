import logging
from typing import List, Dict, Any
import plotly.graph_objects as go
import pandas as pd # Butuh buat kalkulasi X-axis tengah

from domain.visualizer.drawer.base_visualizer import BaseVisualizer
from domain.visualizer.components import BoxComponent, LabelComponent
from core.config import ConfigManager


class PowerOf3Visualizer(BaseVisualizer):
    """
    Render distinct boxes for PO3 Accumulation, Manipulation, and Distribution phases.

    Renders three sequential boxes along the timeline:
    - Accumulation: Baseline range box.
    - Manipulation: Deviation range box (anchored to accumulation).
    - Distribution: Expansion range box (anchored to accumulation).
    """

    def __init__(self, config_manager: ConfigManager, **kwargs):
        """
        Initialize PowerOf3Visualizer with config.
        """
        super().__init__(config_manager, **kwargs)

        self.box = BoxComponent(config_manager)
        self.label = LabelComponent(config_manager)

        self.visual_config = self.config.get('PO3_VISUAL', {
            'accumulation': {
                'fillcolor': 'rgba(128, 128, 128, 0.05)', 
                'border_color': 'rgb(128, 128, 128)',
            },
            'manipulation_fake_high': {
                'fillcolor': 'rgba(255, 0, 0, 0.15)',    
                'border_color': 'rgb(255, 0, 0)',
            },
            'manipulation_fake_low': {
                'fillcolor': 'rgba(0, 255, 0, 0.15)',    
                'border_color': 'rgb(0, 255, 0)',
            },
            'distribution_bullish': {
                'fillcolor': 'rgba(0, 200, 0, 0.1)',     
                'border_color': 'rgb(0, 200, 0)',
            },
            'distribution_bearish': {
                'fillcolor': 'rgba(200, 0, 0, 0.1)',     
                'border_color': 'rgb(200, 0, 0)',
            },
            'font_size': 20,
            'textangle': -45,  
            'box_opacity': 0.8, 
            'text_opacity': 0.3, 
        })

    def render(
        self,
        fig: go.Figure,
        events: List[Dict[str, Any]],
        show_labels: bool = True,
        row: int = 1,
        col: int = 1,
        **kwargs
    ) -> go.Figure:
        """
        Render all PO3 events as sequential anchored boxes.
        """
        self._log_render_start(events, show_labels=show_labels)

        rendered_count = 0
        for event in events:
            if not event.get('is_complete'):
                continue

            fig = self._render_accumulation(fig, event, show_labels, row, col)
            fig = self._render_manipulation(fig, event, show_labels, row, col)
            fig = self._render_distribution(fig, event, show_labels, row, col)

            rendered_count += 1

        self._log_render_complete(rendered_count)
        return fig

    # --- PRIVATE RENDERER FUNCTIONS ---

    def _render_accumulation(
        self, fig: go.Figure, event: Dict[str, Any], show_labels: bool, row: int, col: int
    ) -> go.Figure:
        start = event.get('accumulation_start')
        end = event.get('accumulation_end')
        high = event.get('accumulation_high')
        low = event.get('accumulation_low')

        if not all([start, end, high, low]):
            return fig

        conf = self.visual_config['accumulation']

        fig = self.box.draw(
            fig=fig, x0=start, y0=low, x1=end, y1=high,
            fillcolor=conf['fillcolor'], line_color=conf['border_color'],
            line_width=1, opacity=self.visual_config['box_opacity'], layer='below', row=row, col=col
        )

        if show_labels:
            mid_x = start + (end - start) / 2
            mid_y = (high + low) / 2
            fig = self.label.draw(
                fig=fig, x=mid_x, y=mid_y, text='ACC',
                color=conf['border_color'], font_size=self.visual_config['font_size'], font_family='Arial',
                xanchor='center', yanchor='middle', textangle=self.visual_config['textangle'],
                opacity=self.visual_config['text_opacity'], row=row, col=col
            )
        return fig

    def _render_manipulation(
        self, fig: go.Figure, event: Dict[str, Any], show_labels: bool, row: int, col: int
    ) -> go.Figure:
        start = event.get('manipulation_start')
        end = event.get('manipulation_end')
        manip_high = event.get('manipulation_high')
        manip_low = event.get('manipulation_low')
        manip_type = event.get('manipulation_type', 'fake_high')
        
        acc_high = event.get('accumulation_high')
        acc_low = event.get('accumulation_low')

        if not all([start, end, manip_high, manip_low, acc_high, acc_low]):
            return fig

        # LOGICAL FIX: Paksa kotak manipulasi nempel sama dasar/puncak akumulasi
        if 'high' in manip_type:
            y_bottom = acc_high  # Nempel di atap akumulasi
            y_top = manip_high   # Puncak deviasi
            conf_key = "manipulation_fake_high"
        else:
            y_bottom = manip_low # Dasar deviasi
            y_top = acc_low      # Nempel di lantai akumulasi
            conf_key = "manipulation_fake_low"

        conf = self.visual_config.get(conf_key, self.visual_config['manipulation_fake_high'])

        fig = self.box.draw(
            fig=fig, x0=start, y0=y_bottom, x1=end, y1=y_top,
            fillcolor=conf['fillcolor'], line_color=conf['border_color'],
            line_width=1, opacity=self.visual_config['box_opacity'], layer='below', row=row, col=col
        )

        if show_labels:
            mid_x = start + (end - start) / 2
            mid_y = (y_top + y_bottom) / 2
            fig = self.label.draw(
                fig=fig, x=mid_x, y=mid_y, text='MANIP',
                color=conf['border_color'], font_size=self.visual_config['font_size'], font_family='Arial',
                xanchor='center', yanchor='middle', textangle=self.visual_config['textangle'],
                opacity=self.visual_config['text_opacity'], row=row, col=col
            )
        return fig

    def _render_distribution(
        self, fig: go.Figure, event: Dict[str, Any], show_labels: bool, row: int, col: int
    ) -> go.Figure:
        start = event.get('distribution_start')
        end = event.get('distribution_end')
        dist_high = event.get('distribution_high')
        dist_low = event.get('distribution_low')
        dist_direction = event.get('distribution_direction', 'bullish')
        
        acc_high = event.get('accumulation_high')
        acc_low = event.get('accumulation_low')

        if not all([start, end, dist_high, dist_low, acc_high, acc_low]):
            return fig

        # LOGICAL FIX: Distribusi nembus dari level akumulasi ke ujung tren
        if dist_direction == 'bullish':
            y_bottom = acc_low  # Mulai ekspansi dari lantai akumulasi
            y_top = dist_high   # Puncak tren
            conf_key = "distribution_bullish"
        else:
            y_bottom = dist_low # Dasar tren
            y_top = acc_high    # Mulai ekspansi dari atap akumulasi
            conf_key = "distribution_bearish"

        conf = self.visual_config.get(conf_key, self.visual_config['distribution_bullish'])

        fig = self.box.draw(
            fig=fig, x0=start, y0=y_bottom, x1=end, y1=y_top,
            fillcolor=conf['fillcolor'], line_color=conf['border_color'],
            line_width=1, opacity=self.visual_config['box_opacity'], layer='below', row=row, col=col
        )

        if show_labels:
            mid_x = start + (end - start) / 2
            mid_y = (y_top + y_bottom) / 2
            fig = self.label.draw(
                fig=fig, x=mid_x, y=mid_y, text='DIST',
                color=conf['border_color'], font_size=self.visual_config['font_size'], font_family='Arial',
                xanchor='center', yanchor='middle', textangle=self.visual_config['textangle'],
                opacity=self.visual_config['text_opacity'], row=row, col=col
            )
        return fig