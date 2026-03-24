"""
Feature Engineering Processor - ATR, volatility, and statistical features.
Essential for volatility-based analysis and candle pattern strength assessment.
"""

import pandas as pd
import numpy as np

from domain.processor.base_processor import BaseProcessor
from core import ProcessorError


class FeatureEngineeringProcessor(BaseProcessor):
    """
    Calculate advanced statistical and volatility features.

    Features:
    - ATR (Average True Range) - volatility measurement
    - Rolling volatility (standard deviation)
    - Price Z-scores (statistical position)
    - Candle body/wick metrics (candle strength)
    - Rolling statistical features

    Example:
        processor = FeatureEngineeringProcessor(
            atr_period=14,
            volatility_period=20
        )
        df = processor.process(df)
    """

    def __init__(
        self,
        atr_period: int = 14,
        volatility_period: int = 20,
        zscore_period: int = 20,
        bb_period: int = 20,
        bb_std_dev: float = 2.0,
        calculate_atr: bool = True,
        calculate_volatility: bool = True,
        calculate_zscore: bool = True,
        calculate_candle_metrics: bool = True,
        calculate_bb: bool = True
    ):
        """
        Initialize FeatureEngineeringProcessor.

        Args:
            atr_period: Period for ATR calculation (default: 14)
            volatility_period: Period for volatility calculation (default: 20)
            zscore_period: Period for Z-score calculation (default: 20)
            bb_period: Period for Bollinger Bands SMA (default: 20)
            bb_std_dev: Standard deviation multiplier for BB (default: 2.0)
            calculate_atr: Whether to calculate ATR
            calculate_volatility: Whether to calculate volatility
            calculate_zscore: Whether to calculate price Z-scores
            calculate_candle_metrics: Whether to calculate candle body/wick metrics
            calculate_bb: Whether to calculate Bollinger Bands
        """
        self.atr_period = atr_period
        self.volatility_period = volatility_period
        self.zscore_period = zscore_period
        self.bb_period = bb_period
        self.bb_std_dev = bb_std_dev
        self.calculate_atr = calculate_atr
        self.calculate_volatility = calculate_volatility
        self.calculate_zscore = calculate_zscore
        self.calculate_candle_metrics = calculate_candle_metrics
        self.calculate_bb = calculate_bb

        config = {
            'atr_period': atr_period,
            'volatility_period': volatility_period,
            'zscore_period': zscore_period,
            'bb_period': bb_period,
            'bb_std_dev': bb_std_dev,
            'calculate_atr': calculate_atr,
            'calculate_volatility': calculate_volatility,
            'calculate_zscore': calculate_zscore,
            'calculate_candle_metrics': calculate_candle_metrics,
            'calculate_bb': calculate_bb
        }
        super().__init__(**config)

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add feature engineering columns to DataFrame.

        Args:
            df: Input DataFrame with OHLCV data

        Returns:
            DataFrame with added columns:
            - 'atr': Average True Range
            - 'atr_pct': ATR as percentage of close price
            - 'volatility': Rolling standard deviation
            - 'rolling_mean': Rolling mean price
            - 'price_zscore': Z-score from rolling mean
            - 'candle_body_pct': Body size as % of total range
            - 'upper_wick_pct': Upper wick as % of total range
            - 'lower_wick_pct': Lower wick as % of total range
            - 'bb_middle': Bollinger Bands middle line (SMA)
            - 'bb_upper': Bollinger Bands upper band
            - 'bb_lower': Bollinger Bands lower band
            - 'bb_width': BB bandwidth (upper - lower)
            - 'bb_pct': Price position in BB (0-100%)
        """
        self._log_process_start(df, atr_period=self.atr_period)

        # Validate required columns
        required = ['open', 'high', 'low', 'close']
        self._validate_required_columns(df, required)

        df_out = df.copy()
        added_columns = []

        # 1. Calculate ATR (Average True Range)
        if self.calculate_atr:
            # True range already calculated by PriceProcessor if exists
            if 'true_range' not in df_out.columns:
                # Calculate true range if not exists
                df_out['true_range'] = self._calculate_true_range(df_out)

            df_out['atr'] = df_out['true_range'].rolling(window=self.atr_period).mean()
            df_out['atr_pct'] = (df_out['atr'] / df_out['close']) * 100
            added_columns.extend(['atr', 'atr_pct'])

        # 2. Calculate Volatility (Rolling Standard Deviation)
        if self.calculate_volatility:
            df_out['volatility'] = df_out['close'].rolling(window=self.volatility_period).std()
            df_out['rolling_mean'] = df_out['close'].rolling(window=self.volatility_period).mean()
            added_columns.extend(['volatility', 'rolling_mean'])

        # 3. Calculate Price Z-Score
        if self.calculate_zscore:
            if 'rolling_mean' not in df_out.columns:
                df_out['rolling_mean'] = df_out['close'].rolling(window=self.zscore_period).mean()
            if 'volatility' not in df_out.columns:
                df_out['volatility'] = df_out['close'].rolling(window=self.zscore_period).std()

            df_out['price_zscore'] = (df_out['close'] - df_out['rolling_mean']) / df_out['volatility']
            added_columns.append('price_zscore')

        # 4. Calculate Candle Body/Wick Metrics
        if self.calculate_candle_metrics:
            df_out = self._calculate_candle_metrics(df_out)
            added_columns.extend(['candle_body_pct', 'upper_wick_pct', 'lower_wick_pct'])

        # 5. Calculate Bollinger Bands
        if self.calculate_bb:
            df_out = self._calculate_bollinger_bands(df_out)
            added_columns.extend(['bb_middle', 'bb_upper', 'bb_lower', 'bb_width', 'bb_pct'])

        self._log_process_complete(df_out, added_columns=added_columns)

        return df_out

    def _calculate_true_range(self, df: pd.DataFrame) -> pd.Series:
        """
        Calculate True Range.

        True Range = max(H-L, |H-Cp|, |L-Cp|)
        where Cp = previous close
        """
        hl = df['high'] - df['low']
        hc = (df['high'] - df['close'].shift(1)).abs()
        lc = (df['low'] - df['close'].shift(1)).abs()

        true_range = pd.concat([hl, hc, lc], axis=1).max(axis=1)

        return true_range

    def _calculate_candle_metrics(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate candle body and wick metrics.

        Metrics:
        - candle_body_pct: Body size as % of total range
        - upper_wick_pct: Upper wick as % of total range
        - lower_wick_pct: Lower wick as % of total range
        """
        # Total candle range
        candle_range = df['high'] - df['low']

        # Avoid division by zero
        candle_range = candle_range.replace(0, np.nan)

        # Candle body
        body_size = (df['close'] - df['open']).abs()
        df['candle_body_pct'] = (body_size / candle_range) * 100

        # Upper wick
        candle_top = df[['open', 'close']].max(axis=1)
        upper_wick = df['high'] - candle_top
        df['upper_wick_pct'] = (upper_wick / candle_range) * 100

        # Lower wick
        candle_bottom = df[['open', 'close']].min(axis=1)
        lower_wick = candle_bottom - df['low']
        df['lower_wick_pct'] = (lower_wick / candle_range) * 100

        return df

    def _calculate_bollinger_bands(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate Bollinger Bands.

        Bollinger Bands = SMA ± (std_dev_multiplier × Standard Deviation)

        Columns added:
        - bb_middle: Simple Moving Average (middle band)
        - bb_upper: Upper band (SMA + n×SD)
        - bb_lower: Lower band (SMA - n×SD)
        - bb_width: Band width (upper - lower)
        - bb_pct: Price position within bands (0-100%)
        """
        # Middle band (SMA)
        df['bb_middle'] = df['close'].rolling(window=self.bb_period).mean()

        # Standard deviation
        bb_std = df['close'].rolling(window=self.bb_period).std()

        # Upper and lower bands
        df['bb_upper'] = df['bb_middle'] + (self.bb_std_dev * bb_std)
        df['bb_lower'] = df['bb_middle'] - (self.bb_std_dev * bb_std)

        # Band width
        df['bb_width'] = df['bb_upper'] - df['bb_lower']

        # Price position within bands (0% = lower band, 100% = upper band)
        df['bb_pct'] = ((df['close'] - df['bb_lower']) / df['bb_width']) * 100

        # Replace inf/nan in bb_pct (when bb_width = 0)
        df['bb_pct'] = df['bb_pct'].replace([np.inf, -np.inf], np.nan)

        return df
