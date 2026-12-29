"""
INFRAWISE — Data Cleaning and Standardisation Engine

Responsibilities:
- Standardise column names.
- Resolve duplicate column names.
- Remove completely empty rows and columns.
- Remove duplicate records.
- Trim text values.
- Convert safely identifiable numeric columns.
- Generate cleaning statistics.
- Save processed datasets atomically in Parquet format.
"""

import os
import re
from pathlib import Path
from typing import Any

import pandas as pd


# ---------------------------------------------------------
# COLUMN STANDARDISATION
# ---------------------------------------------------------

def standardise_column_names(
    df: pd.DataFrame
) -> pd.DataFrame:
    """
    Convert column names into unique snake_case names.

    Example:
        "State Name" -> "state_name"
        "Generation (GWh)" -> "generation_gwh"
    """

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    df = df.copy()

    standardised_names = []
    used_names = set()

    for column in df.columns:

        name = str(column).strip().lower()

        name = re.sub(
            r"[^a-zA-Z0-9]+",
            "_",
            name
        )

        name = re.sub(
            r"_+",
            "_",
            name
        ).strip("_")

        if not name:
            name = "unnamed_column"

        original_name = name
        counter = 2

        while name in used_names:
            name = f"{original_name}_{counter}"
            counter += 1

        used_names.add(name)
        standardised_names.append(name)

    df.columns = standardised_names

    return df


# ---------------------------------------------------------
# TEXT CLEANING
# ---------------------------------------------------------

def clean_text_values(
    df: pd.DataFrame
) -> pd.DataFrame:
    """Trim whitespace and standardise empty text values."""

    df = df.copy()

    text_columns = df.select_dtypes(
        include=["object", "string"]
    ).columns

    for column in text_columns:

        df[column] = df[column].map(
            lambda value: (
                value.strip()
                if isinstance(value, str)
                else value
            )
        )

        df[column] = df[column].replace(
            r"^\s*$",
            pd.NA,
            regex=True
        )

    return df


# ---------------------------------------------------------
# NUMERIC TYPE CONVERSION
# ---------------------------------------------------------

def is_identifier_column(
    column_name: str
) -> bool:
    """
    Identify columns that should not be automatically
    converted into numeric values.

    This protects identifiers, codes, phone numbers,
    postal codes and similar fields.
    """

    protected_terms = (
        "id",
        "code",
        "phone",
        "mobile",
        "postal",
        "pincode",
        "pin_code",
        "zip",
        "account",
        "registration",
        "identifier",
    )

    name = str(column_name).lower()

    tokens = set(name.split("_"))

    return any(
        term in tokens or name == term
        for term in protected_terms
    )


def convert_numeric_columns(
    df: pd.DataFrame
) -> pd.DataFrame:
    """
    Convert object columns to numeric only when every
    non-empty value can be converted safely.

    Identifier-like columns are preserved as text.
    """

    df = df.copy()

    for column in df.columns:

        if is_identifier_column(column):
            continue

        if not (
            pd.api.types.is_object_dtype(df[column])
            or pd.api.types.is_string_dtype(df[column])
        ):
            continue

        non_empty = df[column].notna()

        if not non_empty.any():
            continue

        converted = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        if converted[non_empty].notna().all():
            df[column] = converted

    return df


# ---------------------------------------------------------
# DATASET CLEANING
# ---------------------------------------------------------

def clean_dataset(
    df: pd.DataFrame
) -> pd.DataFrame:
    """
    Clean and standardise an incoming dataset.

    Returns:
        Cleaned pandas DataFrame.
    """

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "clean_dataset expects a pandas DataFrame."
        )

    if df.empty:
        print("\nINFRAWISE | DATA CLEANING ENGINE")
        print("=" * 50)
        print("Input dataset is empty.")
        return df.copy()

    print("\nINFRAWISE | DATA CLEANING ENGINE")
    print("=" * 50)

    original_rows = len(df)
    original_columns = len(df.columns)

    original_missing_values = int(
        df.isna().sum().sum()
    )

    # 1. Standardise column names.
    df = standardise_column_names(df)

    # 2. Remove completely empty rows.
    before_empty_rows = len(df)

    df = df.dropna(
        axis=0,
        how="all"
    )

    empty_rows_removed = (
        before_empty_rows - len(df)
    )

    # 3. Remove completely empty columns.
    before_empty_columns = len(df.columns)

    df = df.dropna(
        axis=1,
        how="all"
    )

    empty_columns_removed = (
        before_empty_columns - len(df.columns)
    )

    # 4. Clean text values.
    df = clean_text_values(df)

    # 5. Remove duplicates.
    before_duplicates = len(df)

    df = df.drop_duplicates()

    duplicates_removed = (
        before_duplicates - len(df)
    )

    # 6. Convert appropriate numeric columns.
    df = convert_numeric_columns(df)

    # 7. Reset row index.
    df = df.reset_index(drop=True)

    final_missing_values = int(
        df.isna().sum().sum()
    )

    removed_rows = (
        original_rows - len(df)
    )

    print("\nCLEANING SUMMARY")
    print("-" * 50)

    print(
        f"Original rows:             {original_rows:,}"
    )

    print(
        f"Final rows:                {len(df):,}"
    )

    print(
        f"Rows removed:              {removed_rows:,}"
    )

    print(
        f"Empty rows removed:        {empty_rows_removed:,}"
    )

    print(
        f"Duplicate rows removed:    {duplicates_removed:,}"
    )

    print(
        f"Original columns:          {original_columns:,}"
    )

    print(
        f"Final columns:             {len(df.columns):,}"
    )

    print(
        f"Empty columns removed:     {empty_columns_removed:,}"
    )

    print(
        f"Missing values before:     {original_missing_values:,}"
    )

    print(
        f"Missing values after:      {final_missing_values:,}"
    )

    print("\nCLEANING COMPLETED")

    return df


# ---------------------------------------------------------
# CLEANING PROFILE
# ---------------------------------------------------------

def get_cleaning_summary(
    original_df: pd.DataFrame,
    cleaned_df: pd.DataFrame
) -> dict[str, Any]:
    """
    Generate a structured summary comparing the original
    and cleaned datasets.
    """

    if not isinstance(original_df, pd.DataFrame):
        raise TypeError(
            "original_df must be a pandas DataFrame."
        )

    if not isinstance(cleaned_df, pd.DataFrame):
        raise TypeError(
            "cleaned_df must be a pandas DataFrame."
        )

    original_rows = len(original_df)
    cleaned_rows = len(cleaned_df)

    original_columns = len(original_df.columns)
    cleaned_columns = len(cleaned_df.columns)

    removed_rows = original_rows - cleaned_rows
    removed_columns = original_columns - cleaned_columns

    return {
        "original_rows": original_rows,
        "cleaned_rows": cleaned_rows,
        "rows_removed": removed_rows,
        "original_columns": original_columns,
        "cleaned_columns": cleaned_columns,
        "columns_removed": removed_columns,
        "original_missing_values": int(
            original_df.isna().sum().sum()
        ),
        "cleaned_missing_values": int(
            cleaned_df.isna().sum().sum()
        ),
        "duplicate_rows_remaining": int(
            cleaned_df.duplicated().sum()
        ),
        "cleaning_completed": True,
    }


# ---------------------------------------------------------
# PARQUET EXPORT
# ---------------------------------------------------------

def save_cleaned_dataset(
    df: pd.DataFrame,
    output_path: str
) -> None:
    """
    Save cleaned data as Parquet.

    Uses a temporary file and atomic replacement to
    reduce the risk of leaving a partially written file.
    """

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "save_cleaned_dataset expects a pandas DataFrame."
        )

    destination = Path(output_path).expanduser()

    if destination.suffix.lower() != ".parquet":
        raise ValueError(
            "Output file must have a .parquet extension."
        )

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = destination.with_name(
        f".{destination.stem}.temporary.parquet"
    )

    try:

        df.to_parquet(
            temporary_path,
            index=False
        )

        os.replace(
            temporary_path,
            destination
        )

    except Exception:

        if temporary_path.exists():
            temporary_path.unlink()

        raise

    print(
        f"\nSaved processed dataset: {destination}"
    )


# ---------------------------------------------------------
# MODULE EXECUTION
# ---------------------------------------------------------

if __name__ == "__main__":

    sample = pd.DataFrame({

        "State Name": [
            "Uttar Pradesh",
            "Maharashtra",
            "Uttar Pradesh",
            "  Gujarat  ",
        ],

        "Electricity Generation (GWh)": [
            "1200",
            "1800",
            "1200",
            "950",
        ],

        "Year": [
            2025,
            2025,
            2025,
            2025,
        ],

        "Station ID": [
            "001",
            "002",
            "001",
            "003",
        ],

    })

    cleaned = clean_dataset(sample)

    print("\nCLEANED PREVIEW")
    print("-" * 50)

    print(
        cleaned.to_string(index=False)
    )

    print("\nCLEANING PROFILE")
    print("-" * 50)

    summary = get_cleaning_summary(
        sample,
        cleaned
    )

    for key, value in summary.items():
        print(f"{key}: {value}")