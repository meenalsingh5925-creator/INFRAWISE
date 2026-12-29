
"""
INFRAWISE — Reliability Metrics Engine
======================================

Calculates distribution reliability indicators:

- SAIDI: System Average Interruption Duration Index
- SAIFI: System Average Interruption Frequency Index
- CAIDI: Customer Average Interruption Duration Index

Input:
One row per outage event.

Important:
These calculations require event-level outage data.
They must not be interpreted as measured national grid
reliability when event-level outage records are unavailable.

Definitions:
SAIDI = Customer interruption minutes / Customers served

SAIFI = Customer interruptions / Customers served

CAIDI = Customer interruption minutes / Customer interruptions
"""

from __future__ import annotations

import json

from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

REQUIRED_COLUMNS = [
    "region",
    "period",
    "customers_served",
    "customers_interrupted",
    "duration_minutes",
]

NUMERIC_COLUMNS = [
    "customers_served",
    "customers_interrupted",
    "duration_minutes",
]

GROUP_COLUMNS = [
    "region",
    "period",
]

METRIC_COLUMNS = [
    "SAIDI_minutes",
    "SAIFI",
    "CAIDI_minutes",
]


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def safe_number(value):
    """Convert a numeric value to a JSON-safe Python number."""

    if pd.isna(value):
        return None

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


# ============================================================
# VALIDATION
# ============================================================

def validate_outage_data(
    df: pd.DataFrame,
) -> dict:
    """
    Validate outage-event data without modifying the input.

    Returns a validation summary.

    Raises ValueError for invalid structural or numeric data.
    """

    if not isinstance(
        df,
        pd.DataFrame,
    ):
        raise TypeError(
            "Outage data must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Outage dataset is empty."
        )

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    if df.columns.duplicated().any():
        raise ValueError(
            "Duplicate column names are not allowed."
        )

    working = df.copy()

    # --------------------------------------------------------
    # Region and period
    # --------------------------------------------------------

    for column in GROUP_COLUMNS:

        working[column] = (
            working[column]
            .astype("string")
            .str.strip()
        )

        if working[column].isna().any():
            raise ValueError(
                f"{column} contains missing values."
            )

        if working[column].eq("").any():
            raise ValueError(
                f"{column} contains blank values."
            )

    # --------------------------------------------------------
    # Numeric fields
    # --------------------------------------------------------

    for column in NUMERIC_COLUMNS:

        working[column] = pd.to_numeric(
            working[column],
            errors="coerce",
        )

        if working[column].isna().any():
            raise ValueError(
                f"Invalid or missing numeric values in {column}."
            )

        if not np.isfinite(
            working[column].to_numpy(
                dtype=float
            )
        ).all():

            raise ValueError(
                f"Non-finite values in {column}."
            )

        if (
            working[column] < 0
        ).any():

            raise ValueError(
                f"Negative values are not allowed in {column}."
            )

    # --------------------------------------------------------
    # Logical checks
    # --------------------------------------------------------

    if (
        working["customers_served"] <= 0
    ).any():

        raise ValueError(
            "customers_served must be greater than zero."
        )

    if (
        working["customers_interrupted"]
        > working["customers_served"]
    ).any():

        raise ValueError(
            "Interrupted customers cannot exceed customers served."
        )

    # --------------------------------------------------------
    # Validation summary
    # --------------------------------------------------------

    return {
        "status": "VALID",
        "records": int(len(working)),
        "regions": int(
            working["region"].nunique()
        ),
        "periods": int(
            working["period"].nunique()
        ),
        "duplicate_rows": int(
            working.duplicated().sum()
        ),
        "zero_interruption_events": int(
            (
                working["customers_interrupted"] == 0
            ).sum()
        ),
        "zero_duration_events": int(
            (
                working["duration_minutes"] == 0
            ).sum()
        ),
        "validated_at": utc_timestamp(),
    }


# ============================================================
# CORE RELIABILITY METRICS
# ============================================================

def calculate_reliability_metrics(
    outage_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate SAIDI, SAIFI and CAIDI by region and period.

    Assumption:
    customers_served represents the customer population
    for the region and reporting period.

    Multiple events in a group use the maximum reported
    customers_served value to avoid adding the same
    customer population repeatedly.

    IMPORTANT:
    Customer interruption counts are summed across events.
    The input must represent interruption events consistently.
    """

    validation = validate_outage_data(
        outage_df
    )

    df = outage_df.copy()

    # --------------------------------------------------------
    # Normalize input
    # --------------------------------------------------------

    df["region"] = (
        df["region"]
        .astype(str)
        .str.strip()
    )

    df["period"] = (
        df["period"]
        .astype(str)
        .str.strip()
    )

    for column in NUMERIC_COLUMNS:

        df[column] = pd.to_numeric(
            df[column],
            errors="raise",
        )

    # --------------------------------------------------------
    # Event-level interruption minutes
    # --------------------------------------------------------

    df["customer_interruption_minutes"] = (
        df["customers_interrupted"]
        * df["duration_minutes"]
    )

    # --------------------------------------------------------
    # Regional aggregation
    # --------------------------------------------------------

    grouped = df.groupby(
        GROUP_COLUMNS,
        as_index=False,
        dropna=False,
    ).agg(
        customers_served=(
            "customers_served",
            "max",
        ),

        customer_interruptions=(
            "customers_interrupted",
            "sum",
        ),

        total_customer_interruption_minutes=(
            "customer_interruption_minutes",
            "sum",
        ),

        outage_events=(
            "duration_minutes",
            "count",
        ),

        zero_interruption_events=(
            "customers_interrupted",
            lambda series: int(
                (series == 0).sum()
            ),
        ),

        total_outage_duration_minutes=(
            "duration_minutes",
            "sum",
        ),
    )

    # --------------------------------------------------------
    # SAIDI
    # --------------------------------------------------------

    grouped["SAIDI_minutes"] = (
        grouped[
            "total_customer_interruption_minutes"
        ]
        / grouped["customers_served"]
    )

    # --------------------------------------------------------
    # SAIFI
    # --------------------------------------------------------

    grouped["SAIFI"] = (
        grouped["customer_interruptions"]
        / grouped["customers_served"]
    )

    # --------------------------------------------------------
    # CAIDI
    # --------------------------------------------------------

    grouped["CAIDI_minutes"] = np.where(
        grouped["customer_interruptions"] > 0,

        (
            grouped[
                "total_customer_interruption_minutes"
            ]
            / grouped["customer_interruptions"]
        ),

        np.nan,
    )

    # --------------------------------------------------------
    # Additional indicators
    # --------------------------------------------------------

    grouped["outage_events_per_10000_customers"] = (
        grouped["outage_events"]
        / grouped["customers_served"]
        * 10000
    )

    grouped["interruption_customers_per_10000"] = (
        grouped["customer_interruptions"]
        / grouped["customers_served"]
        * 10000
    )

    grouped["reliability_status"] = np.where(
        grouped["customer_interruptions"] > 0,
        "INTERRUPTIONS_RECORDED",
        "NO_INTERRUPTION_RECORDED",
    )

    grouped["metric_basis"] = (
        "EVENT_LEVEL_CUSTOMER_INTERRUPTION_DATA"
    )

    grouped["validation_status"] = (
        validation["status"]
    )

    # --------------------------------------------------------
    # Sort and return
    # --------------------------------------------------------

    grouped = grouped.sort_values(
        ["region", "period"],
        kind="stable",
    ).reset_index(
        drop=True
    )

    return grouped


# ============================================================
# REGIONAL SUMMARY
# ============================================================

def calculate_regional_summary(
    results: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate aggregated reliability indicators by region.

    Period-level customer populations are not added together.
    The maximum reported customer population is used.

    This summary assumes the supplied periods are comparable.
    """

    required = [
        "region",
        "customers_served",
        "customer_interruptions",
        "total_customer_interruption_minutes",
        "outage_events",
    ]

    missing = [
        column
        for column in required
        if column not in results.columns
    ]

    if missing:
        raise ValueError(
            f"Missing reliability result columns: {missing}"
        )

    summary = results.groupby(
        "region",
        as_index=False,
    ).agg(
        customers_served=(
            "customers_served",
            "max",
        ),

        customer_interruptions=(
            "customer_interruptions",
            "sum",
        ),

        total_customer_interruption_minutes=(
            "total_customer_interruption_minutes",
            "sum",
        ),

        outage_events=(
            "outage_events",
            "sum",
        ),

        reporting_periods=(
            "period",
            "nunique",
        ),
    )

    summary["SAIDI_minutes"] = (
        summary[
            "total_customer_interruption_minutes"
        ]
        / summary["customers_served"]
    )

    summary["SAIFI"] = (
        summary["customer_interruptions"]
        / summary["customers_served"]
    )

    summary["CAIDI_minutes"] = np.where(
        summary["customer_interruptions"] > 0,

        (
            summary[
                "total_customer_interruption_minutes"
            ]
            / summary["customer_interruptions"]
        ),

        np.nan,
    )

    summary["metric_basis"] = (
        "AGGREGATED_EVENT_LEVEL_DATA"
    )

    return summary.sort_values(
        "region"
    ).reset_index(
        drop=True
    )


# ============================================================
# QUALITY SUMMARY
# ============================================================

def generate_reliability_quality_report(
    outage_df: pd.DataFrame,
    results: pd.DataFrame,
) -> dict:
    """Generate a structured reliability quality report."""

    validation = validate_outage_data(
        outage_df
    )

    return {
        "report_name": (
            "INFRAWISE Reliability Metrics Quality Report"
        ),

        "generated_at": utc_timestamp(),

        "validation": validation,

        "results": {
            "regional_period_records": int(
                len(results)
            ),

            "regions": int(
                results["region"].nunique()
            ),

            "periods": int(
                results["period"].nunique()
            ),

            "total_outage_events": int(
                results["outage_events"].sum()
            ),

            "zero_interruption_groups": int(
                (
                    results["customer_interruptions"] == 0
                ).sum()
            ),

            "mean_saidi_minutes": safe_number(
                results["SAIDI_minutes"].mean()
            ),

            "mean_saifi": safe_number(
                results["SAIFI"].mean()
            ),

            "mean_caidi_minutes": safe_number(
                results["CAIDI_minutes"].mean()
            ),
        },

        "limitations": [
            (
                "SAIDI, SAIFI and CAIDI require "
                "event-level outage records."
            ),
            (
                "Customer population definitions must "
                "be consistent across events."
            ),
            (
                "The maximum customers_served value is "
                "used within each region-period group."
            ),
            (
                "Customer interruptions are summed across "
                "events and may count repeat interruptions "
                "for the same customer."
            ),
            (
                "These indicators are not calculated from "
                "monthly energy shortage data."
            ),
        ],
    }


# ============================================================
# REPORT DISPLAY
# ============================================================

def display_reliability_report(
    results: pd.DataFrame,
) -> None:
    """Display calculated reliability indicators."""

    columns = [
        "region",
        "period",
        "SAIDI_minutes",
        "SAIFI",
        "CAIDI_minutes",
        "outage_events",
    ]

    missing = [
        column
        for column in columns
        if column not in results.columns
    ]

    if missing:
        raise ValueError(
            f"Missing display columns: {missing}"
        )

    print(
        "\nINFRAWISE — RELIABILITY REPORT"
    )

    print(
        "=" * 75
    )

    print(
        results[columns]
        .round(3)
        .to_string(index=False)
    )

    print(
        "\nNote: Reliability indicators require "
        "consistent event-level outage definitions."
    )


# ============================================================
# EXPORT
# ============================================================

def export_reliability_results(
    results: pd.DataFrame,
    output_dir: Path,
) -> dict:
    """Export reliability metrics and summary reports."""

    output_dir = Path(
        output_dir
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    metrics_path = (
        output_dir
        / "reliability_metrics.csv"
    )

    regional_path = (
        output_dir
        / "reliability_regional_summary.csv"
    )

    metrics_temp = metrics_path.with_name(
        metrics_path.name + ".tmp"
    )

    regional_temp = regional_path.with_name(
        regional_path.name + ".tmp"
    )

    results.to_csv(
        metrics_temp,
        index=False,
    )

    regional_summary = calculate_regional_summary(
        results
    )

    regional_summary.to_csv(
        regional_temp,
        index=False,
    )

    metrics_temp.replace(
        metrics_path
    )

    regional_temp.replace(
        regional_path
    )

    return {
        "metrics": str(metrics_path),
        "regional_summary": str(regional_path),
    }


# ============================================================
# SYNTHETIC DEMONSTRATION
# ============================================================

def run_demo() -> None:
    """Run calculations using illustrative synthetic data."""

    sample_data = pd.DataFrame({
        "region": [
            "Region A",
            "Region A",
            "Region B",
            "Region B",
        ],

        "period": [
            "2026",
            "2026",
            "2026",
            "2026",
        ],

        "customers_served": [
            10000,
            10000,
            8000,
            8000,
        ],

        "customers_interrupted": [
            1000,
            500,
            800,
            400,
        ],

        "duration_minutes": [
            60,
            120,
            45,
            90,
        ],
    })

    results = calculate_reliability_metrics(
        sample_data
    )

    display_reliability_report(
        results
    )

    quality_report = generate_reliability_quality_report(
        sample_data,
        results,
    )

    print(
        "\nQUALITY SUMMARY"
    )

    print(
        json.dumps(
            quality_report,
            indent=4,
        )
    )

    print(
        "\nSynthetic demonstration completed."
    )

    print(
        "These results are not measured grid performance."
    )


# ============================================================
# EXECUTION
# ============================================================

if __name__ == "__main__":
    run_demo()
