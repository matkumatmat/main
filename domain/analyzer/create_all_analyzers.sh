#!/bin/bash
# Generate remaining 27 analyzers

create_analyzer() {
    local category=$1
    local class_name=$2
    local type1=$3
    local description=$4
    
    cat > "${category}/${class_name}.py" << ENDCODE
"""
${class_name/Analyzer/} - ${description}.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class ${class_name}(BaseAnalyzer):
    """${description}."""

    def __init__(self, **config):
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        self._log_analysis_start(df)
        required = ['high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)
        events = []
        # TODO: Implement ${description.lower()}
        self._log_analysis_complete(events)
        return events
ENDCODE
}

# Liquidity (3 more)
create_analyzer "liquidity" "ExternalLiquidityAnalyzer" "external" "Swing highs/lows outside range"
create_analyzer "liquidity" "LiquiditySweepAnalyzer" "sweep" "Stop hunts and liquidity grabs"
create_analyzer "liquidity" "LiquidityVoidAnalyzer" "void" "Areas with no liquidity"

# OrderBlock (3)
create_analyzer "orderblock" "OrderBlockAnalyzer" "ob" "Last candle before FVG"
create_analyzer "orderblock" "BreakerBlockAnalyzer" "breaker" "Failed OB that flips"
create_analyzer "orderblock" "RejectionBlockAnalyzer" "rejection" "Strong rejection zones"

# Imbalance (3)
create_analyzer "imbalance" "FVGAnalyzer" "fvg" "Fair Value Gaps"
create_analyzer "imbalance" "SIPPAnalyzer" "sipp" "Single Institutional Price Point"
create_analyzer "imbalance" "GapAnalyzer" "gap" "Price gaps"

# Pattern (3)
create_analyzer "pattern" "DropBaseDropAnalyzer" "dbd" "Continuation patterns"
create_analyzer "pattern" "DropBaseRallyAnalyzer" "dbr" "Reversal patterns"
create_analyzer "pattern" "TurtleSoupAnalyzer" "turtle" "False breakout traps"

# Trendline (3)
create_analyzer "trendline" "ITLAnalyzer" "itl" "Internal Trendline"
create_analyzer "trendline" "ETLAnalyzer" "etl" "External Trendline"
create_analyzer "trendline" "ChannelAnalyzer" "channel" "Parallel trendlines"

# Zone (2)
create_analyzer "zone" "SupplyZoneAnalyzer" "supply" "Fresh supply zones"
create_analyzer "zone" "DemandZoneAnalyzer" "demand" "Fresh demand zones"

# Session (3)
create_analyzer "session" "SessionRangeAnalyzer" "session" "Session ranges"
create_analyzer "session" "KillzoneAnalyzer" "killzone" "ICT killzones"
create_analyzer "session" "PowerOf3Analyzer" "po3" "Power of 3 phases"

# Fibonacci (2)
create_analyzer "fibonacci" "FibonacciAnalyzer" "fib" "Fibonacci retracements"
create_analyzer "fibonacci" "PremiumDiscountAnalyzer" "premium" "Premium/Discount zones"

# Volume (3)
create_analyzer "volume" "VolumeProfileAnalyzer" "vpoc" "Volume Profile"
create_analyzer "volume" "VolumeImbalanceAnalyzer" "vol_imb" "Volume imbalances"
create_analyzer "volume" "VolatilityExpansionAnalyzer" "vol_exp" "Volatility changes"

# SmartMoney (2)
create_analyzer "smartmoney" "InstitutionalCandleAnalyzer" "institutional" "Institutional candles"
create_analyzer "smartmoney" "WickAnalyzer" "wick" "Rejection wicks"

echo "✅ Created 27 analyzer files"
