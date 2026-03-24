"""
Volume Profile Analyzer - VPOC, VAH, VAL detection.

Detects volume profile levels - VPOC (Volume Point of Control), VAH (Value Area High),
VAL (Value Area Low) - key levels where most volume traded.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class VolumeProfileAnalyzer(BaseAnalyzer):
    """
    Detect Volume Profile levels (VPOC, VAH, VAL).

    Volume Profile = Distribution of volume across price levels.
    - VPOC: Price with highest volume (Point of Control)
    - VAH: Value Area High (top of 70% volume area)
    - VAL: Value Area Low (bottom of 70% volume area)

    These levels act as strong support/resistance.

    Output format:
    [
        {
            'type': 'volume_profile',
            'period_start_ts': pd.Timestamp,
            'period_end_ts': pd.Timestamp,
            'vpoc': 65500.0,               # Volume Point of Control
            'vpoc_volume': 125000.0,       # Volume at VPOC
            'vah': 65700.0,                # Value Area High (70% top)
            'val': 65300.0,                # Value Area Low (70% bottom)
            'value_area_volume_pct': 70.0,
            'total_volume': 500000.0,
            'price_range_pips': 400.0,
            'is_vpoc_tested': False,
            'vpoc_test_ts': None
        },
        ...
    ]
    """

    def __init__(
        self,
        period_bars: int = 50,
        value_area_pct: float = 70.0,
        price_bin_pips: float = 10.0
    ):
        """
        Initialize VolumeProfileAnalyzer.

        Args:
            period_bars: Period for volume profile calculation (default: 50)
            value_area_pct: Value area percentage (default: 70%)
            price_bin_pips: Price bin size for volume distribution (default: 10 pips)
        """
        self.period_bars = period_bars
        self.value_area_pct = value_area_pct
        self.price_bin_pips = price_bin_pips

        config = {
            'period_bars': period_bars,
            'value_area_pct': value_area_pct,
            'price_bin_pips': price_bin_pips
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detect Volume Profile levels.

        Args:
            df: Processed DataFrame with OHLCV data

        Returns:
            List of volume profile events
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'close', 'volume', 'ts']
        self._validate_required_columns(df, required)

        events = self._detect_profiles(df)

        # Check VPOC tests
        events = self._check_vpoc_tests(df, events)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['period_start_ts'])

        self._log_analysis_complete(
            events,
            total_profiles=len(events)
        )

        return events

    def _detect_profiles(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Detect volume profiles from rolling periods."""
        events = []

        for i in range(self.period_bars, len(df), self.period_bars):
            period_df = df.iloc[i - self.period_bars:i]

            # Calculate volume profile
            profile = self._calculate_volume_profile(period_df)

            if not profile:
                continue

            events.append({
                'type': 'volume_profile',
                'period_start_ts': period_df['ts'].iloc[0],
                'period_end_ts': period_df['ts'].iloc[-1],
                'vpoc': profile['vpoc'],
                'vpoc_volume': profile['vpoc_volume'],
                'vah': profile['vah'],
                'val': profile['val'],
                'value_area_volume_pct': self.value_area_pct,
                'total_volume': profile['total_volume'],
                'price_range_pips': profile['price_range'],
                'is_vpoc_tested': False,
                'vpoc_test_ts': None
            })

        return events

    def _calculate_volume_profile(self, period_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate VPOC, VAH, VAL from period data."""

        # Find price range
        price_high = period_df['high'].max()
        price_low = period_df['low'].min()
        price_range = price_high - price_low

        if price_range == 0:
            return None

        # Create price bins
        num_bins = max(int(price_range / self.price_bin_pips), 10)
        bins = np.linspace(price_low, price_high, num_bins)

        # Distribute volume across price bins
        volume_at_price = {}

        for _, row in period_df.iterrows():
            # Assume volume distributed evenly across candle range
            candle_range = row['high'] - row['low']
            if candle_range == 0:
                candle_range = 1

            # Find which bins this candle touches
            for i in range(len(bins) - 1):
                bin_low = bins[i]
                bin_high = bins[i + 1]
                bin_mid = (bin_low + bin_high) / 2

                # Check if candle overlaps this bin
                if row['low'] <= bin_high and row['high'] >= bin_low:
                    # Calculate overlap percentage
                    overlap_low = max(row['low'], bin_low)
                    overlap_high = min(row['high'], bin_high)
                    overlap = overlap_high - overlap_low
                    overlap_pct = overlap / candle_range

                    # Distribute volume proportionally
                    if bin_mid not in volume_at_price:
                        volume_at_price[bin_mid] = 0
                    volume_at_price[bin_mid] += row['volume'] * overlap_pct

        if len(volume_at_price) == 0:
            return None

        # Find VPOC (price with highest volume)
        vpoc = max(volume_at_price.items(), key=lambda x: x[1])
        vpoc_price = vpoc[0]
        vpoc_volume = vpoc[1]

        # Calculate Value Area (70% of volume)
        total_volume = sum(volume_at_price.values())
        target_volume = total_volume * (self.value_area_pct / 100)

        # Sort prices by volume
        sorted_prices = sorted(volume_at_price.items(), key=lambda x: x[1], reverse=True)

        # Build value area starting from VPOC
        value_area_volume = 0
        value_area_prices = []

        for price, volume in sorted_prices:
            value_area_prices.append(price)
            value_area_volume += volume

            if value_area_volume >= target_volume:
                break

        # VAH = highest price in value area, VAL = lowest
        vah = max(value_area_prices)
        val = min(value_area_prices)

        return {
            'vpoc': vpoc_price,
            'vpoc_volume': vpoc_volume,
            'vah': vah,
            'val': val,
            'total_volume': total_volume,
            'price_range': price_range
        }

    def _check_vpoc_tests(
        self,
        df: pd.DataFrame,
        profiles: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Check if VPOC levels were tested."""
        tolerance = 5  # pips

        for profile in profiles:
            period_end = profile['period_end_ts']
            vpoc = profile['vpoc']

            # Look for tests after period
            future_df = df[df['ts'] > period_end]

            for _, row in future_df.iterrows():
                if row['low'] - tolerance <= vpoc <= row['high'] + tolerance:
                    profile['is_vpoc_tested'] = True
                    profile['vpoc_test_ts'] = row['ts']
                    break

        return profiles
