"""
VWAP Visualizer - Render VWAP-based patterns and signals.

Renders:
- Band touches with markers
- VWAP crosses with arrows
- Bounces with annotations
- Rejections with warning symbols
- Overextension zones
"""

import plotly.graph_objects as go
from typing import List, Dict, Any

from domain.visualizer.drawer.base_visualizer import BaseVisualizer


class VWAPVisualizer(BaseVisualizer):
    """
    Render VWAP pattern events on chart.

    Event Types:
    - vwap_upper_1_touch, vwap_upper_2_touch
    - vwap_lower_1_touch, vwap_lower_2_touch
    - vwap_cross_bullish, vwap_cross_bearish
    - vwap_bounce_bullish, vwap_bounce_bearish
    - vwap_rejection_bullish, vwap_rejection_bearish
    - vwap_overextension_bullish, vwap_overextension_bearish
    """

    def __init__(self, config_manager):
        """
        Initialize VWAPVisualizer with config.

        Args:
            config_manager: ConfigManager instance for visualization settings
        """
        super().__init__(config_manager)

        # Load VWAP-specific config (if exists in config.json)
        self.vwap_config = self.config.get('VWAP_SETTINGS', {
            'band_touch_marker': {
                'upper_1': {'symbol': 'triangle-down', 'color': 'rgba(255, 100, 100, 0.8)', 'size': 10},
                'upper_2': {'symbol': 'triangle-down', 'color': 'rgba(255, 0, 0, 1.0)', 'size': 12},
                'lower_1': {'symbol': 'triangle-up', 'color': 'rgba(100, 255, 100, 0.8)', 'size': 10},
                'lower_2': {'symbol': 'triangle-up', 'color': 'rgba(0, 255, 0, 1.0)', 'size': 12}
            },
            'cross_marker': {
                'bullish': {'symbol': 'arrow-up', 'color': 'rgba(0, 200, 0, 0.9)', 'size': 14},
                'bearish': {'symbol': 'arrow-down', 'color': 'rgba(200, 0, 0, 0.9)', 'size': 14}
            },
            'bounce_marker': {
                'bullish': {'symbol': 'circle', 'color': 'rgba(0, 255, 0, 0.6)', 'size': 12},
                'bearish': {'symbol': 'circle', 'color': 'rgba(255, 0, 0, 0.6)', 'size': 12}
            },
            'rejection_marker': {
                'bullish': {'symbol': 'x', 'color': 'rgba(0, 150, 255, 0.8)', 'size': 14},
                'bearish': {'symbol': 'x', 'color': 'rgba(255, 150, 0, 0.8)', 'size': 14}
            },
            'overextension_marker': {
                'bullish': {'symbol': 'diamond', 'color': 'rgba(0, 255, 200, 0.7)', 'size': 10},
                'bearish': {'symbol': 'diamond', 'color': 'rgba(255, 200, 0, 0.7)', 'size': 10}
            },
            'show_labels': True,
            'label_font_size': 10
        })

    def render(self, fig: go.Figure, events: List[Dict[str, Any]], row: int = 1, col: int = 1) -> go.Figure:
        """
        Render VWAP pattern events on chart.

        Args:
            fig: Plotly Figure to add markers to
            events: List of VWAP pattern events from VWAPAnalyzer
            row: Subplot row (default: 1)
            col: Subplot column (default: 1)

        Returns:
            Modified Plotly Figure
        """
        self._log_render_start(events)

        if not events:
            self._log_render_complete([])
            return fig

        # Group events by type for efficient rendering
        band_touches = [e for e in events if 'touch' in e['type']]
        crosses = [e for e in events if 'cross' in e['type']]
        bounces = [e for e in events if 'bounce' in e['type']]
        rejections = [e for e in events if 'rejection' in e['type']]
        overextensions = [e for e in events if 'overextension' in e['type']]

        # Render each pattern type
        if band_touches:
            self._render_band_touches(fig, band_touches, row, col)

        if crosses:
            self._render_crosses(fig, crosses, row, col)

        if bounces:
            self._render_bounces(fig, bounces, row, col)

        if rejections:
            self._render_rejections(fig, rejections, row, col)

        if overextensions:
            self._render_overextensions(fig, overextensions, row, col)

        self._log_render_complete(events)
        return fig

    def _render_band_touches(self, fig: go.Figure, events: List[Dict[str, Any]], row: int, col: int):
        """Render band touch markers."""
        for event in events:
            band = event['band']
            marker_config = self.vwap_config['band_touch_marker'].get(band, {})

            fig.add_trace(go.Scatter(
                x=[event['ts']],
                y=[event['price']],
                mode='markers',
                marker=dict(
                    symbol=marker_config.get('symbol', 'circle'),
                    color=marker_config.get('color', 'yellow'),
                    size=marker_config.get('size', 10),
                    line=dict(width=1, color='white')
                ),
                name=f"VWAP {band.replace('_', ' ').title()}",
                showlegend=False,
                hovertemplate=f"<b>{event['type']}</b><br>Price: %{{y:.2f}}<br>Time: %{{x}}<extra></extra>"
            ), row=row, col=col)

    def _render_crosses(self, fig: go.Figure, events: List[Dict[str, Any]], row: int, col: int):
        """Render VWAP cross arrows."""
        for event in events:
            direction = event['direction']
            marker_config = self.vwap_config['cross_marker'][direction]

            fig.add_trace(go.Scatter(
                x=[event['ts']],
                y=[event['price']],
                mode='markers+text',
                marker=dict(
                    symbol=marker_config['symbol'],
                    color=marker_config['color'],
                    size=marker_config['size'],
                    line=dict(width=1, color='white')
                ),
                text='X',
                textposition='middle center',
                textfont=dict(size=10, color='white', family='Arial Black'),
                name=f"VWAP Cross {direction.title()}",
                showlegend=False,
                hovertemplate=f"<b>VWAP Cross {direction.title()}</b><br>Price: %{{y:.2f}}<br>Time: %{{x}}<extra></extra>"
            ), row=row, col=col)

    def _render_bounces(self, fig: go.Figure, events: List[Dict[str, Any]], row: int, col: int):
        """Render VWAP bounce markers."""
        for event in events:
            direction = event['direction']
            marker_config = self.vwap_config['bounce_marker'][direction]

            fig.add_trace(go.Scatter(
                x=[event['ts']],
                y=[event['price']],
                mode='markers',
                marker=dict(
                    symbol=marker_config['symbol'],
                    color=marker_config['color'],
                    size=marker_config['size'],
                    line=dict(width=2, color='white')
                ),
                name=f"VWAP Bounce ({event['pattern'].title()})",
                showlegend=False,
                hovertemplate=f"<b>VWAP Bounce</b><br>{event['pattern'].title()}<br>Price: %{{y:.2f}}<br>Time: %{{x}}<extra></extra>"
            ), row=row, col=col)

    def _render_rejections(self, fig: go.Figure, events: List[Dict[str, Any]], row: int, col: int):
        """Render VWAP rejection warnings."""
        for event in events:
            direction = event['direction']
            marker_config = self.vwap_config['rejection_marker'][direction]

            fig.add_trace(go.Scatter(
                x=[event['ts']],
                y=[event['price']],
                mode='markers+text',
                marker=dict(
                    symbol=marker_config['symbol'],
                    color=marker_config['color'],
                    size=marker_config['size'],
                    line=dict(width=2, color='white')
                ),
                text='!',
                textposition='middle center',
                textfont=dict(size=12, color='white', family='Arial Black'),
                name=f"VWAP Rejection ({event['pattern'].replace('_', ' ').title()})",
                showlegend=False,
                hovertemplate=f"<b>VWAP Rejection</b><br>{event['pattern'].replace('_', ' ').title()}<br>Price: %{{y:.2f}}<br>Time: %{{x}}<extra></extra>"
            ), row=row, col=col)

    def _render_overextensions(self, fig: go.Figure, events: List[Dict[str, Any]], row: int, col: int):
        """Render overextension warnings."""
        for event in events:
            direction = event['direction']
            marker_config = self.vwap_config['overextension_marker'][direction]

            fig.add_trace(go.Scatter(
                x=[event['ts']],
                y=[event['price']],
                mode='markers',
                marker=dict(
                    symbol=marker_config['symbol'],
                    color=marker_config['color'],
                    size=marker_config['size'],
                    line=dict(width=1, color='white')
                ),
                name=f"Overextension ({event['pattern'].replace('_', ' ').title()})",
                showlegend=False,
                hovertemplate=f"<b>Overextension</b><br>{event['pattern'].replace('_', ' ').title()}<br>Price: %{{y:.2f}}<br>Distance: {event['distance_stddev']:.2f}σ<br>Time: %{{x}}<extra></extra>"
            ), row=row, col=col)
