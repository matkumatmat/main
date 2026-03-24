"""
Time Processor - Handle timezone conversion and timestamp formatting.
"""

import pandas as pd

from domain.processor.base_processor import BaseProcessor
from core import ProcessorError


class TimeProcessor(BaseProcessor):
    """
    Convert UNIX timestamps to timezone-aware datetime and extract date.
    
    Example:
        processor = TimeProcessor(timezone='America/New_York')
        df = processor.process(df)
        # Adds 'ts' (datetime) and 'date' (date) columns
    """
    
    def __init__(
        self,
        timezone: str = 'UTC',
        source_column: str = 'timestamp',
        timestamp_column: str = 'ts',
        date_column: str = 'date'
    ):
        """
        Initialize TimeProcessor.
        
        Args:
            timezone: Target timezone (e.g., 'America/New_York', 'Asia/Tokyo')
            source_column: Source column with UNIX timestamp
            timestamp_column: Target column for formatted timestamp
            date_column: Target column for date only
        """
        config = {
            'timezone': timezone,
            'source_column': source_column,
            'timestamp_column': timestamp_column,
            'date_column': date_column
        }
        super().__init__(**config)
        
        self.timezone = timezone
        self.source_column = source_column
        self.timestamp_column = timestamp_column
        self.date_column = date_column
    
    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add timezone-aware timestamp and date columns.
        
        Args:
            df: Input DataFrame with UNIX timestamp column
            
        Returns:
            DataFrame with added columns:
            - timestamp_column (default: 'ts'): Timezone-aware datetime
            - date_column (default: 'date'): Date only
        """
        self._log_process_start(df, timezone=self.timezone)
        
        # Validate required columns
        self._validate_required_columns(df, [self.source_column])
        
        df_out = df.copy()
        
        # Convert UNIX timestamp to timezone-aware datetime
        df_out[self.timestamp_column] = pd.to_datetime(
            df_out[self.source_column],
            unit='s',
            utc=True
        ).dt.tz_convert(self.timezone)
        
        # Extract date
        df_out[self.date_column] = df_out[self.timestamp_column].dt.date
        
        added_columns = [self.timestamp_column, self.date_column]
        
        self._log_process_complete(df_out, added_columns=added_columns)
        
        return df_out
