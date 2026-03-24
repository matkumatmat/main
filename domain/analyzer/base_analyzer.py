"""
Base Analyzer - Abstract base class for all analyzers.

All analyzers follow these rules:
- Detect patterns and return list of events
- Calculate indicators INTERNALLY (not added to DataFrame)
- NEVER make trading decisions (Buy/Sell/Hold)
- Output coordinates for visualizers to render
- Use structured logging for all operations
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
import pandas as pd
from core import get_logger


class BaseAnalyzer(ABC):
    """
    Abstract base class for all analyzers.

    Analyzers are pattern detection modules that:
    - Analyze processed DataFrame from processors
    - Detect specific patterns (FVG, OB, Structure, Liquidity, etc)
    - Return list of events with coordinates
    - Calculate indicators internally (not stored in DataFrame)
    - Are modular and independently usable by strategies
    """

    def __init__(self, **config):
        """
        Initialize analyzer with configuration.

        Args:
            **config: Analyzer-specific configuration parameters
        """
        self.config = config
        self.logger = get_logger(self.__class__.__name__)

    @abstractmethod
    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Analyze DataFrame and detect patterns.

        Args:
            df: Processed DataFrame from processor pipeline

        Returns:
            List of event dictionaries with coordinates and metadata.
            Each event must include coordinates for visualization:
            - For boxes: start_ts, end_ts, top, bottom
            - For lines: x0, y0, x1, y1 (or just y for horizontal)
            - For points: ts, price
            - Plus metadata: type, status flags, etc.

        Example outputs:
            FVG: [{'type': 'bullish', 'start_ts': ..., 'end_ts': ..., 'top': ..., 'bottom': ...}]
            BOS: [{'type': 'bullish_bos', 'ts': ..., 'price': ..., 'previous_high': ...}]
            ITL: [{'type': 'itl', 'x0': ..., 'y0': ..., 'x1': ..., 'y1': ...}]
        """
        pass

    def _validate_required_columns(self, df: pd.DataFrame, required: List[str]) -> None:
        """
        Validate that required columns exist in DataFrame.

        Args:
            df: DataFrame to validate
            required: List of required column names

        Raises:
            ValueError: If any required columns are missing
        """
        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(
                f"{self.__class__.__name__} requires columns: {missing}. "
                f"Available: {list(df.columns)}"
            )

    def _log_analysis_start(self, df: pd.DataFrame, **kwargs) -> None:
        """
        Log start of analysis.

        Args:
            df: DataFrame being analyzed
            **kwargs: Additional context to log
        """
        self.logger.info(
            "analysis_start",
            analyzer=self.__class__.__name__,
            rows=len(df),
            columns=len(df.columns),
            **kwargs
        )

    def _log_analysis_complete(self, events: List[Dict[str, Any]], **kwargs) -> None:
        """
        Log completion of analysis.

        Args:
            events: List of detected events
            **kwargs: Additional context to log
        """
        self.logger.info(
            "analysis_complete",
            analyzer=self.__class__.__name__,
            events_detected=len(events),
            **kwargs
        )

    def _log_warning(self, message: str, **kwargs) -> None:
        """
        Log warning message.

        Args:
            message: Warning message
            **kwargs: Additional context
        """
        self.logger.warning(
            message,
            analyzer=self.__class__.__name__,
            **kwargs
        )
