"""
Base Processor - Abstract base class for all data processors.
Processors add columns to DataFrame (passive transformations only).
"""

from abc import ABC, abstractmethod
from typing import Any, Optional

import pandas as pd

from core import ProcessorError, get_logger

logger = get_logger(__name__)


class BaseProcessor(ABC):
    """
    Abstract base class for all processors.
    
    Processors are responsible for PASSIVE data enrichment:
    - Add new columns to DataFrame
    - Transform existing data
    - NO pattern detection
    - NO trading decisions
    
    Design Principles:
    - ✅ ADD columns only
    - ❌ NEVER remove/modify existing columns (except DataQualityProcessor)
    - ✅ Return modified DataFrame
    - ✅ Use structured logging
    - ✅ Raise ProcessorError on failure
    """
    
    def __init__(self, **config):
        """
        Initialize processor with configuration.

        Args:
            **config: Processor-specific configuration parameters
        """
        self.config = config
        self.logger = logger  # Make logger available as instance variable
        self._validate_config()
        logger.debug(
            "processor_initialized",
            processor=self.__class__.__name__,
            config=config
        )
    
    def _validate_config(self) -> None:
        """
        Validate processor configuration.
        Override in subclass if config validation needed.
        
        Raises:
            ProcessorError: If configuration is invalid
        """
        pass
    
    @abstractmethod
    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Process DataFrame and return enriched version.
        
        Args:
            df: Input DataFrame
            
        Returns:
            DataFrame with added columns
            
        Raises:
            ProcessorError: If processing fails
            
        Example:
            processor = TimeProcessor(timezone='UTC')
            df_enriched = processor.process(df)
        """
        pass
    
    def _validate_required_columns(
        self,
        df: pd.DataFrame,
        required_columns: list[str]
    ) -> None:
        """
        Validate that DataFrame has required columns.
        
        Args:
            df: DataFrame to validate
            required_columns: List of required column names
            
        Raises:
            ProcessorError: If required columns are missing
        """
        missing = [col for col in required_columns if col not in df.columns]
        
        if missing:
            raise ProcessorError(
                f"{self.__class__.__name__}: Missing required columns",
                details={
                    "missing_columns": missing,
                    "available_columns": list(df.columns),
                    "processor": self.__class__.__name__
                }
            )
    
    def _log_process_start(self, df: pd.DataFrame, **kwargs) -> None:
        """Log process start with DataFrame info."""
        logger.info(
            "process_started",
            processor=self.__class__.__name__,
            input_rows=len(df),
            input_columns=len(df.columns),
            **kwargs
        )
    
    def _log_process_complete(
        self,
        df_output: pd.DataFrame,
        added_columns: Optional[list[str]] = None,
        **kwargs
    ) -> None:
        """Log process completion."""
        logger.info(
            "process_completed",
            processor=self.__class__.__name__,
            output_rows=len(df_output),
            output_columns=len(df_output.columns),
            added_columns=added_columns or [],
            **kwargs
        )
