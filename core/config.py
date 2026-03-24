"""
Configuration management for K Quant Trading Engine.
Loads and validates configuration from JSON file.
"""

import json
from pathlib import Path
from typing import Any

from core.exceptions import ConfigurationError
from core.logger import get_logger

logger = get_logger(__name__)


class ConfigManager:
    """Manages application configuration loaded from JSON file."""

    def __init__(self, config_path: str = "core/config.json"):
        """
        Initialize ConfigManager.

        Args:
            config_path: Path to JSON configuration file (relative to project root)

        Raises:
            ConfigurationError: If config file not found or invalid
        """
        self.config_path = Path(config_path)
        self.config: dict[str, Any] = {}

    def load_config(self) -> dict[str, Any]:
        """
        Load and validate configuration from JSON file.

        Returns:
            Dictionary containing all configuration settings

        Raises:
            ConfigurationError: If file not found, invalid JSON, or missing required keys
        """
        try:
            if not self.config_path.exists():
                raise ConfigurationError(
                    f"Config file not found: {self.config_path}",
                    details={"path": str(self.config_path.absolute())}
                )

            with open(self.config_path, 'r', encoding='utf-8') as file:
                self.config = json.load(file)

            # Validate required top-level keys
            self._validate_config()

            logger.info(
                "config_loaded",
                config_path=str(self.config_path),
                keys_count=len(self.config)
            )
            return self.config

        except FileNotFoundError as e:
            raise ConfigurationError(
                f"Config file not found: {self.config_path}",
                details={"error": str(e)}
            ) from e

        except json.JSONDecodeError as e:
            raise ConfigurationError(
                f"Invalid JSON in config file: {self.config_path}",
                details={"line": e.lineno, "column": e.colno, "error": e.msg}
            ) from e

        except Exception as e:
            raise ConfigurationError(
                f"Failed to load config: {self.config_path}",
                details={"error": str(e)}
            ) from e

    def _validate_config(self) -> None:
        """
        Validate configuration structure.

        Raises:
            ConfigurationError: If required keys are missing
        """
        required_keys = [
            "DATA_PATH",
            "TIMEZONE",
            "SESSIONS",
            "FIBONACCI_LEVELS",
            "CHART_SETTINGS",
        ]

        missing_keys = [key for key in required_keys if key not in self.config]

        if missing_keys:
            raise ConfigurationError(
                "Missing required configuration keys",
                details={"missing_keys": missing_keys}
            )

        # Validate DATA_PATH exists (relative or absolute)
        data_path = Path(self.config["DATA_PATH"])
        if not data_path.is_absolute():
            # If relative, check from project root
            data_path = Path.cwd() / data_path

        if not data_path.exists():
            logger.warning(
                "data_path_not_found",
                configured_path=self.config["DATA_PATH"],
                absolute_path=str(data_path)
            )

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value by key.

        Args:
            key: Configuration key (supports dot notation for nested keys)
            default: Default value if key not found

        Returns:
            Configuration value or default

        Example:
            config.get("SESSIONS.ny.start")
            config.get("CHART_SETTINGS.height", 700)
        """
        if not self.config:
            logger.warning("config_not_loaded", key=key)
            return default

        # Support dot notation for nested keys
        keys = key.split('.')
        value = self.config

        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default

        return value

    def reload(self) -> dict[str, Any]:
        """
        Reload configuration from file.

        Returns:
            Reloaded configuration dictionary
        """
        logger.info("config_reload_requested", config_path=str(self.config_path))
        return self.load_config()


# Global singleton instance
_config_manager: ConfigManager | None = None


def get_config_manager(config_path: str = "core/config.json") -> ConfigManager:
    """
    Get global ConfigManager singleton instance.

    Args:
        config_path: Path to config file (only used on first call)

    Returns:
        ConfigManager instance
    """
    global _config_manager

    if _config_manager is None:
        _config_manager = ConfigManager(config_path)
        _config_manager.load_config()

    return _config_manager
