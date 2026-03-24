"""
Analyzer Layer - Pattern Detection Modules (32 Analyzers).

All analyzers return event lists with coordinates for visualization.
Organized into 11 categories by pattern type.

Usage:
    from domain.analyzer.structure import SwingPointAnalyzer, BOSAnalyzer
    from domain.analyzer.imbalance import FVGAnalyzer
    from domain.analyzer.orderblock import OrderBlockAnalyzer

    # Detect patterns
    swing_events = SwingPointAnalyzer().analyze(df)
    bos_events = BOSAnalyzer().analyze(df, swing_points=swing_events)
    fvg_events = FVGAnalyzer().analyze(df)
    ob_events = OrderBlockAnalyzer().analyze(df, fvg_events=fvg_events)
"""

from domain.analyzer.base_analyzer import BaseAnalyzer

# Structure (4 analyzers) - MODULAR!
from domain.analyzer.structure import (
    SwingPointAnalyzer,
    BOSAnalyzer,
    CHoCHAnalyzer,
    MSSAnalyzer,
)

# Liquidity (4 analyzers)
from domain.analyzer.liquidity.InternalLiquidityAnalyzer import InternalLiquidityAnalyzer
from domain.analyzer.liquidity.ExternalLiquidityAnalyzer import ExternalLiquidityAnalyzer
from domain.analyzer.liquidity.LiquiditySweepAnalyzer import LiquiditySweepAnalyzer
from domain.analyzer.liquidity.LiquidityVoidAnalyzer import LiquidityVoidAnalyzer

# OrderBlock (3 analyzers)
from domain.analyzer.orderblock.OrderBlockAnalyzer import OrderBlockAnalyzer
from domain.analyzer.orderblock.BreakerBlockAnalyzer import BreakerBlockAnalyzer
from domain.analyzer.orderblock.RejectionBlockAnalyzer import RejectionBlockAnalyzer

# Imbalance (3 analyzers)
from domain.analyzer.imbalance.FVGAnalyzer import FVGAnalyzer
from domain.analyzer.imbalance.SIPPAnalyzer import SIPPAnalyzer
from domain.analyzer.imbalance.GapAnalyzer import GapAnalyzer

# Pattern (3 analyzers)
from domain.analyzer.pattern.DropBaseDropAnalyzer import DropBaseDropAnalyzer
from domain.analyzer.pattern.DropBaseRallyAnalyzer import DropBaseRallyAnalyzer
from domain.analyzer.pattern.TurtleSoupAnalyzer import TurtleSoupAnalyzer

# Trendline (3 analyzers)
from domain.analyzer.trendline.ITLAnalyzer import ITLAnalyzer
from domain.analyzer.trendline.ETLAnalyzer import ETLAnalyzer
from domain.analyzer.trendline.ChannelAnalyzer import ChannelAnalyzer

# Zone (2 analyzers)
from domain.analyzer.zone.SupplyZoneAnalyzer import SupplyZoneAnalyzer
from domain.analyzer.zone.DemandZoneAnalyzer import DemandZoneAnalyzer

# Session (3 analyzers)
from domain.analyzer.session.SessionRangeAnalyzer import SessionRangeAnalyzer
from domain.analyzer.session.KillzoneAnalyzer import KillzoneAnalyzer
from domain.analyzer.session.PowerOf3Analyzer import PowerOf3Analyzer

# Fibonacci (2 analyzers)
from domain.analyzer.fibonacci.FibonacciAnalyzer import FibonacciAnalyzer
from domain.analyzer.fibonacci.PremiumDiscountAnalyzer import PremiumDiscountAnalyzer

# Volume (3 analyzers)
from domain.analyzer.volume.VolumeProfileAnalyzer import VolumeProfileAnalyzer
from domain.analyzer.volume.VolumeImbalanceAnalyzer import VolumeImbalanceAnalyzer
from domain.analyzer.volume.VolatilityExpansionAnalyzer import VolatilityExpansionAnalyzer

# SmartMoney (2 analyzers)
from domain.analyzer.smartmoney.InstitutionalCandleAnalyzer import InstitutionalCandleAnalyzer
from domain.analyzer.smartmoney.WickAnalyzer import WickAnalyzer

__all__ = [
    # Base
    'BaseAnalyzer',

    # Structure (4) - MODULAR
    'SwingPointAnalyzer',
    'BOSAnalyzer',
    'CHoCHAnalyzer',
    'MSSAnalyzer',

    # Liquidity (4)
    'InternalLiquidityAnalyzer',
    'ExternalLiquidityAnalyzer',
    'LiquiditySweepAnalyzer',
    'LiquidityVoidAnalyzer',

    # OrderBlock (3)
    'OrderBlockAnalyzer',
    'BreakerBlockAnalyzer',
    'RejectionBlockAnalyzer',

    # Imbalance (3)
    'FVGAnalyzer',
    'SIPPAnalyzer',
    'GapAnalyzer',

    # Pattern (3)
    'DropBaseDropAnalyzer',
    'DropBaseRallyAnalyzer',
    'TurtleSoupAnalyzer',

    # Trendline (3)
    'ITLAnalyzer',
    'ETLAnalyzer',
    'ChannelAnalyzer',

    # Zone (2)
    'SupplyZoneAnalyzer',
    'DemandZoneAnalyzer',

    # Session (3)
    'SessionRangeAnalyzer',
    'KillzoneAnalyzer',
    'PowerOf3Analyzer',

    # Fibonacci (2)
    'FibonacciAnalyzer',
    'PremiumDiscountAnalyzer',

    # Volume (3)
    'VolumeProfileAnalyzer',
    'VolumeImbalanceAnalyzer',
    'VolatilityExpansionAnalyzer',

    # SmartMoney (2)
    'InstitutionalCandleAnalyzer',
    'WickAnalyzer',
]
