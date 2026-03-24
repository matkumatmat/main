"""
Base Visualizer - Abstract base class for all visualizers.

All visualizers follow these rules:
- Accept analyzer events and render on chart
- Use component layer (BoxComponent, LabelComponent, etc)
- Get styling from config.json via ConfigManager
- Support filtering and customization via parameters
- Return modified Plotly Figure object
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
import plotly.graph_objects as go
from core import get_logger
from core.config import ConfigManager


class BaseVisualizer(ABC):
    """
    Abstract base class for all visualizers.

    Visualizers are rendering modules that:
    - Take events from analyzers
    - Render patterns on Plotly charts
    - Use reusable components (Box, Line, Label, Marker)
    - Get styling from config.json
    - Support filtering and customization
    """

    def __init__(self, config_manager: ConfigManager, **kwargs):
        """
        Initialize visualizer with config manager.

        Args:
            config_manager: ConfigManager instance for accessing config.json
            **kwargs: Visualizer-specific parameters
        """
        self.config_manager = config_manager
        self.config = config_manager.load_config()
        self.kwargs = kwargs
        self.logger = get_logger(self.__class__.__name__)

    @abstractmethod
    def render(
        self,
        fig: go.Figure,
        events: List[Dict[str, Any]],
        **kwargs
    ) -> go.Figure:
        """
        Render analyzer events on figure.

        Args:
            fig: Plotly Figure object to modify
            events: List of events from analyzer
            **kwargs: Override parameters (filters, styling, etc)

        Returns:
            Modified Figure object with rendered patterns
        """
        pass

    def _log_render_start(self, events: List[Dict[str, Any]], **filters) -> None:
        """Log render operation start."""
        self.logger.info(
            "render_start",
            visualizer=self.__class__.__name__,
            total_events=len(events),
            filters=filters
        )

    def _log_render_complete(self, rendered_count: int) -> None:
        """Log render operation complete."""
        self.logger.info(
            "render_complete",
            visualizer=self.__class__.__name__,
            rendered_count=rendered_count
        )
