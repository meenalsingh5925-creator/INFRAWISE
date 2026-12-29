
"""
INFRAWISE — Data Quality Profiling Engine

Evaluates dataset completeness, consistency,
duplicates, data types and numeric ranges.
"""

import pandas as pd


def profile_dataset(df: pd.DataFrame) -> dict:
    """Generate a structured data quality report."""

    if df.empty:
        raise ValueError("Cannot profile an empty dataset.")

    total_rows = len(df)
    total_columns = len(df.columns)
    total_cells = total_rows * total_columns

    missing_by_column = df.isna().sum()
    duplicate_rows = int(df.duplicated().sum())

    missing_cells = int(missing_by_column.sum())

    completeness = (
        100 * (total_cells - missing_cells) / total_cells
        if total_cells else 0
    )

    column_profiles = {}

    for column in df.columns:
        series = df[column]

        profile = {
            "data_type": str(series.dtype),
            "missing_values": int(series.isna().sum()),
            "missing_percentage": round(
                series.isna().mean() * 100, 2
            ),
            "unique_values": int(series.nunique(dropna=True)),
        }

        if pd.api.types.is_numeric_dtype(series):
            profile["minimum"] = (
                float(series.min())
                if series.notna().any()
                else None
            )
            profile["maximum"] = (
                float(series.max())
                if series.notna().any()
                else None
            )
            profile["mean"] = (
                float(series.mean())
                if series.notna().any()
                else None
            )

        column_profiles[str(column)] = profile

    report = {
        "total_rows": total_rows,
        "total_columns": total_columns,
        "total_cells": total_cells,
        "missing_cells": missing_cells,
        "duplicate_rows": duplicate_rows,
        "completeness_percentage": round(completeness, 2),
        "columns": column_profiles,
    }

    return report


def display_quality_report(report: dict):
    """Display the quality report."""

    print("\nINFRAWISE | DATA QUALITY REPORT")
    print("=" * 50)

    print(f"Total rows: {report['total_rows']:,}")
    print(f"Total columns: {report['total_columns']}")
    print(f"Missing cells: {report['missing_cells']:,}")
    print(f"Duplicate rows: {report['duplicate_rows']:,}")

    print(
        f"Data completeness: "
        f"{report['completeness_percentage']}%"
    )

    print("\nCOLUMN-LEVEL ANALYSIS")
    print("-" * 50)

    for column, details in report["columns"].items():
        print(f"\nColumn: {column}")
        print(f"Type: {details['data_type']}")
        print(f"Missing: {details['missing_values']}")
        print(f"Unique values: {details['unique_values']}")

        if "minimum" in details:
            print(f"Minimum: {details['minimum']}")
            print(f"Maximum: {details['maximum']}")
            print(f"Mean: {details['mean']}")


if __name__ == "__main__":

    sample_data = pd.DataFrame({
        "country": ["India", "India", "Germany", "France", None],
        "year": [2024, 2025, 2024, 2025, 2025],
        "generation_gwh": [1800.5, 1900.2, 1500.0, None, 1200.0],
    })

    report = profile_dataset(sample_data)

    display_quality_report(report)

    print("\nDATA QUALITY PROFILING COMPLETED")
