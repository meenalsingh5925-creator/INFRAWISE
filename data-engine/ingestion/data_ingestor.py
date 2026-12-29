
"""
INFRAWISE — Universal Data Ingestion Engine

Supports CSV, Excel, JSON and Parquet datasets.

Features:
- Encoding fallback for CSV files.
- Safe file validation.
- Consistent column-name handling.
- Dataset profiling and inspection.
- Missing-value and duplicate analysis.
- Original source files remain unchanged.
"""

import logging
import warnings

from pathlib import Path
from typing import Any

import pandas as pd


logger = logging.getLogger("infrawise.ingestion")


SUPPORTED_FORMATS = {
    ".csv",
    ".xlsx",
    ".xls",
    ".json",
    ".parquet",
}

CSV_ENCODINGS = [
    "utf-8",
    "utf-8-sig",
    "cp1252",
    "latin-1",
]

MAX_FILE_SIZE_BYTES = 2 * 1024 * 1024 * 1024


def validate_dataset_path(file_path: str) -> Path:
    """Validate and resolve a dataset path."""

    if not isinstance(file_path, (str, Path)):
        raise TypeError("Dataset path must be a string or Path.")

    path = Path(file_path).expanduser().resolve()

    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {path}"
        )

    if not path.is_file():
        raise ValueError(
            f"Dataset path is not a file: {path}"
        )

    extension = path.suffix.lower()

    if extension not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported format: {extension}. "
            f"Supported formats: {sorted(SUPPORTED_FORMATS)}"
        )

    file_size = path.stat().st_size

    if file_size == 0:
        raise ValueError("Dataset file is empty.")

    if file_size > MAX_FILE_SIZE_BYTES:
        raise ValueError(
            "Dataset exceeds the configured 2 GB ingestion limit."
        )

    return path


def _load_csv(path: Path, **kwargs: Any) -> pd.DataFrame:
    """Load CSV with encoding fallback."""

    last_error = None

    for encoding in CSV_ENCODINGS:
        try:
            return pd.read_csv(
                path,
                encoding=encoding,
                **kwargs,
            )

        except UnicodeDecodeError as exc:
            last_error = exc

    raise ValueError(
        f"Unable to decode CSV file: {path.name}"
    ) from last_error


def _load_excel(path: Path, **kwargs: Any) -> pd.DataFrame:
    """Load Excel workbook."""

    try:
        return pd.read_excel(path, **kwargs)

    except ImportError as exc:
        raise ImportError(
            "Excel support requires an appropriate engine. "
            "Install openpyxl for .xlsx or xlrd for .xls files."
        ) from exc


def _load_json(path: Path, **kwargs: Any) -> pd.DataFrame:
    """Load JSON dataset."""

    try:
        return pd.read_json(path, **kwargs)

    except ValueError as exc:
        raise ValueError(
            f"Unable to parse JSON dataset: {path.name}"
        ) from exc


def _load_parquet(path: Path, **kwargs: Any) -> pd.DataFrame:
    """Load Parquet dataset."""

    try:
        return pd.read_parquet(path, **kwargs)

    except ImportError as exc:
        raise ImportError(
            "Parquet support requires pyarrow or fastparquet."
        ) from exc


def normalize_column_names(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Normalize column names without modifying the original
    DataFrame object.

    Original column labels are converted into readable,
    consistent strings.
    """

    dataframe = dataframe.copy()

    normalized_columns = []

    for column in dataframe.columns:
        normalized = str(column).strip()
        normalized = normalized.replace("\n", " ")
        normalized = normalized.replace("\t", " ")
        normalized = " ".join(normalized.split())

        normalized_columns.append(normalized)

    if len(set(normalized_columns)) != len(normalized_columns):
        raise ValueError(
            "Duplicate column names detected after normalization."
        )

    dataframe.columns = normalized_columns

    return dataframe


def validate_dataframe(
    dataframe: pd.DataFrame,
) -> None:
    """Validate the structural integrity of a loaded dataset."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Ingestion result is not a DataFrame.")

    if dataframe.empty:
        raise ValueError(
            "Dataset contains no records or columns."
        )

    if len(dataframe.columns) == 0:
        raise ValueError(
            "Dataset contains no columns."
        )

    if dataframe.columns.duplicated().any():
        raise ValueError(
            "Dataset contains duplicate column names."
        )


def load_dataset(
    file_path: str,
    normalize_columns: bool = False,
    **kwargs: Any,
) -> pd.DataFrame:
    """
    Load a supported electricity dataset.

    Parameters
    ----------
    file_path:
        Source dataset location.

    normalize_columns:
        Whether to normalize column labels.
        Defaults to False to preserve existing behavior.

    kwargs:
        Additional pandas reader arguments.

    Returns
    -------
    pandas.DataFrame
        Loaded dataset.
    """

    path = validate_dataset_path(file_path)
    extension = path.suffix.lower()

    print("\nINFRAWISE | DATA INGESTION")
    print("=" * 55)
    print("File:", path.name)
    print("Format:", extension)
    print(
        "Size:",
        f"{path.stat().st_size / (1024 * 1024):.2f} MB",
    )

    try:
        if extension == ".csv":
            dataframe = _load_csv(path, **kwargs)

        elif extension in {".xlsx", ".xls"}:
            dataframe = _load_excel(path, **kwargs)

        elif extension == ".json":
            dataframe = _load_json(path, **kwargs)

        elif extension == ".parquet":
            dataframe = _load_parquet(path, **kwargs)

        else:
            raise ValueError(
                f"No ingestion handler for {extension}"
            )

        if normalize_columns:
            dataframe = normalize_column_names(dataframe)

        validate_dataframe(dataframe)

    except Exception:
        logger.exception(
            "Dataset ingestion failed: %s",
            path.name,
        )
        raise

    memory_kb = (
        dataframe.memory_usage(deep=True).sum() / 1024
    )

    print("\nINGESTION SUCCESSFUL")
    print("Rows:", f"{len(dataframe):,}")
    print("Columns:", len(dataframe.columns))
    print("Memory:", f"{memory_kb:,.2f} KB")

    logger.info(
        "Dataset loaded: %s (%s rows, %s columns)",
        path.name,
        len(dataframe),
        len(dataframe.columns),
    )

    return dataframe


def profile_dataset(
    dataframe: pd.DataFrame,
) -> dict:
    """Generate a structured dataset quality profile."""

    validate_dataframe(dataframe)

    total_cells = len(dataframe) * len(dataframe.columns)

    missing_by_column = dataframe.isna().sum()

    missing_cells = int(missing_by_column.sum())

    duplicate_rows = int(
        dataframe.duplicated().sum()
    )

    column_profiles = {}

    for column in dataframe.columns:
        series = dataframe[column]

        column_profiles[column] = {
            "dtype": str(series.dtype),
            "non_null_count": int(series.count()),
            "missing_count": int(series.isna().sum()),
            "missing_percentage": round(
                float(series.isna().mean() * 100),
                2,
            ),
            "unique_values": int(series.nunique()),
        }

    return {
        "row_count": len(dataframe),
        "column_count": len(dataframe.columns),
        "memory_bytes": int(
            dataframe.memory_usage(deep=True).sum()
        ),
        "missing_cells": missing_cells,
        "missing_percentage": round(
            missing_cells / total_cells * 100,
            2,
        ) if total_cells else 0,
        "duplicate_rows": duplicate_rows,
        "duplicate_percentage": round(
            duplicate_rows / len(dataframe) * 100,
            2,
        ),
        "columns": column_profiles,
    }


def inspect_dataset(
    dataframe: pd.DataFrame,
) -> dict:
    """Display a detailed dataset inspection."""

    validate_dataframe(dataframe)

    profile = profile_dataset(dataframe)

    print("\nINFRAWISE DATASET INSPECTION")
    print("=" * 55)

    print("\nGENERAL INFORMATION")
    print("-" * 45)
    print("Rows:", f"{profile['row_count']:,}")
    print("Columns:", profile["column_count"])
    print(
        "Memory:",
        f"{profile['memory_bytes'] / 1024:,.2f} KB",
    )

    print("\nDATA TYPES")
    print("-" * 45)

    for column, details in profile["columns"].items():
        print(f"{column}: {details['dtype']}")

    print("\nFIRST FIVE RECORDS")
    print("-" * 45)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        print(
            dataframe.head().to_string(index=False)
        )

    print("\nMISSING VALUES")
    print("-" * 45)

    for column, details in profile["columns"].items():
        print(
            f"{column}: "
            f"{details['missing_count']:,} "
            f"({details['missing_percentage']:.2f}%)"
        )

    print("\nDUPLICATE ANALYSIS")
    print("-" * 45)
    print("Duplicate rows:", profile["duplicate_rows"])
    print(
        "Duplicate percentage:",
        f"{profile['duplicate_percentage']:.2f}%",
    )

    print("\nDATASET INSPECTION COMPLETE")

    return profile


if __name__ == "__main__":
    print("INFRAWISE DATA INGESTION ENGINE")
    print("=" * 45)

    print("Supported formats:")

    for file_format in sorted(SUPPORTED_FORMATS):
        print("-", file_format)

    print("\nCapabilities:")
    print("- CSV encoding fallback")
    print("- Excel ingestion")
    print("- JSON ingestion")
    print("- Parquet ingestion")
    print("- Dataset structural validation")
    print("- Missing-value analysis")
    print("- Duplicate detection")
    print("- Dataset profiling")

    print("\nReady to ingest electricity datasets.")
