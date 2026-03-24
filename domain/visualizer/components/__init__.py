"""
Visualizer Components - Reusable Plotly rendering components.

All components follow these rules:
- Accept config_manager for default styling from config.json
- Support **kwargs override for strategy-level customization
- Return modified plotly Figure object
- No business logic - pure rendering only

Available Components:
- BoxComponent: Rectangular zones (FVG, OB, Session ranges)
- LineComponent: Horizontal/diagonal lines (Fib, S/R, Trendlines)
- LabelComponent: Text annotations (labels for all patterns)
- MarkerComponent: Symbols/markers (liquidity sweeps, arrows)
- VolumeBarComponent: Volume bars with conditional coloring
"""

from domain.visualizer.components.base_component import BaseComponent
from domain.visualizer.components.box import BoxComponent
from domain.visualizer.components.line import LineComponent
from domain.visualizer.components.label import LabelComponent
from domain.visualizer.components.marker import MarkerComponent
from domain.visualizer.components.volume import VolumeBarComponent

__all__ = [
    'BaseComponent',
    'BoxComponent',
    'LineComponent',
    'LabelComponent',
    'MarkerComponent',
    'VolumeBarComponent',
]
