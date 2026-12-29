
"""
INFRAWISE — Unified Data Processing Pipeline
=============================================

Main orchestration engine for India and Global electricity datasets.

Pipeline stages:
1. Initialize project directories.
2. Discover and load supported raw datasets.
3. Clean and normalize records.
4. Validate geographical data scope.
5. Standardize supported measurement units.
6. Merge India and Global datasets.
7. Generate unified data quality profile.
8. Export processed datasets and pipeline reports.

Outputs:
- unified_electricity_dataset.parquet
- unified_electricity_dataset.csv
- pipeline_quality_report.json
- pipeline_execution_report.json

The pipeline preserves unsupported units rather than
applying unverified conversions.
"""

from __future__ import annotations

import json
import hashlib
import time

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from config.settings import (
    INDIA_RAW_DIR,
    GLOBAL_RAW_DIR,
    PROCESSED_DATA_DIR,
    SUPPORTED_FILE_FORMATS,
    create_data_directories,
)

from ingestion.data_ingestor import load_dataset
from processing.data_cleaner import clean_dataset
from processing.dataset_merger import merge_datasets


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

PIPELINE_REPORT_DIR = (
    BASE_DIR
    / "data"
    / "reports"
    / "pipeline"
)

UNIFIED_DATASET_NAME = (
    "unified_electricity_dataset"
)

SUPPORTED_FORMATS = {
    str(extension).lower()
    if str(extension).startswith(".")
    else f".{str(extension).lower()}"
    for extension in SUPPORTED_FILE_FORMATS
}

# Only conversions with explicit, known equivalence are applied.
# Unsupported units remain unchanged.

UNIT_CONVERSIONS = {
    "kw": {
        "factor": 0.001,
        "standard_unit": "MW",
    },
    "mw": {
        "factor": 1.0,
        "standard_unit": "MW",
    },
    "gw": {
        "factor": 1000.0,
        "standard_unit": "MW",
    },
    "w": {
        "factor": 0.000001,
        "standard_unit": "MW",
    },
    "wh": {
        "factor": 0.000001,
        "standard_unit": "MWh",
    },
    "kwh": {
        "factor": 0.001,
        "standard_unit": "MWh",
    },
    "mwh": {
        "factor": 1.0,
        "standard_unit": "MWh",
    },
    "gwh": {
        "factor": 1000.0,
        "standard_unit": "MWh",
    },
    "twh": {
        "factor": 1000000.0,
        "standard_unit": "MWh",
    },
}


# ============================================================
# GENERAL HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return a timezone-aware UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def atomic_write_json(
    data: dict,
    output_path: Path,
) -> None:
    """Write a JSON report atomically."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = output_path.with_name(
        output_path.name + ".tmp"
    )

    with temporary_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            default=str,
        )

    temporary_path.replace(
        output_path
    )


def atomic_write_csv(
    df: pd.DataFrame,
    output_path: Path,
) -> None:
    """Write a CSV dataset atomically."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = output_path.with_name(
        output_path.name + ".tmp"
    )

    df.to_csv(
        temporary_path,
        index=False,
    )

    temporary_path.replace(
        output_path
    )


def dataframe_sha256(
    df: pd.DataFrame,
) -> str:
    """Generate a SHA256 fingerprint of a DataFrame."""

    content = df.to_csv(
        index=False
    ).encode("utf-8")

    return hashlib.sha256(
        content
    ).hexdigest()


# ============================================================
# UNIT STANDARDISATION
# ============================================================

def standardise_units(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict]:
    """
    Standardize supported power and energy measurements.

    Power:
        W, kW, MW, GW -> MW

    Energy:
        Wh, kWh, MWh, GWh, TWh -> MWh

    Unsupported units and invalid numeric values are preserved.
    """

    result = df.copy()

    report = {
        "status": "NOT_APPLICABLE",
        "total_records": int(len(result)),
        "converted_records": 0,
        "unsupported_unit_records": 0,
        "invalid_value_records": 0,
        "missing_unit_records": 0,
        "conversion_groups": {},
    }

    if not {
        "value",
        "unit",
    }.issubset(result.columns):
        return result, report

    result["value"] = pd.to_numeric(
        result["value"],
        errors="coerce",
    )

    converted = 0
    unsupported = 0
    invalid = 0
    missing_unit = 0

    for index in result.index:

        value = result.at[
            index,
            "value",
        ]

        unit = result.at[
            index,
            "unit",
        ]

        if pd.isna(unit) or not str(unit).strip():

            missing_unit += 1
            continue

        if pd.isna(value):

            invalid += 1
            continue

        if not np.isfinite(float(value)):

            invalid += 1
            continue

        normalized_unit = (
            str(unit)
            .strip()
            .casefold()
            .replace(" ", "")
        )

        conversion = UNIT_CONVERSIONS.get(
            normalized_unit
        )

        if conversion is None:

            unsupported += 1
            continue

        result.at[index, "value"] = (
            float(value)
            * conversion["factor"]
        )

        result.at[index, "unit"] = (
            conversion["standard_unit"]
        )

        standard_unit = conversion[
            "standard_unit"
        ]

        report["conversion_groups"][
            standard_unit
        ] = (
            report["conversion_groups"].get(
                standard_unit,
                0,
            ) + 1
        )

        converted += 1

    report.update({
        "status": "COMPLETED",
        "converted_records": converted,
        "unsupported_unit_records": unsupported,
        "invalid_value_records": invalid,
        "missing_unit_records": missing_unit,
    })

    return result, report


# ============================================================
# DATASET DISCOVERY
# ============================================================

def discover_dataset_files(
    folder: Path,
) -> list[Path]:
    """Discover supported data files recursively."""

    folder = Path(
        folder
    )

    if not folder.exists():
        raise FileNotFoundError(
            f"Data directory does not exist: {folder}"
        )

    if not folder.is_dir():
        raise NotADirectoryError(
            f"Expected a directory: {folder}"
        )

    files = []

    for file_path in sorted(
        folder.rglob("*")
    ):

        if not file_path.is_file():
            continue

        if file_path.name.startswith("."):
            continue

        if file_path.name.endswith(".tmp"):
            continue

        if file_path.suffix.lower() not in SUPPORTED_FORMATS:
            continue

        files.append(
            file_path
        )

    return files


# ============================================================
# FOLDER LOADING
# ============================================================

def load_folder(
    folder: Path,
) -> pd.DataFrame:
    """Load and concatenate supported datasets from a folder."""

    files = discover_dataset_files(
        folder
    )

    if not files:
        raise FileNotFoundError(
            f"No supported dataset files found in {folder}"
        )

    frames = []

    for file_path in files:

        print(
            f"Loading: {file_path.relative_to(folder)}"
        )

        try:

            frame = load_dataset(
                file_path
            )

            if not isinstance(
                frame,
                pd.DataFrame,
            ):
                raise TypeError(
                    "Dataset loader did not return a DataFrame."
                )

            if frame.empty:
                print(
                    f"Skipping empty dataset: {file_path.name}"
                )
                continue

            frame = frame.copy()

            # Record file-level lineage.
            if "source_file" not in frame.columns:

                frame["source_file"] = (
                    file_path.name
                )

            frames.append(
                frame
            )

        except Exception as exc:

            raise RuntimeError(
                f"Failed to load {file_path}: {exc}"
            ) from exc

    if not frames:
        raise ValueError(
            f"No non-empty datasets could be loaded from {folder}"
        )

    combined = pd.concat(
        frames,
        ignore_index=True,
        sort=False,
    )

    if combined.empty:
        raise ValueError(
            f"Combined dataset from {folder} is empty."
        )

    return combined


# ============================================================
# SCOPE VALIDATION
# ============================================================

def validate_data_scope(
    df: pd.DataFrame,
    expected_scope: str,
) -> dict:
    """Ensure records belong to the requested geographical scope."""

    if "data_scope" not in df.columns:
        raise ValueError(
            f"{expected_scope} data is missing data_scope."
        )

    expected_scope = (
        expected_scope.strip().upper()
    )

    actual_scopes = (
        df["data_scope"]
        .dropna()
        .astype(str)
        .str.strip()
        .str.upper()
    )

    if actual_scopes.empty:
        raise ValueError(
            "No valid data_scope values were found."
        )

    # Some source registries use National for India.
    if expected_scope == "INDIA":
        actual_scopes = actual_scopes.replace({
            "NATIONAL": "INDIA",
        })

    unique_scopes = sorted(
        actual_scopes.unique().tolist()
    )

    if unique_scopes != [expected_scope]:
        raise ValueError(
            f"Expected only {expected_scope} records, "
            f"found {unique_scopes}"
        )

    return {
        "expected_scope": expected_scope,
        "actual_scopes": unique_scopes,
        "validated_records": int(
            len(actual_scopes)
        ),
        "status": "VALID",
    }


# ============================================================
# SCOPE PROCESSING
# ============================================================

def process_scope(
    folder: Path,
    scope: str,
) -> tuple[pd.DataFrame, dict]:
    """Load, clean and standardize one geographical scope."""

    scope = scope.strip().upper()

    print(
        f"\nPROCESSING {scope} DATA"
    )

    print(
        "-" * 55
    )

    raw_df = load_folder(
        folder
    )

    print(
        f"Raw records: {len(raw_df)}"
    )

    cleaned_df = clean_dataset(
        raw_df
    )

    if not isinstance(
        cleaned_df,
        pd.DataFrame,
    ):
        raise TypeError(
            "Data cleaner must return a DataFrame."
        )

    if cleaned_df.empty:
        raise ValueError(
            f"{scope} dataset is empty after cleaning."
        )

    scope_report = validate_data_scope(
        cleaned_df,
        scope,
    )

    cleaned_df, unit_report = standardise_units(
        cleaned_df
    )

    report = {
        "scope": scope,
        "raw_records": int(len(raw_df)),
        "cleaned_records": int(len(cleaned_df)),
        "scope_validation": scope_report,
        "unit_standardisation": unit_report,
        "columns": cleaned_df.columns.tolist(),
    }

    print(
        f"{scope} records processed: {len(cleaned_df)}"
    )

    print(
        "Units converted:",
        unit_report["converted_records"],
    )

    print(
        "Unsupported units preserved:",
        unit_report["unsupported_unit_records"],
    )

    return cleaned_df, report


# ============================================================
# UNIFIED QUALITY PROFILE
# ============================================================

def profile_dataset(
    df: pd.DataFrame,
) -> dict:
    """Generate a unified dataset quality profile."""

    if not isinstance(
        df,
        pd.DataFrame,
    ):
        raise TypeError(
            "Input must be a DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Cannot profile an empty dataset."
        )

    column_profiles = {}

    for column in df.columns:

        series = df[column]

        column_profiles[column] = {
            "dtype": str(
                series.dtype
            ),
            "missing_count": int(
                series.isna().sum()
            ),
            "missing_percentage": round(
                float(
                    series.isna().mean() * 100
                ),
                2,
            ),
            "unique_values": int(
                series.nunique(
                    dropna=True
                )
            ),
        }

    numeric_columns = (
        df.select_dtypes(
            include=[np.number]
        ).columns.tolist()
    )

    numeric_summary = {}

    for column in numeric_columns:

        series = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        numeric_summary[column] = {
            "minimum": (
                float(series.min())
                if series.notna().any()
                else None
            ),
            "maximum": (
                float(series.max())
                if series.notna().any()
                else None
            ),
            "mean": (
                float(series.mean())
                if series.notna().any()
                else None
            ),
            "standard_deviation": (
                float(series.std())
                if series.notna().sum() > 1
                else None
            ),
        }

    duplicate_count = int(
        df.duplicated().sum()
    )

    return {
        "generated_at": utc_timestamp(),

        "dataset_records": int(
            len(df)
        ),

        "dataset_columns": int(
            len(df.columns)
        ),

        "duplicate_rows": duplicate_count,

        "total_missing_cells": int(
            df.isna().sum().sum()
        ),

        "overall_missing_percentage": round(
            float(
                df.isna().sum().sum()
                / (len(df) * len(df.columns))
                * 100
            ),
            2,
        ),

        "numeric_columns": numeric_columns,

        "column_profiles": column_profiles,

        "numeric_summary": numeric_summary,

        "data_scope_distribution": (
            df["data_scope"]
            .value_counts(dropna=False)
            .to_dict()
            if "data_scope" in df.columns
            else {}
        ),
    }


# ============================================================
# QUALITY REPORT DISPLAY
# ============================================================

def display_quality_report(
    report: dict,
) -> None:
    """Print a readable unified quality report."""

    print(
        "\nUNIFIED DATA QUALITY REPORT"
    )

    print(
        "=" * 60
    )

    print(
        "Records:",
        report["dataset_records"],
    )

    print(
        "Columns:",
        report["dataset_columns"],
    )

    print(
        "Duplicate rows:",
        report["duplicate_rows"],
    )

    print(
        "Missing cells:",
        report["total_missing_cells"],
    )

    print(
        "Missing percentage:",
        f'{report["overall_missing_percentage"]}%',
    )

    print(
        "\nDATA SCOPE DISTRIBUTION"
    )

    print(
        report["data_scope_distribution"]
    )


# ============================================================
# PIPELINE EXPORT
# ============================================================

def export_pipeline_outputs(
    unified_df: pd.DataFrame,
    quality_report: dict,
    execution_report: dict,
) -> dict:
    """Export unified datasets and pipeline reports."""

    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    PIPELINE_REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    parquet_path = (
        PROCESSED_DATA_DIR
        / f"{UNIFIED_DATASET_NAME}.parquet"
    )

    csv_path = (
        PROCESSED_DATA_DIR
        / f"{UNIFIED_DATASET_NAME}.csv"
    )

    quality_path = (
        PIPELINE_REPORT_DIR
        / "pipeline_quality_report.json"
    )

    execution_path = (
        PIPELINE_REPORT_DIR
        / "pipeline_execution_report.json"
    )

    # --------------------------------------------------------
    # Parquet export
    # --------------------------------------------------------

    temporary_parquet = parquet_path.with_name(
        parquet_path.name + ".tmp"
    )

    unified_df.to_parquet(
        temporary_parquet,
        index=False,
    )

    temporary_parquet.replace(
        parquet_path
    )

    # --------------------------------------------------------
    # CSV export
    # --------------------------------------------------------

    atomic_write_csv(
        unified_df,
        csv_path,
    )

    # --------------------------------------------------------
    # Reports
    # --------------------------------------------------------

    atomic_write_json(
        quality_report,
        quality_path,
    )

    atomic_write_json(
        execution_report,
        execution_path,
    )

    return {
        "parquet": str(parquet_path),
        "csv": str(csv_path),
        "quality_report": str(quality_path),
        "execution_report": str(execution_path),
    }


# ============================================================
# MAIN PIPELINE
# ============================================================

def run_pipeline() -> dict:
    """Execute the complete India and Global data pipeline."""

    start_time = time.perf_counter()

    create_data_directories()

    PIPELINE_REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE DATA ENGINE"
    )

    print(
        "=" * 60
    )

    print(
        "Starting unified processing pipeline..."
    )

    # --------------------------------------------------------
    # Stage 1: India processing
    # --------------------------------------------------------

    india_df, india_report = process_scope(
        INDIA_RAW_DIR,
        "INDIA",
    )

    # --------------------------------------------------------
    # Stage 2: Global processing
    # --------------------------------------------------------

    global_df, global_report = process_scope(
        GLOBAL_RAW_DIR,
        "GLOBAL",
    )

    # --------------------------------------------------------
    # Stage 3: Unified integration
    # --------------------------------------------------------

    print(
        "\nMERGING INDIA AND GLOBAL DATA"
    )

    print(
        "-" * 55
    )

    unified_df = merge_datasets(
        india_df,
        global_df,
    )

    if not isinstance(
        unified_df,
        pd.DataFrame,
    ):
        raise TypeError(
            "Dataset merger did not return a DataFrame."
        )

    if unified_df.empty:
        raise ValueError(
            "Unified dataset is empty."
        )

    print(
        "Unified records:",
        len(unified_df),
    )

    # --------------------------------------------------------
    # Stage 4: Quality profiling
    # --------------------------------------------------------

    print(
        "\nGENERATING QUALITY PROFILE"
    )

    quality_report = profile_dataset(
        unified_df
    )

    display_quality_report(
        quality_report
    )

    # --------------------------------------------------------
    # Stage 5: Execution metadata
    # --------------------------------------------------------

    elapsed_seconds = (
        time.perf_counter()
        - start_time
    )

    execution_report = {
        "pipeline": "INFRAWISE Unified Data Processing Pipeline",

        "status": "COMPLETED",

        "started_at": None,

        "completed_at": utc_timestamp(),

        "execution_seconds": round(
            elapsed_seconds,
            3,
        ),

        "india": india_report,

        "global": global_report,

        "unified_dataset": {
            "records": int(
                len(unified_df)
            ),
            "columns": int(
                len(unified_df.columns)
            ),
            "column_names": (
                unified_df.columns.tolist()
            ),
            "sha256": dataframe_sha256(
                unified_df
            ),
        },

        "quality_summary": {
            "duplicate_rows": (
                quality_report["duplicate_rows"]
            ),
            "missing_cells": (
                quality_report["total_missing_cells"]
            ),
            "missing_percentage": (
                quality_report[
                    "overall_missing_percentage"
                ]
            ),
        },
    }

    # --------------------------------------------------------
    # Stage 6: Export
    # --------------------------------------------------------

    print(
        "\nEXPORTING PIPELINE OUTPUTS"
    )

    output_paths = export_pipeline_outputs(
        unified_df,
        quality_report,
        execution_report,
    )

    execution_report["outputs"] = (
        output_paths
    )

    # Write final execution report with output paths.
    atomic_write_json(
        execution_report,
        PIPELINE_REPORT_DIR
        / "pipeline_execution_report.json",
    )

    # --------------------------------------------------------
    # Completion
    # --------------------------------------------------------

    print(
        "\nPIPELINE COMPLETED"
    )

    print(
        "=" * 60
    )

    print(
        "India records:",
        len(india_df),
    )

    print(
        "Global records:",
        len(global_df),
    )

    print(
        "Unified records:",
        len(unified_df),
    )

    print(
        "Execution time:",
        round(elapsed_seconds, 3),
        "seconds",
    )

    print(
        "\nOUTPUT FILES"
    )

    for name, path in output_paths.items():

        print(
            f"{name}: {path}"
        )

    return {
        "status": "COMPLETED",
        "unified_dataset": unified_df,
        "quality_report": quality_report,
        "execution_report": execution_report,
        "outputs": output_paths,
    }


# ============================================================
# EXECUTION
# ============================================================

if __name__ == "__main__":

    results = run_pipeline()

    print(
        "\nINFRAWISE PIPELINE EXECUTION FINISHED"
    )

    print(
        "Status:",
        results["status"],
    )
