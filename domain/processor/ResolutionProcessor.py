"""
Resolution Processor - Multi-Timeframe (MTF) resampling engine.
Resample OHLCV data to different timeframes (1m → 5m, 15m, 1H, 4H, 1D).
"""

import pandas as pd

from domain.processor.base_processor import BaseProcessor
from core import ProcessorError


class ResolutionProcessor(BaseProcessor):
    """
    Resample OHLCV data to different timeframes.
    
    Supports standard timeframes:
    - Minutes: 1m, 3m, 5m, 15m, 30m
    - Hours: 1H, 2H, 4H, 6H, 8H, 12H
    - Days: 1D, 3D
    - Weeks: 1W
    - Months: 1M
    
    Example:
        # Resample 1m data to 5m
        processor = ResolutionProcessor(
            source_timeframe='1m',
            target_timeframe='5m',
            timestamp_column='ts'
        )
        df_5m = processor.process(df_1m)
    """
    
    TIMEFRAME_MAP = {
        '1m': '1min', '3m': '3min', '5m': '5min', '15m': '15min', '30m': '30min',
        '1H': '1h', '2H': '2h', '4H': '4h', '6H': '6h', '8H': '8h', '12H': '12h',
        '1D': '1D', '3D': '3D',
        '1W': '1W',
        '1M': '1ME'
    }
    
    def __init__(
        self,
        target_timeframe: str,
        source_timeframe: str = None,
        timestamp_column: str = 'ts',
        label: str = 'right',
        closed: str = 'right'
    ):
        """
        Initialize ResolutionProcessor.
        
        Args:
            target_timeframe: Target timeframe (e.g., '5m', '1H', '1D')
            source_timeframe: Source timeframe (optional, for validation)
            timestamp_column: Column name containing timestamps
            label: Resampling label ('left' or 'right')
            closed: Which side is closed ('left' or 'right')
        """
        config = {
            'target_timeframe': target_timeframe,
            'source_timeframe': source_timeframe,
            'timestamp_column': timestamp_column,
            'label': label,
            'closed': closed
        }
        super().__init__(**config)
        
        self.target_timeframe = target_timeframe
        self.source_timeframe = source_timeframe
        self.timestamp_column = timestamp_column
        self.label = label
        self.closed = closed
        
        # Convert to pandas frequency
        if target_timeframe not in self.TIMEFRAME_MAP:
            raise ProcessorError(
                f"Unsupported target timeframe: {target_timeframe}",
                details={"supported": list(self.TIMEFRAME_MAP.keys())}
            )
        
        self.freq = self.TIMEFRAME_MAP[target_timeframe]
    
    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Resample DataFrame to target timeframe.
        
        Args:
            df: Input DataFrame with OHLCV data
            
        Returns:
            Resampled DataFrame with aggregated OHLCV
            
        OHLC Aggregation:
        - open: first value in period
        - high: max value in period
        - low: min value in period
        - close: last value in period
        - volume: sum of volume in period
        - Other columns: last value (or custom aggregation)
        """
        self._log_process_start(
            df,
            target_timeframe=self.target_timeframe,
            timestamp_column=self.timestamp_column
        )
        
        # Validate required columns
        required = [self.timestamp_column, 'open', 'high', 'low', 'close']
        self._validate_required_columns(df, required)
        
        # Set timestamp as index
        df_indexed = df.set_index(self.timestamp_column)
        
        # Ensure index is datetime
        if not isinstance(df_indexed.index, pd.DatetimeIndex):
            raise ProcessorError(
                f"Column '{self.timestamp_column}' must be datetime type",
                details={"current_type": str(df_indexed.index.dtype)}
            )
        
        # Define aggregation rules
        agg_rules = {
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
        }
        
        # Add volume if exists
        if 'volume' in df.columns:
            agg_rules['volume'] = 'sum'
        
        # Add other columns with 'last' aggregation
        other_columns = [col for col in df.columns if col not in agg_rules and col != self.timestamp_column]
        for col in other_columns:
            agg_rules[col] = 'last'
        
        # Resample
        df_resampled = df_indexed.resample(
            self.freq,
            label=self.label,
            closed=self.closed
        ).agg(agg_rules)
        
        # Drop rows with NaN (incomplete periods)
        df_resampled = df_resampled.dropna(subset=['open', 'high', 'low', 'close'])
        
        # Reset index to restore timestamp column
        df_resampled = df_resampled.reset_index()
        df_resampled.rename(columns={'index': self.timestamp_column}, inplace=True)
        
        self._log_process_complete(
            df_resampled,
            input_timeframe=self.source_timeframe,
            output_timeframe=self.target_timeframe,
            compression_ratio=f"{len(df)} → {len(df_resampled)}"
        )
        
        return df_resampled
