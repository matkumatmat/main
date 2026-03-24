"""
State Manager Module - Manage stateful data for continuous processing.
Supports: In-memory, Pickle, and Redis backends.
"""

import pickle
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from core import StateManagementError, get_logger

logger = get_logger(__name__)


class BaseStateManager(ABC):
    """Abstract base class for state management."""

    @abstractmethod
    def save(self, key: str, data: Any) -> None:
        """
        Save data with key.

        Args:
            key: Identifier for the data
            data: Data to save (usually DataFrame or dict)

        Raises:
            StateManagementError: If save fails
        """
        pass

    @abstractmethod
    def load(self, key: str) -> Optional[Any]:
        """
        Load data by key.

        Args:
            key: Identifier for the data

        Returns:
            Loaded data or None if not found

        Raises:
            StateManagementError: If load fails
        """
        pass

    @abstractmethod
    def exists(self, key: str) -> bool:
        """
        Check if key exists.

        Args:
            key: Identifier to check

        Returns:
            True if exists, False otherwise
        """
        pass

    @abstractmethod
    def delete(self, key: str) -> bool:
        """
        Delete data by key.

        Args:
            key: Identifier to delete

        Returns:
            True if deleted, False if not found
        """
        pass

    @abstractmethod
    def list_keys(self) -> list[str]:
        """
        List all stored keys.

        Returns:
            List of key names
        """
        pass


class InMemoryStateManager(BaseStateManager):
    """In-memory state manager (not persistent across restarts)."""

    def __init__(self):
        """Initialize in-memory storage."""
        self._storage: dict[str, Any] = {}
        logger.debug("inmemory_state_manager_initialized")

    def save(self, key: str, data: Any) -> None:
        """Save data in memory."""
        self._storage[key] = data
        logger.debug("state_saved", key=key, type=type(data).__name__)

    def load(self, key: str) -> Optional[Any]:
        """Load data from memory."""
        data = self._storage.get(key)
        if data is not None:
            logger.debug("state_loaded", key=key, type=type(data).__name__)
        return data

    def exists(self, key: str) -> bool:
        """Check if key exists in memory."""
        return key in self._storage

    def delete(self, key: str) -> bool:
        """Delete data from memory."""
        if key in self._storage:
            del self._storage[key]
            logger.debug("state_deleted", key=key)
            return True
        return False

    def list_keys(self) -> list[str]:
        """List all keys in memory."""
        return list(self._storage.keys())


class PickleStateManager(BaseStateManager):
    """Pickle-based state manager (persistent to disk)."""

    def __init__(self, storage_dir: str = "data/state"):
        """
        Initialize pickle-based state manager.

        Args:
            storage_dir: Directory to store pickle files
        """
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        logger.info("pickle_state_manager_initialized", storage_dir=str(self.storage_dir))

    def _get_file_path(self, key: str) -> Path:
        """Get file path for a key."""
        # Sanitize key to be filesystem-safe
        safe_key = key.replace('/', '_').replace('\\', '_')
        return self.storage_dir / f"{safe_key}.pkl"

    def save(self, key: str, data: Any) -> None:
        """
        Save data to pickle file.

        Raises:
            StateManagementError: If pickling fails
        """
        file_path = self._get_file_path(key)

        try:
            with open(file_path, 'wb') as f:
                pickle.dump({
                    'data': data,
                    'timestamp': datetime.utcnow().isoformat(),
                    'type': type(data).__name__
                }, f)

            logger.info("state_saved_to_pickle", key=key, file=str(file_path))

        except Exception as e:
            raise StateManagementError(
                f"Failed to save state: {key}",
                details={"error": str(e), "file": str(file_path)}
            ) from e

    def load(self, key: str) -> Optional[Any]:
        """
        Load data from pickle file.

        Raises:
            StateManagementError: If unpickling fails
        """
        file_path = self._get_file_path(key)

        if not file_path.exists():
            return None

        try:
            with open(file_path, 'rb') as f:
                state_data = pickle.load(f)

            logger.info(
                "state_loaded_from_pickle",
                key=key,
                file=str(file_path),
                timestamp=state_data.get('timestamp')
            )

            return state_data['data']

        except Exception as e:
            raise StateManagementError(
                f"Failed to load state: {key}",
                details={"error": str(e), "file": str(file_path)}
            ) from e

    def exists(self, key: str) -> bool:
        """Check if pickle file exists."""
        return self._get_file_path(key).exists()

    def delete(self, key: str) -> bool:
        """Delete pickle file."""
        file_path = self._get_file_path(key)

        if file_path.exists():
            file_path.unlink()
            logger.info("state_deleted_from_pickle", key=key, file=str(file_path))
            return True

        return False

    def list_keys(self) -> list[str]:
        """List all pickle files."""
        keys = []
        for pkl_file in self.storage_dir.glob("*.pkl"):
            # Reverse sanitization
            key = pkl_file.stem
            keys.append(key)
        return keys


class ContinuousDataManager:
    """
    High-level manager for continuous/streaming data processing.
    Manages incremental updates, windowing, and state persistence.
    """

    def __init__(
        self,
        state_backend: str = "pickle",
        storage_dir: str = "data/state"
    ):
        """
        Initialize continuous data manager.

        Args:
            state_backend: Backend type ('memory' or 'pickle')
            storage_dir: Directory for pickle storage (if using pickle)
        """
        # Initialize state backend
        if state_backend == "memory":
            self.state_manager = InMemoryStateManager()
        elif state_backend == "pickle":
            self.state_manager = PickleStateManager(storage_dir)
        else:
            raise ValueError(f"Unsupported state backend: {state_backend}")

        self.backend_type = state_backend
        logger.info("continuous_data_manager_initialized", backend=state_backend)

    def append_data(self, key: str, new_data: pd.DataFrame) -> pd.DataFrame:
        """
        Append new data to existing state.

        Args:
            key: State identifier
            new_data: New DataFrame to append

        Returns:
            Combined DataFrame (existing + new)
        """
        existing_data = self.state_manager.load(key)

        if existing_data is None:
            combined_data = new_data
            logger.info("state_initialized", key=key, rows=len(new_data))
        else:
            combined_data = pd.concat([existing_data, new_data], ignore_index=True)
            logger.info(
                "data_appended",
                key=key,
                existing_rows=len(existing_data),
                new_rows=len(new_data),
                total_rows=len(combined_data)
            )

        self.state_manager.save(key, combined_data)
        return combined_data

    def get_window(
        self,
        key: str,
        window_size: Optional[int] = None,
        from_end: bool = True
    ) -> Optional[pd.DataFrame]:
        """
        Get a window of data from state.

        Args:
            key: State identifier
            window_size: Number of rows to return (None = all data)
            from_end: If True, take last N rows; if False, take first N rows

        Returns:
            Windowed DataFrame or None if not found
        """
        data = self.state_manager.load(key)

        if data is None:
            return None

        if window_size is None:
            return data

        if from_end:
            windowed = data.tail(window_size)
        else:
            windowed = data.head(window_size)

        logger.debug(
            "window_retrieved",
            key=key,
            total_rows=len(data),
            window_size=len(windowed)
        )

        return windowed

    def reset(self, key: str) -> bool:
        """
        Reset state (delete stored data).

        Args:
            key: State identifier

        Returns:
            True if deleted, False if not found
        """
        deleted = self.state_manager.delete(key)
        if deleted:
            logger.info("state_reset", key=key)
        return deleted

    def list_states(self) -> list[str]:
        """
        List all stored state keys.

        Returns:
            List of state identifiers
        """
        return self.state_manager.list_keys()
