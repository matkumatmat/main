"""
Price Processor - Calculate returns and OHLC transformations.
Essential for quantitative analysis and feature engineering.
"""

import numpy as np
import pandas as pd

from domain.processor.base_processor import BaseProcessor
from core import ProcessorError


class PriceProcessor(BaseProcessor):
    """
    Calculate price-based features.
    
    Features:
    - Returns (simple & log)
    - OHLC averages (HL2, HLC3, OHLC4)
    - Price changes (absolute & percentage)
    - True range
    
    Example:
        processor = PriceProcessor(
            returns=True,
            log_returns=True,
            ohlc_averages=True
        )
        df = processor.process(df)
    """
    
    def __init__(
        self,
        returns: bool = True,
        log_returns: bool = False,
        ohlc_averages: bool = True,
        price_change: bool = False,
        true_range: bool = False,
        price_column: str = 'close'
    ):
        """
        Initialize PriceProcessor.
        
        Args:
            returns: Calculate simple returns (default: True)
            log_returns: Calculate logarithmic returns
            ohlc_averages: Calculate HL2, HLC3, OHLC4 averages
            price_change: Calculate absolute and percentage change
            true_range: Calculate true range (max(H-L, H-Cp, Cp-L))
            price_column: Column to use for returns calculation
        """
        config = {
            'returns': returns,
            'log_returns': log_returns,
            'ohlc_averages': ohlc_averages,
            'price_change': price_change,
            'true_range': true_range,
            'price_column': price_column
        }
        super().__init__(**config)
        
        self.calc_returns = returns
        self.calc_log_returns = log_returns
        self.calc_ohlc_averages = ohlc_averages
        self.calc_price_change = price_change
        self.calc_true_range = true_range
        self.price_column = price_column
    
    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add price-based feature columns to DataFrame.
        
        Args:
            df: Input DataFrame with OHLC data
            
        Returns:
            DataFrame with added columns:
            - 'returns': Simple returns (close[t] - close[t-1]) / close[t-1]
            - 'log_returns': Log returns ln(close[t] / close[t-1])
            - 'hl2': (high + low) / 2
            - 'hlc3': (high + low + close) / 3
            - 'ohlc4': (open + high + low + close) / 4
            - 'price_change': Absolute price change
            - 'price_change_pct': Percentage price change
            - 'true_range': True range (volatility measure)
        """
        self._log_process_start(df, price_column=self.price_column)
        
        df_out = df.copy()
        added_columns = []
        
        # Calculate returns
        if self.calc_returns:
            self._validate_required_columns(df_out, [self.price_column])
            df_out['returns'] = df_out[self.price_column].pct_change()
            added_columns.append('returns')
        
        # Calculate log returns
        if self.calc_log_returns:
            self._validate_required_columns(df_out, [self.price_column])
            df_out['log_returns'] = np.log(df_out[self.price_column] / df_out[self.price_column].shift(1))
            added_columns.append('log_returns')
        
        # Calculate OHLC averages
        if self.calc_ohlc_averages:
            self._validate_required_columns(df_out, ['open', 'high', 'low', 'close'])
            
            # HL2: (High + Low) / 2
            df_out['hl2'] = (df_out['high'] + df_out['low']) / 2
            added_columns.append('hl2')
            
            # HLC3: (High + Low + Close) / 3
            df_out['hlc3'] = (df_out['high'] + df_out['low'] + df_out['close']) / 3
            added_columns.append('hlc3')
            
            # OHLC4: (Open + High + Low + Close) / 4
            df_out['ohlc4'] = (df_out['open'] + df_out['high'] + df_out['low'] + df_out['close']) / 4
            added_columns.append('ohlc4')
        
        # Calculate price change
        if self.calc_price_change:
            self._validate_required_columns(df_out, [self.price_column])
            
            # Absolute change
            df_out['price_change'] = df_out[self.price_column].diff()
            added_columns.append('price_change')
            
            # Percentage change
            df_out['price_change_pct'] = df_out[self.price_column].pct_change() * 100
            added_columns.append('price_change_pct')
        
        # Calculate true range
        if self.calc_true_range:
            self._validate_required_columns(df_out, ['high', 'low', 'close'])
            
            # True Range = max(H-L, |H-Cp|, |L-Cp|)
            hl = df_out['high'] - df_out['low']
            hc = (df_out['high'] - df_out['close'].shift(1)).abs()
            lc = (df_out['low'] - df_out['close'].shift(1)).abs()
            
            df_out['true_range'] = pd.concat([hl, hc, lc], axis=1).max(axis=1)
            added_columns.append('true_range')
        
        self._log_process_complete(df_out, added_columns=added_columns)
        return df_out
