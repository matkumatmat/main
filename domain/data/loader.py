"""
Data Loader Module - Load market data from various sources.
Supports: CSV, Pickle, and Database sources.
"""

import pickle
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import pandas as pd

from core import DataLoadError, DataValidationError, get_logger

logger = get_logger(__name__)


class BaseDataLoader(ABC):
    """Abstract base class for all data loaders."""

    def __init__(self, source_path: str):
        """
        Initialize loader with source path.

        Args:
            source_path: Path to data source (file path or connection string)
        """
        self.source_path = source_path
        self.data: Optional[pd.DataFrame] = None

    @abstractmethod
    def load(self, **kwargs) -> pd.DataFrame:
        """
        Load data from source.

        Returns:
            Loaded DataFrame

        Raises:
            DataLoadError: If loading fails
        """
        pass

    def validate_data(self, df: pd.DataFrame, required_columns: list[str]) -> None:
        """
        Validate loaded data has required columns.

        Args:
            df: DataFrame to validate
            required_columns: List of required column names

        Raises:
            DataValidationError: If validation fails
        """
        if df.empty:
            raise DataValidationError("Loaded DataFrame is empty")

        missing_cols = [col for col in required_columns if col not in df.columns]

        if missing_cols:
            raise DataValidationError(
                "Missing required columns in data",
                details={"missing_columns": missing_cols, "available_columns": list(df.columns)}
            )

        logger.debug("data_validation_passed", columns=list(df.columns), rows=len(df))


class CSVDataLoader(BaseDataLoader):
    """Load market data from CSV files."""

    def load(
        self,
        header_index: int = 0,
        required_columns: Optional[list[str]] = None,
        **read_csv_kwargs
    ) -> pd.DataFrame:
        """
        Load data from CSV file.

        Args:
            header_index: Row index to use as column names (0-based)
            required_columns: Optional list of required columns to validate
            **read_csv_kwargs: Additional arguments passed to pd.read_csv()

        Returns:
            Loaded DataFrame

        Raises:
            DataLoadError: If file not found or read fails
            DataValidationError: If required columns missing

        Example:
            loader = CSVDataLoader('data/btc.csv')
            df = loader.load(header_index=1, required_columns=['open', 'high', 'low', 'close'])
        """
        file_path = Path(self.source_path)

        if not file_path.exists():
            raise DataLoadError(
                f"CSV file not found: {self.source_path}",
                details={"path": str(file_path.absolute())}
            )

        try:
            logger.info("csv_load_started", file=str(file_path), header_index=header_index)

            self.data = pd.read_csv(
                file_path,
                header=header_index,
                **read_csv_kwargs
            )

            logger.info(
                "csv_load_completed",
                file=str(file_path),
                rows=len(self.data),
                columns=len(self.data.columns)
            )

            # Validate if required columns specified
            if required_columns:
                self.validate_data(self.data, required_columns)

            return self.data

        except pd.errors.EmptyDataError as e:
            raise DataLoadError(
                f"CSV file is empty: {self.source_path}",
                details={"error": str(e)}
            ) from e

        except Exception as e:
            raise DataLoadError(
                f"Failed to load CSV: {self.source_path}",
                details={"error": str(e), "error_type": type(e).__name__}
            ) from e


class PickleDataLoader(BaseDataLoader):
    """Load market data from Pickle files."""

    def load(self, required_columns: Optional[list[str]] = None) -> pd.DataFrame:
        """
        Load data from Pickle file.

        Args:
            required_columns: Optional list of required columns to validate

        Returns:
            Loaded DataFrame

        Raises:
            DataLoadError: If file not found or unpickling fails
            DataValidationError: If data is not DataFrame or columns missing

        Example:
            loader = PickleDataLoader('data/cached_data.pkl')
            df = loader.load()
        """
        file_path = Path(self.source_path)

        if not file_path.exists():
            raise DataLoadError(
                f"Pickle file not found: {self.source_path}",
                details={"path": str(file_path.absolute())}
            )

        try:
            logger.info("pickle_load_started", file=str(file_path))

            with open(file_path, 'rb') as f:
                self.data = pickle.load(f)

            # Validate it's a DataFrame
            if not isinstance(self.data, pd.DataFrame):
                raise DataValidationError(
                    "Pickled data is not a DataFrame",
                    details={"type": type(self.data).__name__}
                )

            logger.info(
                "pickle_load_completed",
                file=str(file_path),
                rows=len(self.data),
                columns=len(self.data.columns)
            )

            # Validate if required columns specified
            if required_columns:
                self.validate_data(self.data, required_columns)

            return self.data

        except Exception as e:
            raise DataLoadError(
                f"Failed to load Pickle: {self.source_path}",
                details={"error": str(e), "error_type": type(e).__name__}
            ) from e


class DataLoaderFactory:
    """Factory to create appropriate data loader based on source type."""

    @staticmethod
    def create_loader(source_path: str, source_type: Optional[str] = None) -> BaseDataLoader:
        """
        Create appropriate loader based on file extension or explicit type.

        Args:
            source_path: Path to data source
            source_type: Optional explicit type ('csv', 'pickle'). If None, auto-detect from extension.

        Returns:
            Appropriate DataLoader instance

        Raises:
            DataLoadError: If source type cannot be determined or is unsupported

        Example:
            # Auto-detect from extension
            loader = DataLoaderFactory.create_loader('data/btc.csv')

            # Explicit type
            loader = DataLoaderFactory.create_loader('data/file.dat', source_type='pickle')
        """
        file_path = Path(source_path)

        # Determine source type
        if source_type is None:
            extension = file_path.suffix.lower()
            type_map = {
                '.csv': 'csv',
                '.pkl': 'pickle',
                '.pickle': 'pickle',
            }
            source_type = type_map.get(extension)

            if source_type is None:
                raise DataLoadError(
                    f"Cannot determine loader type from extension: {extension}",
                    details={"path": str(source_path), "supported": list(type_map.keys())}
                )

        # Create appropriate loader
        loaders = {
            'csv': CSVDataLoader,
            'pickle': PickleDataLoader,
        }

        loader_class = loaders.get(source_type.lower())

        if loader_class is None:
            raise DataLoadError(
                f"Unsupported source type: {source_type}",
                details={"supported_types": list(loaders.keys())}
            )

        logger.debug("loader_created", source_type=source_type, source_path=source_path)
        return loader_class(source_path)


# Convenience function for backward compatibility
def load_csv(
    file_path: str,
    header_index: int = 0,
    required_columns: Optional[list[str]] = None,
    **kwargs
) -> pd.DataFrame:
    """
    Convenience function to load CSV data.

    Args:
        file_path: Path to CSV file
        header_index: Row index to use as column names
        required_columns: Optional list of required columns
        **kwargs: Additional arguments for pd.read_csv()

    Returns:
        Loaded DataFrame

    Example:
        df = load_csv('data/btc.csv', header_index=1, required_columns=['open', 'close'])
    """
    loader = CSVDataLoader(file_path)
    return loader.load(header_index=header_index, required_columns=required_columns, **kwargs)
