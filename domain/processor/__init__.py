"""
Processor Layer - Passive Data Enrichment

All processors inherit from BaseProcessor and follow these rules:
- ONLY add columns to DataFrame
- NEVER detect patterns or make trading decisions
- NEVER drop rows (preserves time series continuity)
- Use structured logging for all operations
"""

from domain.processor.base_processor import BaseProcessor
from domain.processor.TimeProcessor import TimeProcessor
from domain.processor.PairProcessor import PairProcessor
from domain.processor.SessionProcessor import SessionProcessor
from domain.processor.PriceProcessor import PriceProcessor
from domain.processor.DataQualityProcessor import DataQualityProcessor
from domain.processor.ResolutionProcessor import ResolutionProcessor
from domain.processor.CalendarProcessor import CalendarProcessor
from domain.processor.VolumeProcessor import VolumeProcessor
from domain.processor.FeatureEngineeringProcessor import FeatureEngineeringProcessor

__all__ = [
    'BaseProcessor',
    'TimeProcessor',
    'PairProcessor',
    'SessionProcessor',
    'PriceProcessor',
    'DataQualityProcessor',
    'ResolutionProcessor',
    'CalendarProcessor',
    'VolumeProcessor',
    'FeatureEngineeringProcessor',
]
