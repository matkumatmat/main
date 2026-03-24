"""
Pair Processor - Add pair/symbol column for multi-pair support.
Essential for portfolio strategies and cross-pair analysis.
"""

import pandas as pd

from domain.processor.base_processor import BaseProcessor
from core import ProcessorError


class PairProcessor(BaseProcessor):
    """
    Add pair/symbol column to DataFrame.
    
    Supports:
    - Single pair (static symbol for all rows)
    - Multi-pair data (extract from metadata or file path)
    - Base/quote currency extraction
    
    Example:
        processor = PairProcessor(pair='BTC/USDT')
        df = processor.process(df)  # adds 'pair' column
        
        # Or extract from metadata
        processor = PairProcessor(pair_column='symbol')
        df = processor.process(df)  # uses existing 'symbol' column
    """
    
    def __init__(
        self,
        pair: str = None,
        pair_column: str = None,
        base_currency: bool = False,
        quote_currency: bool = False,
        exchange: str = None
    ):
        """
        Initialize PairProcessor.
        
        Args:
            pair: Static pair/symbol (e.g., 'BTC/USDT', 'ETHUSDT')
            pair_column: Existing column name to use as pair
            base_currency: If True, add 'base' column (e.g., 'BTC')
            quote_currency: If True, add 'quote' column (e.g., 'USDT')
            exchange: Exchange name (optional, e.g., 'binance', 'coinbase')
        """
        # Set attributes before super().__init__() because _validate_config() needs them
        self.pair = pair
        self.pair_column = pair_column
        self.base_currency = base_currency
        self.quote_currency = quote_currency
        self.exchange = exchange

        config = {
            'pair': pair,
            'pair_column': pair_column,
            'base_currency': base_currency,
            'quote_currency': quote_currency,
            'exchange': exchange
        }
        super().__init__(**config)
    
    def _validate_config(self) -> None:
        """Validate that either pair or pair_column is provided."""
        if self.pair is None and self.pair_column is None:
            raise ProcessorError(
                "PairProcessor requires either 'pair' or 'pair_column' parameter",
                details={"pair": self.pair, "pair_column": self.pair_column}
            )
    
    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add pair/symbol columns to DataFrame.
        
        Args:
            df: Input DataFrame
            
        Returns:
            DataFrame with added columns:
            - 'pair': Trading pair/symbol
            - 'base': Base currency (optional)
            - 'quote': Quote currency (optional)
            - 'exchange': Exchange name (optional)
        """
        self._log_process_start(df, pair=self.pair, pair_column=self.pair_column)
        
        df_out = df.copy()
        added_columns = []
        
        # Add pair column
        if self.pair_column:
            # Use existing column
            if self.pair_column not in df_out.columns:
                raise ProcessorError(
                    f"Pair column '{self.pair_column}' not found in DataFrame",
                    details={"available_columns": list(df_out.columns)}
                )
            df_out['pair'] = df_out[self.pair_column]
        else:
            # Static pair for all rows
            df_out['pair'] = self.pair
        
        added_columns.append('pair')
        
        # Add base/quote currency if requested
        if self.base_currency or self.quote_currency:
            df_out = self._extract_currencies(df_out)
            if self.base_currency:
                added_columns.append('base')
            if self.quote_currency:
                added_columns.append('quote')
        
        # Add exchange if provided
        if self.exchange:
            df_out['exchange'] = self.exchange
            added_columns.append('exchange')
        
        self._log_process_complete(df_out, added_columns=added_columns)
        return df_out
    
    def _extract_currencies(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Extract base and quote currencies from pair.
        
        Supports formats:
        - BTC/USDT → base=BTC, quote=USDT
        - BTCUSDT → base=BTC, quote=USDT (heuristic split)
        - BTC-USDT → base=BTC, quote=USDT
        """
        def split_pair(pair_str: str) -> tuple[str, str]:
            """Split pair string into base and quote."""
            if '/' in pair_str:
                parts = pair_str.split('/')
                return parts[0], parts[1]
            elif '-' in pair_str:
                parts = pair_str.split('-')
                return parts[0], parts[1]
            else:
                # Heuristic: common quote currencies
                quote_currencies = ['USDT', 'USDC', 'USD', 'BUSD', 'EUR', 'GBP', 'BTC', 'ETH']
                for quote in quote_currencies:
                    if pair_str.endswith(quote):
                        base = pair_str[:-len(quote)]
                        return base, quote
                # Fallback: can't split
                return pair_str, ''
        
        if self.base_currency:
            df['base'] = df['pair'].apply(lambda p: split_pair(p)[0])
        
        if self.quote_currency:
            df['quote'] = df['pair'].apply(lambda p: split_pair(p)[1])
        
        return df
