"""
Data Quality Processor - Handle missing data, outliers, and data integrity issues.
Essential for production-ready data pipelines.
"""

import numpy as np
import pandas as pd

from domain.processor.base_processor import BaseProcessor
from core import ProcessorError


class DataQualityProcessor(BaseProcessor):
    """
    Ensure data quality through:
    - Missing data handling (forward/backward fill, interpolation)
    - Outlier detection and handling
    - Data validation and integrity checks
    
    Example:
        processor = DataQualityProcessor(
            fill_method='ffill',
            handle_outliers=True,
            outlier_method='iqr',
            outlier_threshold=3.0
        )
        df_clean = processor.process(df_raw)
    """
    
    def __init__(
        self,
        fill_method: str = 'ffill',
        fill_limit: int = None,
        handle_outliers: bool = False,
        outlier_method: str = 'iqr',
        outlier_threshold: float = 1.5,
        outlier_columns: list[str] = None,
        drop_duplicates: bool = True,
        validate_ohlc: bool = True,
        track_imputation: bool = True
    ):
        """
        Initialize DataQualityProcessor.

        Args:
            fill_method: Method to fill missing values ('ffill', 'bfill', 'interpolate', 'mean')
            fill_limit: Max number of consecutive NaNs to fill (None = unlimited)
            handle_outliers: Whether to detect and handle outliers
            outlier_method: Outlier detection method ('iqr', 'zscore', 'clip')
            outlier_threshold: Threshold for outlier detection (IQR multiplier or z-score)
            outlier_columns: Columns to check for outliers (None = OHLCV columns)
            drop_duplicates: Remove duplicate rows (based on timestamp)
            validate_ohlc: Validate OHLC integrity (high >= low, etc)
            track_imputation: Add columns tracking which values were imputed (e.g., 'low_imputed')
        """
        # Set attributes before super().__init__() because _validate_config() needs them
        self.fill_method = fill_method
        self.fill_limit = fill_limit
        self.handle_outliers = handle_outliers
        self.outlier_method = outlier_method
        self.outlier_threshold = outlier_threshold
        self.outlier_columns = outlier_columns or ['open', 'high', 'low', 'close', 'volume']
        self.drop_duplicates = drop_duplicates
        self.validate_ohlc = validate_ohlc
        self.track_imputation = track_imputation

        config = {
            'fill_method': fill_method,
            'fill_limit': fill_limit,
            'handle_outliers': handle_outliers,
            'outlier_method': outlier_method,
            'outlier_threshold': outlier_threshold,
            'outlier_columns': outlier_columns,
            'drop_duplicates': drop_duplicates,
            'validate_ohlc': validate_ohlc,
            'track_imputation': track_imputation
        }
        super().__init__(**config)
    
    def _validate_config(self) -> None:
        """Validate configuration parameters."""
        valid_fill_methods = ['ffill', 'bfill', 'interpolate', 'mean']
        if self.fill_method not in valid_fill_methods:
            raise ProcessorError(
                f"Invalid fill_method: {self.fill_method}",
                details={"valid_methods": valid_fill_methods}
            )
        
        valid_outlier_methods = ['iqr', 'zscore', 'clip']
        if self.handle_outliers and self.outlier_method not in valid_outlier_methods:
            raise ProcessorError(
                f"Invalid outlier_method: {self.outlier_method}",
                details={"valid_methods": valid_outlier_methods}
            )
    
    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Clean and validate DataFrame.
        
        Args:
            df: Input DataFrame
            
        Returns:
            Cleaned DataFrame with handled missing values and outliers
        """
        self._log_process_start(df)
        
        df_out = df.copy()
        initial_rows = len(df_out)
        
        # 1. Remove duplicates
        if self.drop_duplicates and 'timestamp' in df_out.columns:
            before_dups = len(df_out)
            df_out = df_out.drop_duplicates(subset=['timestamp'], keep='first')
            removed_dups = before_dups - len(df_out)
            if removed_dups > 0:
                self.logger.warning(
                    "duplicates_removed",
                    count=removed_dups,
                    processor=self.__class__.__name__
                )
        
        # 2. Validate OHLC integrity
        if self.validate_ohlc and all(col in df_out.columns for col in ['open', 'high', 'low', 'close']):
            df_out = self._validate_ohlc_data(df_out)
        
        # 3. Handle missing values and track imputation
        if df_out.isnull().any().any():
            df_out = self._handle_missing_values(df_out)
        
        # 4. Handle outliers
        if self.handle_outliers:
            df_out = self._handle_outliers(df_out)
        
        final_rows = len(df_out)
        rows_removed = initial_rows - final_rows
        
        self._log_process_complete(
            df_out,
            initial_rows=initial_rows,
            final_rows=final_rows,
            rows_removed=rows_removed,
            null_values_before=df.isnull().sum().sum(),
            null_values_after=df_out.isnull().sum().sum()
        )
        
        return df_out
    
    def _handle_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Handle missing values based on fill_method.

        CRITICAL: Never drops rows - preserves time series continuity.
        Tracks which values were imputed via metadata columns.
        """
        # Track which columns have missing values BEFORE filling
        if self.track_imputation:
            for col in df.columns:
                if df[col].isnull().any():
                    # Create imputation flag column
                    imputed_col = f"{col}_imputed"
                    df[imputed_col] = df[col].isnull()

                    # Log imputation count
                    imputed_count = df[imputed_col].sum()
                    self.logger.warning(
                        "missing_values_imputed",
                        column=col,
                        count=imputed_count,
                        method=self.fill_method,
                        processor=self.__class__.__name__
                    )

        # Fill missing values (NEVER drop rows)
        if self.fill_method == 'ffill':
            df = df.ffill(limit=self.fill_limit)
        elif self.fill_method == 'bfill':
            df = df.bfill(limit=self.fill_limit)
        elif self.fill_method == 'interpolate':
            # Only interpolate numeric columns
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            df[numeric_cols] = df[numeric_cols].interpolate(method='linear', limit=self.fill_limit)
        elif self.fill_method == 'mean':
            # Fill with column mean (only numeric columns)
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            for col in numeric_cols:
                if df[col].isnull().any():
                    col_mean = df[col].mean()
                    df[col] = df[col].fillna(col_mean)

        return df
    
    def _validate_ohlc_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Validate OHLC integrity.
        
        Rules:
        - high >= open, close, low
        - low <= open, close, high
        - volume >= 0
        """
        # Check high >= low
        invalid_hl = df['high'] < df['low']
        if invalid_hl.any():
            count = invalid_hl.sum()
            self.logger.warning(
                "invalid_ohlc_detected",
                type="high < low",
                count=count,
                processor=self.__class__.__name__
            )
            # Fix: swap high and low
            df.loc[invalid_hl, ['high', 'low']] = df.loc[invalid_hl, ['low', 'high']].values
        
        # Check high >= open, close
        invalid_h_open = df['high'] < df['open']
        invalid_h_close = df['high'] < df['close']
        
        if invalid_h_open.any() or invalid_h_close.any():
            count = (invalid_h_open | invalid_h_close).sum()
            self.logger.warning(
                "invalid_ohlc_detected",
                type="high < open/close",
                count=count,
                processor=self.__class__.__name__
            )
            # Fix: set high to max(open, close, high)
            df['high'] = df[['open', 'high', 'close']].max(axis=1)
        
        # Check low <= open, close
        invalid_l_open = df['low'] > df['open']
        invalid_l_close = df['low'] > df['close']
        
        if invalid_l_open.any() or invalid_l_close.any():
            count = (invalid_l_open | invalid_l_close).sum()
            self.logger.warning(
                "invalid_ohlc_detected",
                type="low > open/close",
                count=count,
                processor=self.__class__.__name__
            )
            # Fix: set low to min(open, close, low)
            df['low'] = df[['open', 'low', 'close']].min(axis=1)
        
        # Check volume >= 0
        if 'volume' in df.columns:
            negative_volume = df['volume'] < 0
            if negative_volume.any():
                self.logger.warning(
                    "negative_volume_detected",
                    count=negative_volume.sum(),
                    processor=self.__class__.__name__
                )
                df.loc[negative_volume, 'volume'] = 0
        
        return df
    
    def _handle_outliers(self, df: pd.DataFrame) -> pd.DataFrame:
        """Detect and handle outliers."""
        for col in self.outlier_columns:
            if col not in df.columns:
                continue
            
            if self.outlier_method == 'iqr':
                df = self._handle_outliers_iqr(df, col)
            elif self.outlier_method == 'zscore':
                df = self._handle_outliers_zscore(df, col)
            elif self.outlier_method == 'clip':
                df = self._handle_outliers_clip(df, col)
        
        return df
    
    def _handle_outliers_iqr(self, df: pd.DataFrame, column: str) -> pd.DataFrame:
        """Handle outliers using IQR method."""
        Q1 = df[column].quantile(0.25)
        Q3 = df[column].quantile(0.75)
        IQR = Q3 - Q1
        
        lower_bound = Q1 - (self.outlier_threshold * IQR)
        upper_bound = Q3 + (self.outlier_threshold * IQR)
        
        outliers = (df[column] < lower_bound) | (df[column] > upper_bound)
        outlier_count = outliers.sum()
        
        if outlier_count > 0:
            self.logger.warning(
                "outliers_detected_iqr",
                column=column,
                count=outlier_count,
                lower_bound=lower_bound,
                upper_bound=upper_bound
            )
            # Clip to bounds
            df[column] = df[column].clip(lower=lower_bound, upper=upper_bound)
        
        return df
    
    def _handle_outliers_zscore(self, df: pd.DataFrame, column: str) -> pd.DataFrame:
        """Handle outliers using Z-score method."""
        mean = df[column].mean()
        std = df[column].std()
        
        z_scores = np.abs((df[column] - mean) / std)
        outliers = z_scores > self.outlier_threshold
        outlier_count = outliers.sum()
        
        if outlier_count > 0:
            self.logger.warning(
                "outliers_detected_zscore",
                column=column,
                count=outlier_count,
                threshold=self.outlier_threshold
            )
            # Replace outliers with mean
            df.loc[outliers, column] = mean
        
        return df
    
    def _handle_outliers_clip(self, df: pd.DataFrame, column: str) -> pd.DataFrame:
        """Clip outliers to percentile bounds."""
        lower_percentile = df[column].quantile(0.01)
        upper_percentile = df[column].quantile(0.99)
        
        df[column] = df[column].clip(lower=lower_percentile, upper=upper_percentile)
        
        return df
