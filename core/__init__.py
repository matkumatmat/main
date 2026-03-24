"""
Core module for K Quant Trading Engine.
Provides centralized configuration, logging, and exception handling.
"""

from core.config import ConfigManager, get_config_manager
from core.exceptions import (
    AnalyzerError,
    APIError,
    AuthenticationError,
    BacktestError,
    ChartRenderError,
    ConfigurationError,
    DataLoadError,
    DataValidationError,
    DocumentGenerationError,
    FibonacciAnalyzerError,
    FVGAnalyzerError,
    IndicatorProcessorError,
    LiquidityAnalyzerError,
    OrderBlockAnalyzerError,
    ProcessorError,
    QuantEngineError,
    RateLimitError,
    SessionProcessorError,
    SignalGenerationError,
    SMCAnalyzerError,
    StateManagementError,
    StrategyError,
    StructureAnalyzerError,
    TimeProcessorError,
    ValidationError,
    VisualizerError,
)
from core.logger import configure_logging, get_logger

__all__ = [
    # Configuration
    "ConfigManager",
    "get_config_manager",
    # Logging
    "get_logger",
    "configure_logging",
    # Base Exceptions
    "QuantEngineError",
    # Configuration Exceptions
    "ConfigurationError",
    # Data Exceptions
    "DataLoadError",
    "DataValidationError",
    "StateManagementError",
    # Processor Exceptions
    "ProcessorError",
    "TimeProcessorError",
    "SessionProcessorError",
    "IndicatorProcessorError",
    # Analyzer Exceptions
    "AnalyzerError",
    "StructureAnalyzerError",
    "SMCAnalyzerError",
    "FVGAnalyzerError",
    "OrderBlockAnalyzerError",
    "FibonacciAnalyzerError",
    "LiquidityAnalyzerError",
    # Strategy Exceptions
    "StrategyError",
    "SignalGenerationError",
    "BacktestError",
    # Visualizer Exceptions
    "VisualizerError",
    "ChartRenderError",
    "DocumentGenerationError",
    # API Exceptions
    "APIError",
    "ValidationError",
    "AuthenticationError",
    "RateLimitError",
]
