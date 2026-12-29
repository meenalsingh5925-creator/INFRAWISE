
"""
INFRAWISE | DATA QUALITY RULES ENGINE

Centralized quality checks for standardized electricity datasets.

Checks:
- Required schema
- Missing and blank values
- Country and source identification
- Year validity
- Numeric and finite measurements
- Physical measurement constraints
- Data scope validity
- Duplicate records

This module flags quality issues without modifying source data.
"""

import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

REQUIRED_COLUMNS = [
    "country",
    "year",
    "metric",
    "value",
    "unit",
    "source_id",
    "data_scope",
]

VALID_DATA_SCOPES = {
    "INDIA",
    "GLOBAL",
}

PHYSICAL_METRICS = {
    "electricity_generation",
    "electricity_consumption",
    "installed_capacity",
    "electricity_demand",
    "energy_requirement",
    "energy_supplied",
    "peak_demand",
    "peak_met",
    "renewable_generation",
    "non_renewable_generation",
}

MIN_VALID_YEAR = 1900
MAX_VALID_YEAR = 2100


# ============================================================
# NORMALIZATION HELPERS
# ============================================================

def _normalized_text(series: pd.Series) -> pd.Series:
    """Return trimmed, lowercase text for comparisons."""

    return (
        series.astype("string")
        .str.strip()
        .str.lower()
    )


def _has_nonblank_values(series: pd.Series) -> bool:
    """Check that all values are present and nonblank."""

    values = series.astype("string").str.strip()

    return bool(
        series.notna().all()
        and values.ne("").all()
        and values.notna().all()
    )


# ============================================================
# SCHEMA VALIDATION
# ============================================================

def validate_required_columns(df: pd.DataFrame) -> list:
    """Return required columns missing from the dataset."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    return [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]


# ============================================================
# QUALITY RULES
# ============================================================

def run_quality_rules(df: pd.DataFrame) -> dict:
    """Run automated quality checks on electricity records."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if df.empty:
        raise ValueError("Dataset is empty.")

    results = {
        "dataset_rows": int(len(df)),
        "dataset_columns": int(len(df.columns)),
    }

    missing_columns = validate_required_columns(df)

    results["missing_required_columns"] = missing_columns

    if missing_columns:
        results["status"] = "FAILED"
        results["checks"] = {}
        results["failed_checks"] = [
            "required_schema_available"
        ]
        results["quality_statistics"] = {}
        return results

    checks = {}

    # --------------------------------------------------------
    # 1. Required field completeness
    # --------------------------------------------------------

    required_missing = df[REQUIRED_COLUMNS].isna().sum()

    blank_counts = {}

    for column in [
        "country",
        "metric",
        "unit",
        "source_id",
        "data_scope",
    ]:
        blank_counts[column] = int(
            df[column]
            .astype("string")
            .str.strip()
            .eq("")
            .sum()
        )

    total_missing = int(required_missing.sum())
    total_blank = int(sum(blank_counts.values()))

    checks["required_fields_complete"] = (
        total_missing == 0
        and total_blank == 0
    )

    # --------------------------------------------------------
    # 2. Country validation
    # --------------------------------------------------------

    checks["country_names_present"] = (
        _has_nonblank_values(df["country"])
    )

    # --------------------------------------------------------
    # 3. Metric validation
    # --------------------------------------------------------

    checks["metric_names_present"] = (
        _has_nonblank_values(df["metric"])
    )

    # --------------------------------------------------------
    # 4. Unit validation
    # --------------------------------------------------------

    checks["measurement_units_present"] = (
        _has_nonblank_values(df["unit"])
    )

    # --------------------------------------------------------
    # 5. Year validation
    # --------------------------------------------------------

    years = pd.to_numeric(
        df["year"],
        errors="coerce",
    )

    valid_years = (
        years.notna()
        & np.isfinite(years)
        & years.between(
            MIN_VALID_YEAR,
            MAX_VALID_YEAR,
        )
        & years.mod(1).eq(0)
    )

    checks["valid_years"] = bool(
        valid_years.all()
    )

    # --------------------------------------------------------
    # 6. Numeric measurement validation
    # --------------------------------------------------------

    values = pd.to_numeric(
        df["value"],
        errors="coerce",
    )

    numeric_values = values.notna()

    checks["numeric_measurements"] = bool(
        numeric_values.all()
    )

    finite_mask = pd.Series(
        np.isfinite(
            values.to_numpy(dtype=float, na_value=np.nan)
        ),
        index=df.index,
    )

    checks["finite_measurements"] = bool(
        finite_mask.all()
    )

    # --------------------------------------------------------
    # 7. Non-negative physical measurements
    # --------------------------------------------------------

    metric_names = _normalized_text(df["metric"])

    physical_mask = metric_names.isin(
        PHYSICAL_METRICS
    )

    physical_values = values[physical_mask]

    checks["non_negative_physical_values"] = bool(
        physical_values.notna().all()
        and physical_values.ge(0).all()
    )

    # --------------------------------------------------------
    # 8. Scope validation
    # --------------------------------------------------------

    scopes = (
        df["data_scope"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    checks["valid_data_scope"] = bool(
        scopes.isin(VALID_DATA_SCOPES).all()
    )

    # --------------------------------------------------------
    # 9. Source identification
    # --------------------------------------------------------

    checks["source_ids_present"] = (
        _has_nonblank_values(df["source_id"])
    )

    # --------------------------------------------------------
    # 10. Duplicate detection
    # --------------------------------------------------------

    duplicate_count = int(
        df.duplicated().sum()
    )

    checks["no_duplicate_records"] = (
        duplicate_count == 0
    )

    # --------------------------------------------------------
    # 11. Measurement validity
    # --------------------------------------------------------

    valid_measurement_mask = (
        numeric_values
        & finite_mask
    )

    checks["measurement_values_valid"] = bool(
        valid_measurement_mask.all()
    )

    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    failed_checks = [
        name
        for name, passed in checks.items()
        if not passed
    ]

    results["checks"] = checks
    results["failed_checks"] = failed_checks

    results["quality_statistics"] = {
        "missing_required_values": total_missing,
        "blank_required_text_values": total_blank,
        "blank_values_by_column": blank_counts,
        "invalid_year_records": int(
            (~valid_years).sum()
        ),
        "invalid_numeric_records": int(
            (~numeric_values).sum()
        ),
        "non_finite_measurements": int(
            (~finite_mask).sum()
        ),
        "negative_physical_measurements": int(
            (
                physical_mask
                & values.lt(0)
            ).sum()
        ),
        "invalid_scope_records": int(
            (~scopes.isin(VALID_DATA_SCOPES)).sum()
        ),
        "duplicate_records": duplicate_count,
        "physical_metric_records": int(
            physical_mask.sum()
        ),
    }

    results["status"] = (
        "PASSED"
        if not failed_checks
        else "FAILED"
    )

    return results


# ============================================================
# DISPLAY
# ============================================================

def display_quality_results(results: dict):
    """Print a readable quality audit."""

    print("\nINFRAWISE | QUALITY RULES ENGINE")
    print("=" * 60)

    print(
        "Records:",
        results.get("dataset_rows", 0),
    )

    print(
        "Columns:",
        results.get("dataset_columns", 0),
    )

    print("\nQUALITY CHECKS")
    print("-" * 60)

    for name, passed in results.get("checks", {}).items():
        status = "PASS" if passed else "FAIL"

        print(f"{name:<40} {status}")

    missing_columns = results.get(
        "missing_required_columns",
        [],
    )

    if missing_columns:
        print("\nMissing required columns:")
        for column in missing_columns:
            print(f"- {column}")

    print("\nQUALITY STATISTICS")
    print("-" * 60)

    for name, value in results.get(
        "quality_statistics",
        {},
    ).items():
        print(f"{name:<40} {value}")

    print("\nFAILED CHECKS")

    failed_checks = results.get(
        "failed_checks",
        [],
    )

    if failed_checks:
        for name in failed_checks:
            print(f"- {name}")
    else:
        print("None")

    print("\nOVERALL STATUS:", results["status"])
    print("=" * 60)


# ============================================================
# LOCAL SAMPLE
# ============================================================

if __name__ == "__main__":

    sample = pd.DataFrame([
        {
            "country": "India",
            "year": 2025,
            "metric": "electricity_generation",
            "value": 100.0,
            "unit": "GWh",
            "source_id": "TEST_IND",
            "data_scope": "INDIA",
        },
        {
            "country": "Germany",
            "year": 2025,
            "metric": "electricity_generation",
            "value": 200.0,
            "unit": "GWh",
            "source_id": "TEST_GLOBAL",
            "data_scope": "GLOBAL",
        },
    ])

    result = run_quality_rules(sample)

    display_quality_results(result)

    print("\nQUALITY RULES ENGINE READY")
