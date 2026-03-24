"""
Base Canvas - Abstract base class for all chart builders.
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Any
import pandas as pd
import plotly.graph_objects as go


class BaseCanvas(ABC):
    """
    Abstract base class for all chart canvases.

    Canvas = Empty chart that accepts overlays modularly.
    Subclasses: ChartBuilder, HeatmapCanvas, SessionCanvas, etc.

    Responsibilities:
    - Manage base chart structure (candlestick, volume, etc)
    - Accept overlays via add_overlay()
    - Build final Plotly Figure via build()
    - Handle time filtering (start_ts, end_ts)
    - Handle session filtering

    Example:
        class ChartBuilder(BaseCanvas):
            def _create_base_chart(self) -> go.Figure:
                # Create candlestick chart
                ...

            def build(self) -> go.Figure:
                fig = self._create_base_chart()
                for overlay in self.overlays:
                    overlay.render(fig)
                return fig
    """

    def __init__(
        self,
        df: pd.DataFrame,
        title: str = "Chart",
        height: int = 800,
        start_ts: Optional[pd.Timestamp] = None,
        end_ts: Optional[pd.Timestamp] = None,
        session: Optional[str] = None,
        timeframe: Optional[str] = None
    ):
        """
        Initialize BaseCanvas.

        Args:
            df: DataFrame with OHLCV data
            title: Chart title
            height: Chart height in pixels
            start_ts: Filter start time (for session/daily reports)
            end_ts: Filter end time
            session: Filter by session name ('asia', 'london', 'ny', 'sydney')
            timeframe: Timeframe label for MTF reports ('5m', '1H', '4H', '1D')
        """
        self.df = df
        self.title = title
        self.height = height
        self.start_ts = start_ts
        self.end_ts = end_ts
        self.session = session
        self.timeframe = timeframe
        self.overlays: List[Any] = []

        # Apply time filtering if specified
        if start_ts or end_ts:
            self.df = self._filter_by_time(df, start_ts, end_ts)

    def add_overlay(self, overlay):
        """
        Add analyzer overlay to canvas.

        Args:
            overlay: BaseOverlay instance (e.g., BOSOverlay, FVGOverlay)

        Returns:
            Self (for method chaining)
        """
        self.overlays.append(overlay)
        return self

    @abstractmethod
    def _create_base_chart(self) -> go.Figure:
        """
        Create base chart structure (must be implemented by subclass).

        Returns:
            Plotly Figure with base chart (candlestick, volume, etc)
        """
        pass

    @abstractmethod
    def build(self) -> go.Figure:
        """
        Build final chart with all overlays (must be implemented by subclass).

        Returns:
            Plotly Figure ready to display
        """
        pass

    def _filter_by_time(
        self,
        df: pd.DataFrame,
        start_ts: Optional[pd.Timestamp],
        end_ts: Optional[pd.Timestamp]
    ) -> pd.DataFrame:
        """
        Filter DataFrame by time range.

        Args:
            df: Input DataFrame
            start_ts: Start timestamp
            end_ts: End timestamp

        Returns:
            Filtered DataFrame
        """
        df_filtered = df.copy()

        if start_ts is not None:
            df_filtered = df_filtered[df_filtered['ts'] >= start_ts]

        if end_ts is not None:
            df_filtered = df_filtered[df_filtered['ts'] <= end_ts]

        return df_filtered

    def _get_title_with_metadata(self) -> str:
        """
        Get chart title with timeframe and session metadata.

        Returns:
            Enhanced title string
        """
        title_parts = [self.title]

        if self.timeframe:
            title_parts.append(f"[{self.timeframe}]")

        if self.session:
            title_parts.append(f"({self.session.upper()} Session)")

        return " ".join(title_parts)
