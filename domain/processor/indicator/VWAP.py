"""
VWAP Processor - Volume-Weighted Average Price indicator with standard deviation bands.

VWAP = Cumulative(Price × Volume) / Cumulative(Volume)
Standard calculation: Uses typical price (HLC/3)

VWAP Bands: VWAP ± N × StdDev (where StdDev is volume-weighted)

Use cases:
- Intraday support/resistance levels
- Institutional order execution benchmark
- Price above VWAP = bullish bias, below = bearish bias
"""

import pandas as pd
import numpy as np
from domain.processor.base_processor import BaseProcessor


class VWAPProcessor(BaseProcessor):
    """
    Calculate Volume-Weighted Average Price (VWAP) with standard deviation bands.

    VWAP resets at session boundaries (daily by default).
    Properly handles session breaks with NaN for clean plotting.
    """

    def __init__(
        self,
        reset_on: str = 'daily',  # 'daily', 'session', or 'none'
        session_column: str = None,  # If reset_on='session', specify column name
        price_source: str = 'hlc3',  # 'hlc3', 'ohlc4', 'close', 'hl2'
        std_dev_bands: bool = True,  # Calculate standard deviation bands
        num_std_devs: list = None,  # Number of std devs for bands (default: [1, 2])
        insert_nan_at_breaks: bool = True,  # Insert NaN at session breaks for clean plotting
        **kwargs
    ):
        """
        Args:
            reset_on: When to reset VWAP calculation
                - 'daily': Reset at start of each day (anchored daily VWAP)
                - 'session': Reset at session boundaries (requires session_column)
                - 'none': Cumulative from start (no reset)
            session_column: Column name for session data (e.g., 'date', 'session')
            price_source: Which price to use for VWAP calculation
            std_dev_bands: Calculate standard deviation bands (default: True)
            num_std_devs: List of std dev multipliers for bands (default: [1, 2])
            insert_nan_at_breaks: Insert NaN at session breaks to avoid vertical lines (default: True)
        """
        self.reset_on = reset_on
        self.session_column = session_column
        self.price_source = price_source
        self.std_dev_bands = std_dev_bands
        self.num_std_devs = num_std_devs if num_std_devs else [1, 2]
        self.insert_nan_at_breaks = insert_nan_at_breaks
        super().__init__(**kwargs)

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate VWAP and bands, add to dataframe."""
        self._log_process_start(df)

        # Validate required columns
        required = ['volume']
        if self.price_source == 'hlc3':
            required.extend(['high', 'low', 'close'])
        elif self.price_source == 'ohlc4':
            required.extend(['open', 'high', 'low', 'close'])
        elif self.price_source in ['close', 'hl2']:
            required.extend(['high', 'low', 'close'])

        self._validate_required_columns(df, required)

        df = df.copy()

        # Calculate typical price based on source
        if self.price_source == 'hlc3':
            if 'hlc3' not in df.columns:
                typical_price = (df['high'] + df['low'] + df['close']) / 3
            else:
                typical_price = df['hlc3']
        elif self.price_source == 'ohlc4':
            if 'ohlc4' not in df.columns:
                typical_price = (df['open'] + df['high'] + df['low'] + df['close']) / 4
            else:
                typical_price = df['ohlc4']
        elif self.price_source == 'hl2':
            if 'hl2' not in df.columns:
                typical_price = (df['high'] + df['low']) / 2
            else:
                typical_price = df['hl2']
        elif self.price_source == 'close':
            typical_price = df['close']
        else:
            typical_price = df['close']

        # Calculate VWAP with reset logic
        if self.reset_on == 'none':
            # Cumulative VWAP from start
            self._calculate_vwap_vectorized(df, typical_price, df['volume'])

        elif self.reset_on == 'daily':
            # Reset VWAP at start of each day
            if 'date' not in df.columns and 'ts' in df.columns:
                df['date'] = df['ts'].dt.date

            if 'date' in df.columns:
                # Create session reset marker
                df['_session_start'] = (df['date'] != df['date'].shift(1)).astype(int)

                # Calculate cumulative with resets
                self._calculate_vwap_with_resets(
                    df,
                    typical_price,
                    df['volume'],
                    reset_column='_session_start'
                )

                # Clean up temp column
                df.drop(columns=['_session_start'], inplace=True)
            else:
                # Fallback: no reset
                self._calculate_vwap_vectorized(df, typical_price, df['volume'])

        elif self.reset_on == 'session':
            # Reset VWAP at session boundaries
            if self.session_column and self.session_column in df.columns:
                # Create session reset marker
                df['_session_start'] = (df[self.session_column] != df[self.session_column].shift(1)).astype(int)

                # Calculate cumulative with resets
                self._calculate_vwap_with_resets(
                    df,
                    typical_price,
                    df['volume'],
                    reset_column='_session_start'
                )

                # Clean up temp column
                df.drop(columns=['_session_start'], inplace=True)
            else:
                self.logger.warning(
                    f"Session column '{self.session_column}' not found, using daily reset"
                )
                # Fallback to daily
                if 'date' in df.columns:
                    df['_session_start'] = (df['date'] != df['date'].shift(1)).astype(int)
                    self._calculate_vwap_with_resets(
                        df,
                        typical_price,
                        df['volume'],
                        reset_column='_session_start'
                    )
                    df.drop(columns=['_session_start'], inplace=True)
                else:
                    self._calculate_vwap_vectorized(df, typical_price, df['volume'])

        self._log_process_complete(df, original_columns=df.shape[1] - 5 if self.std_dev_bands else df.shape[1] - 1)
        return df

    def _calculate_vwap_vectorized(
        self,
        df: pd.DataFrame,
        typical_price: pd.Series,
        volume: pd.Series
    ):
        """
        Calculate VWAP without resets (cumulative from start).
        """
        pv = typical_price * volume
        cumulative_pv = pv.cumsum()
        cumulative_volume = volume.cumsum()

        vwap = np.where(
            cumulative_volume > 0,
            cumulative_pv / cumulative_volume,
            typical_price
        )

        df['vwap'] = vwap

        # Calculate bands if enabled
        if self.std_dev_bands:
            vwap_series = pd.Series(vwap, index=typical_price.index)

            # Variance: Cumulative((TP - VWAP)^2 × Volume) / Cumulative(Volume)
            squared_diff = (typical_price - vwap_series) ** 2
            pv_squared = squared_diff * volume
            cumulative_pv_squared = pv_squared.cumsum()

            variance = np.where(
                cumulative_volume > 0,
                cumulative_pv_squared / cumulative_volume,
                0
            )

            std_dev = np.sqrt(variance)

            # Create bands for each multiplier
            for multiplier in self.num_std_devs:
                df[f'vwap_upper_{multiplier}'] = vwap + (std_dev * multiplier)
                df[f'vwap_lower_{multiplier}'] = vwap - (std_dev * multiplier)

    def _calculate_vwap_with_resets(
        self,
        df: pd.DataFrame,
        typical_price: pd.Series,
        volume: pd.Series,
        reset_column: str
    ):
        """
        Calculate VWAP with session resets using vectorized cumsum with groupby.
        Inserts NaN at session breaks for clean plotting.
        """
        # Create group ID that increments at each reset
        session_id = df[reset_column].cumsum()

        # Calculate cumulative PV and Volume per session
        pv = typical_price * volume

        cumulative_pv = pv.groupby(session_id).cumsum()
        cumulative_volume = volume.groupby(session_id).cumsum()

        vwap = np.where(
            cumulative_volume > 0,
            cumulative_pv / cumulative_volume,
            typical_price
        )

        # Insert NaN at session breaks for clean plotting
        if self.insert_nan_at_breaks:
            vwap = pd.Series(vwap, index=df.index)
            vwap[df[reset_column] == 1] = np.nan
            # Forward fill first value of each session
            vwap = vwap.bfill(limit=1)
            df['vwap'] = vwap.values
        else:
            df['vwap'] = vwap

        # Calculate bands if enabled
        if self.std_dev_bands:
            vwap_series = pd.Series(vwap, index=typical_price.index)

            # Variance: Cumulative((TP - VWAP)^2 × Volume) / Cumulative(Volume) per session
            squared_diff = (typical_price - vwap_series) ** 2
            pv_squared = squared_diff * volume

            cumulative_pv_squared = pv_squared.groupby(session_id).cumsum()

            variance = np.where(
                cumulative_volume > 0,
                cumulative_pv_squared / cumulative_volume,
                0
            )

            std_dev = np.sqrt(variance)
            std_dev_series = pd.Series(std_dev, index=df.index)

            # Insert NaN at session breaks for bands too
            if self.insert_nan_at_breaks:
                std_dev_series[df[reset_column] == 1] = np.nan
                std_dev_series = std_dev_series.bfill(limit=1)

            # Create bands for each multiplier
            for multiplier in self.num_std_devs:
                upper = vwap_series + (std_dev_series * multiplier)
                lower = vwap_series - (std_dev_series * multiplier)

                df[f'vwap_upper_{multiplier}'] = upper.values
                df[f'vwap_lower_{multiplier}'] = lower.values
