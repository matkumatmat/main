"""
MSS Analyzer - Market Structure Shift detection (MODULAR).

CRITICAL: MSS is SEPARATE from BOS and CHoCH analyzers!
User requirement: "BOS, CHOCH, MSS ini harus modular smuaaa coyyy"

MSS = Strong confirmation of trend reversal (stronger than CHoCH).
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any

from domain.analyzer.base_analyzer import BaseAnalyzer


class MSSAnalyzer(BaseAnalyzer):
    """
    Detect Market Structure Shift (MSS) events.

    MSS is a stronger form of CHoCH that confirms trend reversal:
    - Bullish MSS: Price breaks above previous high AND creates new HL (confirmed uptrend)
    - Bearish MSS: Price breaks below previous low AND creates new LH (confirmed downtrend)

    Difference from CHoCH:
    - CHoCH = Initial reversal signal (break of counter-trend structure)
    - MSS = Confirmed reversal (break + new structure formation)

    Output format:
    [
        {
            'type': 'bullish_mss',       # 'bullish_mss' or 'bearish_mss'
            'ts': pd.Timestamp,          # MSS timestamp
            'price': 65500.0,            # Break price
            'structure_broken': 65300.0, # Structure level broken
            'structure_type': 'minor',   # 'minor' or 'major'
            'candle_index': 42,          # DataFrame index
            'previous_trend': 'downtrend', # Trend before MSS
            'confirmed': True            # Structure formation confirmed
        },
        ...
    ]
    """

    def __init__(
        self,
        use_close: bool = True,
        min_break_pips: float = 0,
        detect_minor: bool = True,
        detect_major: bool = True,
        require_confirmation: bool = True
    ):
        """
        Initialize MSSAnalyzer.

        Args:
            use_close: Use close price for break confirmation (default: True)
            min_break_pips: Minimum pips beyond structure for valid break (default: 0)
            detect_minor: Detect MSS on minor structure (default: True)
            detect_major: Detect MSS on major structure (default: True)
            require_confirmation: Require new structure formation for MSS (default: True)
                                 If False, MSS = CHoCH
        """
        self.use_close = use_close
        self.min_break_pips = min_break_pips
        self.detect_minor = detect_minor
        self.detect_major = detect_major
        self.require_confirmation = require_confirmation

        config = {
            'use_close': use_close,
            'min_break_pips': min_break_pips,
            'detect_minor': detect_minor,
            'detect_major': detect_major,
            'require_confirmation': require_confirmation
        }
        super().__init__(**config)

    def analyze(self, df: pd.DataFrame, swing_points: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Detect MSS events from swing points.

        Args:
            df: Processed DataFrame with OHLCV data
            swing_points: List of swing points from SwingPointAnalyzer (required)

        Returns:
            List of MSS events with coordinates
        """
        self._log_analysis_start(df)

        # Validate required columns
        required = ['high', 'low', 'close', 'ts']
        self._validate_required_columns(df, required)

        if not swing_points:
            self._log_warning("MSS analyzer requires swing points - returning empty")
            return []

        events = self._detect_mss_from_swings(df, swing_points)

        # Sort by timestamp
        events = sorted(events, key=lambda x: x['ts'])

        self._log_analysis_complete(
            events,
            bullish_mss=len([e for e in events if e['type'] == 'bullish_mss']),
            bearish_mss=len([e for e in events if e['type'] == 'bearish_mss'])
        )

        return events

    def _detect_mss_from_swings(
        self,
        df: pd.DataFrame,
        swing_points: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect MSS using swing points from SwingPointAnalyzer."""
        events = []

        # Filter swings by structure level
        swings = [
            s for s in swing_points
            if (s['structure_level'] == 'minor' and self.detect_minor) or
               (s['structure_level'] == 'major' and self.detect_major)
        ]

        if not swings:
            return events

        # Sort swings by index
        swings = sorted(swings, key=lambda x: x['index'])

        # Track trend, pending MSS, and structure per level
        trends = {'minor': None, 'major': None}
        pending_mss = {'minor': None, 'major': None}  # Waiting for confirmation

        for swing in swings:
            level = swing['structure_level']
            swing_type = swing['type']
            current_trend = trends[level]

            # Bullish MSS detection
            if current_trend == 'downtrend' and swing_type in ['HH', 'High']:
                # Price broke above - potential bullish MSS
                if self.require_confirmation:
                    # Store as pending - wait for HL confirmation
                    pending_mss[level] = {
                        'type': 'bullish_mss',
                        'ts': swing['ts'],
                        'price': swing['price'],
                        'structure_broken': swing['price'],
                        'structure_type': level,
                        'candle_index': swing['index'],
                        'previous_trend': 'downtrend',
                        'confirmed': False
                    }
                else:
                    # Immediate MSS without confirmation
                    events.append({
                        'type': 'bullish_mss',
                        'ts': swing['ts'],
                        'price': swing['price'],
                        'structure_broken': swing['price'],
                        'structure_type': level,
                        'candle_index': swing['index'],
                        'previous_trend': 'downtrend',
                        'confirmed': False
                    })
                    trends[level] = 'uptrend'

            # Confirm pending bullish MSS with HL
            elif pending_mss[level] and pending_mss[level]['type'] == 'bullish_mss' and swing_type == 'HL':
                # HL formed - confirm bullish MSS
                pending_mss[level]['confirmed'] = True
                events.append(pending_mss[level])
                pending_mss[level] = None
                trends[level] = 'uptrend'

            # Bearish MSS detection
            elif current_trend == 'uptrend' and swing_type in ['LL', 'Low']:
                # Price broke below - potential bearish MSS
                if self.require_confirmation:
                    # Store as pending - wait for LH confirmation
                    pending_mss[level] = {
                        'type': 'bearish_mss',
                        'ts': swing['ts'],
                        'price': swing['price'],
                        'structure_broken': swing['price'],
                        'structure_type': level,
                        'candle_index': swing['index'],
                        'previous_trend': 'uptrend',
                        'confirmed': False
                    }
                else:
                    # Immediate MSS without confirmation
                    events.append({
                        'type': 'bearish_mss',
                        'ts': swing['ts'],
                        'price': swing['price'],
                        'structure_broken': swing['price'],
                        'structure_type': level,
                        'candle_index': swing['index'],
                        'previous_trend': 'uptrend',
                        'confirmed': False
                    })
                    trends[level] = 'downtrend'

            # Confirm pending bearish MSS with LH
            elif pending_mss[level] and pending_mss[level]['type'] == 'bearish_mss' and swing_type == 'LH':
                # LH formed - confirm bearish MSS
                pending_mss[level]['confirmed'] = True
                events.append(pending_mss[level])
                pending_mss[level] = None
                trends[level] = 'downtrend'

            # Update trend from clear swing patterns
            if swing_type == 'HH':
                trends[level] = 'uptrend'
            elif swing_type == 'LL':
                trends[level] = 'downtrend'

        return events
