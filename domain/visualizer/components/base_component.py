"""
Base Component - Abstract base class for all visualizer components.

All components follow these rules:
- Accept config_manager for default styling from config.json
- Support **kwargs override for strategy-level customization
- Return modified plotly Figure object
- No business logic - pure rendering only
"""

from abc import ABC, abstractmethod
from typing import Any
import plotly.graph_objects as go
from core import ConfigManager


class BaseComponent(ABC):
    """
    Abstract base class for all visualizer components.

    Components are reusable rendering units that:
    - Load default styles from config.json
    - Accept override parameters via kwargs
    - Render a single visual element (box, line, label, etc)
    """

    def __init__(self, config_manager: ConfigManager = None):
        """
        Initialize component with config manager.

        Args:
            config_manager: ConfigManager instance for loading default styles
        """
        self.config_manager = config_manager
        self.config = config_manager.load_config() if config_manager else {}

    def _get_config_value(self, config_key: str, default: Any = None) -> Any:
        """
        Get config value from dot-notation path.

        Args:
            config_key: Dot-notation path (e.g., 'FVG_SETTINGS.bullish.color')
            default: Default value if path not found

        Returns:
            Config value or default
        """
        if not self.config or not config_key:
            return default

        keys = config_key.split('.')
        value = self.config

        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default

        return value if value is not None else default

    def _merge_config(self, config_key: str, **kwargs) -> dict:
        """
        Merge config values with kwargs overrides.

        Args:
            config_key: Dot-notation path to config section
            **kwargs: Override parameters

        Returns:
            Merged configuration dict
        """
        # Load defaults from config
        config_section = self._get_config_value(config_key, {})

        # Merge with kwargs (kwargs takes priority)
        merged = {**config_section, **kwargs}

        return merged

    @abstractmethod
    def draw(self, fig: go.Figure, **kwargs) -> go.Figure:
        """
        Draw component on figure.

        Args:
            fig: Plotly Figure object
            **kwargs: Component-specific parameters

        Returns:
            Modified Figure object
        """
        pass
