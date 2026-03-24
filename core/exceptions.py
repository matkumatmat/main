"""
Custom exception hierarchy for K Quant Trading Engine.
All custom exceptions inherit from QuantEngineError for easy catching.
"""

from typing import Any, Optional


class QuantEngineError(Exception):
    """Base exception for all custom errors in the trading engine."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        """
        Initialize exception with message and optional details.

        Args:
            message: Human-readable error message
            details: Optional dictionary with additional context
        """
        self.message = message
        self.details = details or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        if self.details:
            return f"{self.message} | Details: {self.details}"
        return self.message


# ============================================================================
# CONFIGURATION LAYER EXCEPTIONS
# ============================================================================

class ConfigurationError(QuantEngineError):
    """Raised when configuration loading or validation fails."""
    pass


# ============================================================================
# DATA LAYER EXCEPTIONS
# ============================================================================

class DataLoadError(QuantEngineError):
    """Raised when data loading fails (CSV, database, API, etc)."""
    pass


class DataValidationError(QuantEngineError):
    """Raised when loaded data fails validation checks."""
    pass


class StateManagementError(QuantEngineError):
    """Raised when state persistence/retrieval fails."""
    pass


# ============================================================================
# PROCESSOR LAYER EXCEPTIONS
# ============================================================================

class ProcessorError(QuantEngineError):
    """Base exception for all processor-related errors."""
    pass


class TimeProcessorError(ProcessorError):
    """Raised when time/timezone processing fails."""
    pass


class SessionProcessorError(ProcessorError):
    """Raised when session detection fails."""
    pass


class IndicatorProcessorError(ProcessorError):
    """Raised when indicator calculation fails."""
    pass


# ============================================================================
# ANALYZER LAYER EXCEPTIONS
# ============================================================================

class AnalyzerError(QuantEngineError):
    """Base exception for all analyzer-related errors."""
    pass


class StructureAnalyzerError(AnalyzerError):
    """Raised when market structure analysis fails."""
    pass


class SMCAnalyzerError(AnalyzerError):
    """Raised when SMC (BOS/CHoCH) detection fails."""
    pass


class FVGAnalyzerError(AnalyzerError):
    """Raised when FVG detection fails."""
    pass


class OrderBlockAnalyzerError(AnalyzerError):
    """Raised when Order Block detection fails."""
    pass


class FibonacciAnalyzerError(AnalyzerError):
    """Raised when Fibonacci level calculation fails."""
    pass


class LiquidityAnalyzerError(AnalyzerError):
    """Raised when liquidity sweep detection fails."""
    pass


# ============================================================================
# STRATEGY LAYER EXCEPTIONS
# ============================================================================

class StrategyError(QuantEngineError):
    """Base exception for all strategy-related errors."""
    pass


class SignalGenerationError(StrategyError):
    """Raised when trading signal generation fails."""
    pass


class BacktestError(StrategyError):
    """Raised when backtesting execution fails."""
    pass


# ============================================================================
# VISUALIZER LAYER EXCEPTIONS
# ============================================================================

class VisualizerError(QuantEngineError):
    """Base exception for all visualizer-related errors."""
    pass


class ChartRenderError(VisualizerError):
    """Raised when chart rendering fails."""
    pass


class DocumentGenerationError(VisualizerError):
    """Raised when PDF/Excel/CSV generation fails."""
    pass


# ============================================================================
# API LAYER EXCEPTIONS
# ============================================================================

class APIError(QuantEngineError):
    """Base exception for API-related errors."""
    pass


class ValidationError(APIError):
    """Raised when request validation fails (Pydantic schemas)."""
    pass


class AuthenticationError(APIError):
    """Raised when authentication fails."""
    pass


class RateLimitError(APIError):
    """Raised when rate limit is exceeded."""
    pass
