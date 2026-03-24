"""
Volume Processor - VWAP and volume analysis.
Essential for institutional footprint analysis and confluence validation.
"""

import pandas as pd
import numpy as np

from domain.processor.base_processor import BaseProcessor
from core import ProcessorError


class VolumeProcessor(BaseProcessor):
    """
    Calculate volume-weighted metrics and volume analysis.

    Features:
    - VWAP (Volume Weighted Average Price)
    - Relative volume (vs moving average)
    - Volume trend detection
    - Volume moving averages

    Example:
        processor = VolumeProcessor(
            vwap_period=20,
            volume_ma_period=20
        )
        df = processor.process(df)
    """

    def __init__(
        self,
        vwap_period: int = 20,
        volume_ma_period: int = 20,
        calculate_vwap: bool = True,
        calculate_rel_volume: bool = True,
        calculate_volume_trend: bool = True
    ):
        """
        Initialize VolumeProcessor.

        Args:
            vwap_period: Period for VWAP calculation (default: 20)
            volume_ma_period: Period for volume moving average (default: 20)
            calculate_vwap: Whether to calculate VWAP
            calculate_rel_volume: Whether to calculate relative volume
            calculate_volume_trend: Whether to detect volume trend
        """
        self.vwap_period = vwap_period
        self.volume_ma_period = volume_ma_period
        self.calculate_vwap = calculate_vwap
        self.calculate_rel_volume = calculate_rel_volume
        self.calculate_volume_trend = calculate_volume_trend

        config = {
            'vwap_period': vwap_period,
            'volume_ma_period': volume_ma_period,
            'calculate_vwap': calculate_vwap,
            'calculate_rel_volume': calculate_rel_volume,
            'calculate_volume_trend': calculate_volume_trend
        }
        super().__init__(**config)

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add volume analysis columns to DataFrame.

        Args:
            df: Input DataFrame with OHLCV data

        Returns:
            DataFrame with added columns:
            - 'vwap': Volume Weighted Average Price
            - 'volume_ma': Volume moving average
            - 'rel_volume': Relative volume (current / avg)
            - 'volume_trend': Volume trend ('increasing', 'decreasing', 'neutral')
        """
        self._log_process_start(df, vwap_period=self.vwap_period)

        # Validate required columns
        required = ['high', 'low', 'close', 'volume']
        self._validate_required_columns(df, required)

        df_out = df.copy()
        added_columns = []

        # 1. Calculate VWAP (Volume Weighted Average Price)
        if self.calculate_vwap:
            df_out['vwap'] = self._calculate_vwap(df_out)
            added_columns.append('vwap')

        # 2. Calculate Volume Moving Average
        df_out['volume_ma'] = df_out['volume'].rolling(window=self.volume_ma_period).mean()
        added_columns.append('volume_ma')

        # 3. Calculate Relative Volume
        if self.calculate_rel_volume:
            df_out['rel_volume'] = df_out['volume'] / df_out['volume_ma']
            added_columns.append('rel_volume')

        # 4. Detect Volume Trend
        if self.calculate_volume_trend:
            df_out['volume_trend'] = self._detect_volume_trend(df_out)
            added_columns.append('volume_trend')

        self._log_process_complete(df_out, added_columns=added_columns)

        return df_out

    def _calculate_vwap(self, df: pd.DataFrame) -> pd.Series:
        """
        Calculate VWAP (Volume Weighted Average Price).

        Formula:
        VWAP = Σ(Typical Price × Volume) / Σ(Volume)
        Typical Price = (High + Low + Close) / 3
        """
        # Calculate typical price
        typical_price = (df['high'] + df['low'] + df['close']) / 3

        # Calculate cumulative (price * volume) and cumulative volume
        cumulative_pv = (typical_price * df['volume']).rolling(window=self.vwap_period).sum()
        cumulative_volume = df['volume'].rolling(window=self.vwap_period).sum()

        # VWAP = cumulative (price * volume) / cumulative volume
        vwap = cumulative_pv / cumulative_volume

        return vwap

    def _detect_volume_trend(self, df: pd.DataFrame) -> pd.Series:
        """
        Detect volume trend based on current vs MA.

        Returns:
        - 'increasing': Volume above MA and rising
        - 'decreasing': Volume below MA and falling
        - 'neutral': Otherwise
        """
        volume_trend = []

        for idx in range(len(df)):
            if idx < self.volume_ma_period:
                # Not enough data for trend
                volume_trend.append('neutral')
                continue

            current_vol = df['volume'].iloc[idx]
            vol_ma = df['volume_ma'].iloc[idx]
            prev_vol_ma = df['volume_ma'].iloc[idx - 1] if idx > 0 else vol_ma

            if current_vol > vol_ma and vol_ma > prev_vol_ma:
                volume_trend.append('increasing')
            elif current_vol < vol_ma and vol_ma < prev_vol_ma:
                volume_trend.append('decreasing')
            else:
                volume_trend.append('neutral')

        return pd.Series(volume_trend, index=df.index)
