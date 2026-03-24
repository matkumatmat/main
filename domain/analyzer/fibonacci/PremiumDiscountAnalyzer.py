"""
Premium/Discount Analyzer - ICT premium and discount zones.

Detects premium zones (>50% of range) and discount zones (<50% of range).
Key concept: Buy in discount, sell in premium for optimal risk/reward.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class PremiumDiscountAnalyzer(BaseAnalyzer):
    """
    Detect Premium and Discount zones relative to price range.

    Premium/Discount = Zones relative to 50% equilibrium level.
    - Premium: >50% of range (sell zone, expensive)
    - Discount: <50% of range (buy zone, cheap)
    - Equilibrium: 50% level (fair value)

    ICT concept: Price in discount = bullish bias, Premium = bearish bias.

    Output format:
    [
        {
            'type': 'premium_discount',
            'range_start_ts': pd.Timestamp,
            'range_end_ts': pd.Timestamp,
            'range_high': 66000.0,
            'range_low': 65000.0,
            'equilibrium': 65500.0,          # 50% level
            'premium_zone_top': 66000.0,     # 100%
            'premium_zone_bottom': 65500.0,  # 50%
            'discount_zone_top': 65500.0,    # 50%
            'discount_zone_bottom': 65000.0, # 0%
            'current_price': 65750.0,
            'current_zone': 'premium',       # 'premium', 'discount', 'equilibrium'
            'premium_pct': 75.0,             # % into premium (0-100)
            'optimal_action': 'sell'         # 'buy', 'sell', 'neutral'
        },
        ...
    ]
    """

    def __init__(
        self,
        lookback_bars: int = 50,
        min_range_pips: float = 100.0,
        equilibrium_tolerance_pips: float = 10.0
    ):
        """
        Initialize PremiumDiscountAnalyzer.

        Args:
            lookback_bars: Range calculation period (default: 50)
            min_range_pips: Minimum range size (default: 100 pips)
            equilibrium_tolerance_pips: Tolerance around 50% (default: 10 pips)
        """
        self.lookback_bars = lookback_bars
        self.min_range_pips = min_range_pips
        self.equilibrium_tolerance_pips = equilibrium_tolerance_pips

        config = {
            'lookback_bars': lookback_bars,
            'min_range_pips': min_range_pips,
            'equilibrium_tolerance_pips': equilibrium_tolerance_pips
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect Premium/Discount zones.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of premium/discount zone events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        events = self._detect_zones(df)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['range_start_ts'])

        self._log_analysis_complete(
            events,
            total_zones=len(events),
            premium_zones=len([e for e in events if e['current_zone'] == 'premium']),
            discount_zones=len([e for e in events if e['current_zone'] == 'discount']),
            equilibrium_zones=len([e for e in events if e['current_zone'] == 'equilibrium'])
        )

        return events

    def _detect_zones(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect premium/discount zones from rolling ranges."""
        events = []

        for i in range(self.lookback_bars, len(df)):
            # Calculate range from lookback window
            range_df = df.iloc[i - self.lookback_bars:i]

            range_high = range_df['high'].max()
            range_low = range_df['low'].min()
            range_size = range_high - range_low

            if range_size < self.min_range_pips:
                continue

            # Calculate equilibrium (50%)
            equilibrium = (range_high + range_low) / 2

            # Current price
            current_price = df.iloc[i]['close']

            # Determine current zone
            current_zone = self._determine_zone(
                current_price, equilibrium, range_high, range_low
            )

            # Calculate premium percentage (how far into premium/discount)
            if current_zone == 'premium':
                premium_pct = ((current_price - equilibrium) / (range_high - equilibrium)) * 100
            elif current_zone == 'discount':
                premium_pct = ((equilibrium - current_price) / (equilibrium - range_low)) * 100
            else:
                premium_pct = 0

            # Determine optimal action
            optimal_action = self._determine_action(current_zone, premium_pct)

            events.append({
                'type': 'premium_discount',
                'range_start_ts': range_df['ts'].iloc[0],
                'range_end_ts': df.iloc[i]['ts'],
                'range_high': range_high,
                'range_low': range_low,
                'range_size_pips': range_size,
                'equilibrium': equilibrium,
                'premium_zone_top': range_high,
                'premium_zone_bottom': equilibrium,
                'discount_zone_top': equilibrium,
                'discount_zone_bottom': range_low,
                'current_price': current_price,
                'current_zone': current_zone,
                'premium_pct': premium_pct,
                'optimal_action': optimal_action
            })

        return events

    def _determine_zone(
        self,
        price: float,
        equilibrium: float,
        range_high: float,
        range_low: float
    ) -> str:
        """Determine if price is in premium, discount, or equilibrium."""

        # Check equilibrium tolerance
        if abs(price - equilibrium) <= self.equilibrium_tolerance_pips:
            return 'equilibrium'

        # Premium zone (>50%)
        elif price > equilibrium:
            return 'premium'

        # Discount zone (<50%)
        else:
            return 'discount'

    def _determine_action(self, zone: str, premium_pct: float) -> str:
        """Determine optimal action based on zone."""

        if zone == 'discount':
            # In discount = buy bias
            if premium_pct >= 70:
                return 'strong_buy'
            elif premium_pct >= 40:
                return 'buy'
            else:
                return 'weak_buy'

        elif zone == 'premium':
            # In premium = sell bias
            if premium_pct >= 70:
                return 'strong_sell'
            elif premium_pct >= 40:
                return 'sell'
            else:
                return 'weak_sell'

        else:
            # At equilibrium = neutral
            return 'neutral'
