"""
Power of 3 Visualizer - Render PO3 phases (Accumulation, Manipulation, Distribution).

Renders ICT Power of 3 pattern phases as 3 separate boxes with diagonal labels.
"""

from typing import List, Dict, Any, Optional
import plotly.graph_objects as go

from domain.visualizer.drawer.base_visualizer import BaseVisualizer
from domain.visualizer.components import BoxComponent, LabelComponent
from core.config import ConfigManager


class PowerOf3Visualizer(BaseVisualizer):
    """
    Render Power of 3 pattern phases.

    Visualizes PO3 (Accumulation, Manipulation, Distribution) pattern from
    PowerOf3Analyzer events. Each phase is a BOX with DIAGONAL label:
    - Accumulation: Gold box with "ACCUMULATION" label
    - Manipulation: Red/Green box with "MANIPULATION" label
    - Distribution: Green/Red box with "DISTRIBUTION" label
    """

    def __init__(self, config_manager: ConfigManager, **kwargs):
        """
        Initialize PowerOf3Visualizer.

        Args:
            config_manager: ConfigManager instance
            **kwargs: Optional parameters
        """
        super().__init__(config_manager, **kwargs)

        # Initialize components
        self.box = BoxComponent(config_manager)
        self.label = LabelComponent(config_manager)

        # Colors for PO3 phases
        self.colors = {
            'accumulation': 'rgba(255, 215, 0, 0.15)',
            'accumulation_border': 'rgb(255, 215, 0)',
            'manipulation_high': 'rgba(255, 50, 50, 0.15)',
            'manipulation_high_border': 'rgb(255, 50, 50)',
            'manipulation_low': 'rgba(50, 255, 50, 0.15)',
            'manipulation_low_border': 'rgb(50, 255, 50)',
            'distribution_bullish': 'rgba(0, 200, 83, 0.15)',
            'distribution_bullish_border': 'rgb(0, 200, 83)',
            'distribution_bearish': 'rgba(255, 23, 68, 0.15)',
            'distribution_bearish_border': 'rgb(255, 23, 68)'
        }

    def render(
        self,
        fig: go.Figure,
        events: List[Dict[str, Any]],
        show_accumulation: bool = True,
        show_manipulation: bool = True,
        show_distribution: bool = True,
        show_labels: bool = True,
        complete_only: bool = False,
        row: int = 1,
        col: int = 1,
        **kwargs
    ) -> go.Figure:
        """
        Render PO3 patterns on figure.

        Args:
            fig: Plotly Figure object
            events: PO3 events from PowerOf3Analyzer
            show_accumulation: Show accumulation phase boxes (default: True)
            show_manipulation: Show manipulation boxes (default: True)
            show_distribution: Show distribution phase boxes (default: True)
            show_labels: Show phase labels (default: True)
            complete_only: Only render complete patterns (default: False)
            row: Subplot row (default: 1)
            col: Subplot col (default: 1)
            **kwargs: Additional override parameters

        Returns:
            Modified Figure object with PO3 patterns rendered
        """
        self._log_render_start(
            events,
            show_accumulation=show_accumulation,
            show_manipulation=show_manipulation,
            show_distribution=show_distribution,
            complete_only=complete_only
        )

        rendered_count = 0

        for event in events:
            # Filter incomplete patterns if requested
            if complete_only and not event.get('is_complete', False):
                continue

            # Render accumulation phase
            if show_accumulation:
                self._render_accumulation(fig, event, show_labels, row, col)

            # Render manipulation phase
            if show_manipulation and event.get('manipulation_start'):
                self._render_manipulation(fig, event, show_labels, row, col)

            # Render distribution phase
            if show_distribution and event.get('distribution_start'):
                self._render_distribution(fig, event, show_labels, row, col)

            rendered_count += 1

        self._log_render_complete(rendered_count)

        return fig

    def _render_accumulation(
        self,
        fig: go.Figure,
        event: Dict[str, Any],
        show_labels: bool,
        row: int,
        col: int
    ) -> None:
        """Render accumulation phase box with DIAGONAL label."""
        acc_start = event.get('accumulation_start')
        acc_end = event.get('accumulation_end')
        acc_high = event.get('accumulation_high')
        acc_low = event.get('accumulation_low')

        if not all([acc_start, acc_end, acc_high, acc_low]):
            return

        # Draw accumulation box
        fig = self.box.draw(
            fig=fig,
            x0=acc_start,
            y0=acc_low,
            x1=acc_end,
            y1=acc_high,
            fillcolor=self.colors['accumulation'],
            line_color=self.colors['accumulation_border'],
            line_width=2,
            opacity=0.3,
            layer='below',
            row=row,
            col=col
        )

        # Add DIAGONAL label - FULL TEXT
        if show_labels:
            fig = self.label.draw(
                fig=fig,
                x=acc_start,
                y=acc_high,
                text='ACCUMULATION',
                color=self.colors['accumulation_border'],
                font_size=9,
                font_family='Arial',
                xanchor='left',
                yanchor='bottom',
                textangle=-45,
                opacity=0.9,
                row=row,
                col=col
            )

    def _render_manipulation(
        self,
        fig: go.Figure,
        event: Dict[str, Any],
        show_labels: bool,
        row: int,
        col: int
    ) -> None:
        """Render manipulation phase box with DIAGONAL label."""
        manip_start = event.get('manipulation_start')
        manip_end = event.get('manipulation_end')
        manip_high = event.get('manipulation_high')
        manip_low = event.get('manipulation_low')
        manip_type = event.get('manipulation_type', 'fake_high')

        if not all([manip_start, manip_end, manip_high, manip_low]):
            return

        # Determine color based on manipulation type
        if 'high' in manip_type:
            fillcolor = self.colors['manipulation_high']
            line_color = self.colors['manipulation_high_border']
        else:
            fillcolor = self.colors['manipulation_low']
            line_color = self.colors['manipulation_low_border']

        # Draw manipulation box
        fig = self.box.draw(
            fig=fig,
            x0=manip_start,
            y0=manip_low,
            x1=manip_end,
            y1=manip_high,
            fillcolor=fillcolor,
            line_color=line_color,
            line_width=2,
            opacity=0.3,
            layer='below',
            row=row,
            col=col
        )

        # Add DIAGONAL label - FULL TEXT
        if show_labels:
            fig = self.label.draw(
                fig=fig,
                x=manip_start,
                y=manip_high,
                text='MANIPULATION',
                color=line_color,
                font_size=9,
                font_family='Arial',
                xanchor='left',
                yanchor='bottom',
                textangle=-45,
                opacity=0.9,
                row=row,
                col=col
            )

    def _render_distribution(
        self,
        fig: go.Figure,
        event: Dict[str, Any],
        show_labels: bool,
        row: int,
        col: int
    ) -> None:
        """Render distribution phase box with DIAGONAL label."""
        dist_start = event.get('distribution_start')
        dist_end = event.get('distribution_end')
        dist_high = event.get('distribution_high')
        dist_low = event.get('distribution_low')
        dist_direction = event.get('distribution_direction', 'bullish')

        if not all([dist_start, dist_end, dist_high, dist_low]):
            return

        if dist_direction == 'bullish':
            fillcolor = self.colors['distribution_bullish']
            line_color = self.colors['distribution_bullish_border']
        else:
            fillcolor = self.colors['distribution_bearish']
            line_color = self.colors['distribution_bearish_border']

        # Draw distribution box
        fig = self.box.draw(
            fig=fig,
            x0=dist_start,
            y0=dist_low,
            x1=dist_end,
            y1=dist_high,
            fillcolor=fillcolor,
            line_color=line_color,
            line_width=2,
            opacity=0.3,
            layer='below',
            row=row,
            col=col
        )

        # Add DIAGONAL label - FULL TEXT
        if show_labels:
            fig = self.label.draw(
                fig=fig,
                x=dist_start,
                y=dist_high,
                text='DISTRIBUTION',
                color=line_color,
                font_size=9,
                font_family='Arial',
                xanchor='left',
                yanchor='bottom',
                textangle=-45,
                opacity=0.9,
                row=row,
                col=col
            )
