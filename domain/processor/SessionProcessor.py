"""
Session Processor - Classify trading sessions based on time.
Detects Asia, London, NY, Sydney sessions and overlaps.
"""

import pandas as pd
from datetime import datetime

from domain.processor.base_processor import BaseProcessor
from core import ProcessorError


class SessionProcessor(BaseProcessor):
    """
    Detect trading sessions and overlaps.
    
    Example:
        sessions_config = {
            'ny': {'start': '09:30', 'end': '16:00'},
            'london': {'start': '03:00', 'end': '12:00'}
        }
        processor = SessionProcessor(sessions_config=sessions_config)
        df = processor.process(df)
    """
    
    def __init__(
        self,
        sessions_config: dict,
        time_column: str = 'ts',
        session_column: str = 'session',
        overlap_column: str = 'overlap'
    ):
        """
        Initialize SessionProcessor.
        
        Args:
            sessions_config: Dict of session definitions
            time_column: Column with timestamp data
            session_column: Output column for session labels
            overlap_column: Output column for overlap flag
        """
        config = {
            'sessions_config': sessions_config,
            'time_column': time_column,
            'session_column': session_column,
            'overlap_column': overlap_column
        }
        super().__init__(**config)
        
        self.sessions_config = sessions_config
        self.time_column = time_column
        self.session_column = session_column
        self.overlap_column = overlap_column
        self.parsed_sessions = {}
        
        self._parse_session_times()
    
    def _parse_session_times(self):
        """Parse session start/end times from config."""
        if not self.sessions_config:
            return
        
        for name, config in self.sessions_config.items():
            start_time = datetime.strptime(config['start'], "%H:%M").time()
            end_time = datetime.strptime(config['end'], "%H:%M").time()
            self.parsed_sessions[name] = {
                'start': start_time,
                'end': end_time,
                'overnight': config.get('overnight', False)
            }
    
    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add session and overlap columns to DataFrame.
        
        Args:
            df: Input DataFrame with timestamp column
            
        Returns:
            DataFrame with added columns:
            - session_column: Comma-separated session names
            - overlap_column: Boolean indicating if multiple sessions overlap
        """
        self._log_process_start(df, time_column=self.time_column)
        
        # Validate required columns
        self._validate_required_columns(df, [self.time_column])
        
        df_out = df.copy()
        
        # Extract time from timestamp
        df_out['_time'] = df_out[self.time_column].dt.time
        
        # Detect sessions for each row
        session_lists = []
        
        for _, row in df_out.iterrows():
            current_time = row['_time']
            active_sessions = []
            
            for session_name, session_info in self.parsed_sessions.items():
                if self._is_in_session(current_time, session_info):
                    active_sessions.append(session_name)
            
            session_lists.append(active_sessions)
        
        # Add session and overlap columns
        df_out[self.session_column] = [', '.join(s) if s else 'none' for s in session_lists]
        df_out[self.overlap_column] = [len(s) > 1 for s in session_lists]
        
        # Remove temporary column
        df_out = df_out.drop(columns=['_time'])
        
        added_columns = [self.session_column, self.overlap_column]
        
        self._log_process_complete(df_out, added_columns=added_columns)
        
        return df_out
    
    def _is_in_session(self, current_time, session_info) -> bool:
        """Check if current time falls within session."""
        start = session_info['start']
        end = session_info['end']
        overnight = session_info['overnight']
        
        if overnight:
            # Session spans midnight (e.g., 19:00 to 04:00)
            return current_time >= start or current_time <= end
        else:
            # Normal session (e.g., 09:30 to 16:00)
            return start <= current_time <= end
