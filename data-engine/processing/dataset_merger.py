"""
INFRAWISE — Unified Electricity Dataset Merger

Combines validated India and global electricity datasets
into a common analytical structure.

Important:
- Preserves source provenance.
- Validates dataset scopes.
- Checks required fields.
- Prevents accidental duplicate records.
- Maintains consistent data types.
- Saves output atomically.
"""

import os
from pathlib import Path
from typing import Any

import pandas as pd

from processing.data_cleaner import standardise_column_names


# ---------------------------------------------------------
# PATH CONFIGURATION
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = BASE_DIR / "data" / "processed"

OUTPUT_FILE = (
    OUTPUT_DIR
    / "unified_electricity_dataset.parquet"
)


# ---------------------------------------------------------
# DATA CONTRACT
# ---------------------------------------------------------

REQUIRED_COLUMNS = {
    "country",
    "year",
    "metric",
    "value",
    "unit",
    "source_id",
    "data_scope",
}

OPTIONAL_COLUMNS = {
    "region",
    "state",
    "source_name",
    "observation_date",
    "frequency",
    "record_id",
}


# ---------------------------------------------------------
# INPUT VALIDATION
# ---------------------------------------------------------

def validate_dataframe(
    df: pd.DataFrame,
    dataset_name: str
) -> None:
    """Validate the incoming dataset."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            f"{dataset_name} must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            f"{dataset_name} is empty."
        )

    missing = REQUIRED_COLUMNS - set(df.columns)

    if missing:
        raise ValueError(
            f"{dataset_name} is missing required columns: "
            f"{sorted(missing)}"
        )

    for column in (
        "country",
        "metric",
        "unit",
        "source_id",
        "data_scope",
    ):

        if df[column].isna().any():
            raise ValueError(
                f"{dataset_name} contains missing values "
                f"in required field '{column}'."
            )

    if df["country"].astype(str).str.strip().eq("").any():
        raise ValueError(
            f"{dataset_name} contains empty country values."
        )

    if df["metric"].astype(str).str.strip().eq("").any():
        raise ValueError(
            f"{dataset_name} contains empty metric values."
        )


# ---------------------------------------------------------
# SCOPE VALIDATION
# ---------------------------------------------------------

def validate_scope(
    df: pd.DataFrame,
    expected_scope: str
) -> None:
    """Ensure that a dataset contains only its expected scope."""

    if "data_scope" not in df.columns:
        raise ValueError(
            "Dataset is missing the required 'data_scope' column."
        )

    expected_scope = expected_scope.strip().upper()

    scopes = (
        df["data_scope"]
        .dropna()
        .astype(str)
        .str.strip()
        .str.upper()
        .unique()
    )

    if len(scopes) == 0:
        raise ValueError(
            "Dataset contains no valid data_scope values."
        )

    invalid_scopes = [
        scope
        for scope in scopes
        if scope != expected_scope
    ]

    if invalid_scopes:
        raise ValueError(
            f"Expected only {expected_scope} records, "
            f"but found: {invalid_scopes}"
        )


# ---------------------------------------------------------
# DATA STANDARDISATION
# ---------------------------------------------------------

def standardise_dataset(
    df: pd.DataFrame
) -> pd.DataFrame:
    """Standardise column names and common text fields."""

    result = standardise_column_names(df)

    result = result.copy()

    text_columns = [
        "country",
        "metric",
        "unit",
        "source_id",
        "data_scope",
        "region",
        "state",
        "source_name",
        "frequency",
    ]

    for column in text_columns:

        if column in result.columns:

            result[column] = (
                result[column]
                .astype("string")
                .str.strip()
            )

    if "data_scope" in result.columns:

        result["data_scope"] = (
            result["data_scope"]
            .str.upper()
        )

    if "country" in result.columns:

        result["country"] = (
            result["country"]
            .str.strip()
        )

    return result


# ---------------------------------------------------------
# TYPE NORMALISATION
# ---------------------------------------------------------

def normalise_data_types(
    df: pd.DataFrame
) -> pd.DataFrame:
    """Convert common analytical fields to consistent types."""

    result = df.copy()

    result["year"] = pd.to_numeric(
        result["year"],
        errors="coerce"
    ).astype("Int64")

    result["value"] = pd.to_numeric(
        result["value"],
        errors="coerce"
    )

    if result["year"].isna().any():
        raise ValueError(
            "Year column contains invalid or missing values."
        )

    if result["value"].isna().any():
        raise ValueError(
            "Value column contains invalid or missing values."
        )

    if "observation_date" in result.columns:

        result["observation_date"] = pd.to_datetime(
            result["observation_date"],
            errors="coerce"
        )

    return result


# ---------------------------------------------------------
# DATASET MERGING
# ---------------------------------------------------------

def merge_datasets(
    india_df: pd.DataFrame,
    global_df: pd.DataFrame
) -> pd.DataFrame:
    """
    Combine India and global electricity datasets.

    Existing function interface is preserved.
    """

    print("\nINFRAWISE | UNIFIED DATASET MERGER")
    print("=" * 55)

    # Validate input types and non-empty data.
    validate_dataframe(
        india_df,
        "India dataset"
    )

    validate_dataframe(
        global_df,
        "Global dataset"
    )

    # Standardise both datasets.
    india = standardise_dataset(india_df)

    global_data = standardise_dataset(global_df)

    # Validate their respective scopes.
    validate_scope(
        india,
        "INDIA"
    )

    validate_scope(
        global_data,
        "GLOBAL"
    )

    # Validate required fields after standardisation.
    validate_dataframe(
        india,
        "Standardised India dataset"
    )

    validate_dataframe(
        global_data,
        "Standardised global dataset"
    )

    # Align schemas without discarding optional fields.
    unified = pd.concat(
        [india, global_data],
        ignore_index=True,
        sort=False
    )

    original_count = len(unified)

    # Remove exact duplicate records.
    unified = unified.drop_duplicates()

    duplicates_removed = (
        original_count - len(unified)
    )

    # Normalise common data types.
    unified = normalise_data_types(unified)

    # Sort only when all required sort columns exist.
    unified = unified.sort_values(
        by=[
            "country",
            "year",
            "metric",
        ],
        na_position="last"
    ).reset_index(drop=True)

    # Report merge statistics.
    print("\nMERGE SUMMARY")
    print("-" * 55)

    print(
        f"India records:       {len(india):,}"
    )

    print(
        f"Global records:      {len(global_data):,}"
    )

    print(
        f"Combined records:    {original_count:,}"
    )

    print(
        f"Duplicates removed:  {duplicates_removed:,}"
    )

    print(
        f"Final records:       {len(unified):,}"
    )

    print(
        f"Final columns:       {len(unified.columns):,}"
    )

    print("\nSCOPE DISTRIBUTION")

    print(
        unified["data_scope"]
        .value_counts()
        .to_string()
    )

    print("\nDATASET MERGING COMPLETED")

    return unified


# ---------------------------------------------------------
# MERGE SUMMARY
# ---------------------------------------------------------

def get_merge_summary(
    df: pd.DataFrame
) -> dict[str, Any]:
    """Generate a structured summary of the unified dataset."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Input must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Cannot generate summary for an empty dataset."
        )

    return {
        "total_records": int(len(df)),
        "total_columns": int(len(df.columns)),
        "unique_countries": int(
            df["country"].nunique()
        ),
        "unique_metrics": int(
            df["metric"].nunique()
        ),
        "unique_sources": int(
            df["source_id"].nunique()
        ),
        "scope_distribution": {
            str(key): int(value)
            for key, value in (
                df["data_scope"]
                .value_counts()
                .items()
            )
        },
        "year_range": {
            "minimum": int(df["year"].min()),
            "maximum": int(df["year"].max()),
        },
        "duplicate_records": int(
            df.duplicated().sum()
        ),
    }


# ---------------------------------------------------------
# PARQUET EXPORT
# ---------------------------------------------------------

def save_unified_dataset(
    df: pd.DataFrame
) -> Path:
    """Save the merged dataset atomically as Parquet."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Expected a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Cannot save an empty unified dataset."
        )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_file = OUTPUT_DIR / (
        ".unified_electricity_dataset.temporary.parquet"
    )

    try:

        df.to_parquet(
            temporary_file,
            index=False
        )

        os.replace(
            temporary_file,
            OUTPUT_FILE
        )

    except Exception:

        if temporary_file.exists():
            temporary_file.unlink()

        raise

    print(
        f"\nUnified dataset saved: {OUTPUT_FILE}"
    )

    return OUTPUT_FILE


# ---------------------------------------------------------
# MODULE EXECUTION
# ---------------------------------------------------------

if __name__ == "__main__":

    # Synthetic records are used only for demonstration.
    # They are not real electricity measurements.

    india_sample = pd.DataFrame([
        {
            "country": "India",
            "year": 2025,
            "metric": "electricity_generation",
            "value": 100.0,
            "unit": "GWh",
            "source_id": "TEST_IND",
            "data_scope": "INDIA",
        }
    ])

    global_sample = pd.DataFrame([
        {
            "country": "Germany",
            "year": 2025,
            "metric": "electricity_generation",
            "value": 200.0,
            "unit": "GWh",
            "source_id": "TEST_GLOBAL",
            "data_scope": "GLOBAL",
        }
    ])

    unified = merge_datasets(
        india_sample,
        global_sample
    )

    print("\nUNIFIED DATASET PREVIEW")
    print("-" * 55)

    print(
        unified.to_string(index=False)
    )

    print("\nMERGE PROFILE")
    print("-" * 55)

    summary = get_merge_summary(unified)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nDEMONSTRATION COMPLETED")