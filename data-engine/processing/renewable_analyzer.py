
"""
INFRAWISE — Renewable Energy Analyzer
=====================================

Analyses:
- Renewable electricity generation
- Total electricity generation
- Renewable generation share
- Year-over-year generation growth
- Renewable share changes
- Country-level renewable performance

Expected input:
country, year, metric, value, unit

Supported metrics:
renewable_generation
total_generation

Important:
Generation values are compared only when country, year
and unit match. Unsupported or unverified units are not
silently converted.
"""

from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone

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
]

REQUIRED_METRICS = {
    "renewable_generation",
    "total_generation",
}

OUTPUT_COLUMNS = [
    "country",
    "year",
    "renewable_generation",
    "total_generation",
    "renewable_share_percent",
    "share_change_percentage_points",
    "renewable_generation_yoy_percent",
    "total_generation_yoy_percent",
    "unit",
]


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def safe_float(value):
    """Return a finite float or None."""

    if pd.isna(value):
        return None

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


# ============================================================
# VALIDATION
# ============================================================

def validate_data(
    df: pd.DataFrame,
) -> dict:
    """
    Validate renewable generation input.

    Validation does not modify the supplied DataFrame.
    """

    if not isinstance(
        df,
        pd.DataFrame,
    ):
        raise TypeError(
            "Input must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Dataset is empty."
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

    data = df.copy()

    # --------------------------------------------------------
    # Text fields
    # --------------------------------------------------------

    for column in [
        "country",
        "metric",
        "unit",
    ]:

        data[column] = (
            data[column]
            .astype("string")
            .str.strip()
        )

        if data[column].isna().any():
            raise ValueError(
                f"{column} contains missing values."
            )

        if data[column].eq("").any():
            raise ValueError(
                f"{column} contains blank values."
            )

    data["metric"] = (
        data["metric"]
        .str.lower()
    )

    data["unit"] = (
        data["unit"]
        .str.lower()
        .str.replace(" ", "", regex=False)
    )

    # --------------------------------------------------------
    # Year
    # --------------------------------------------------------

    data["year"] = pd.to_numeric(
        data["year"],
        errors="coerce",
    )

    if data["year"].isna().any():
        raise ValueError(
            "Year contains missing or invalid values."
        )

    if not np.isfinite(
        data["year"].to_numpy(dtype=float)
    ).all():
        raise ValueError(
            "Year contains non-finite values."
        )

    if (
        data["year"] % 1 != 0
    ).any():

        raise ValueError(
            "Year must contain whole-number values."
        )

    data["year"] = data["year"].astype(int)

    if (
        (data["year"] < 1800)
        | (data["year"] > 2200)
    ).any():

        raise ValueError(
            "Year contains values outside the supported range."
        )

    # --------------------------------------------------------
    # Generation values
    # --------------------------------------------------------

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    if data["value"].isna().any():
        raise ValueError(
            "Invalid or missing generation values."
        )

    if not np.isfinite(
        data["value"].to_numpy(dtype=float)
    ).all():

        raise ValueError(
            "Non-finite generation values found."
        )

    if (
        data["value"] < 0
    ).any():

        raise ValueError(
            "Negative generation values are invalid."
        )

    unsupported_metrics = sorted(
        set(data["metric"].unique())
        - REQUIRED_METRICS
    )

    if unsupported_metrics:
        raise ValueError(
            "Unsupported metric names found: "
            f"{unsupported_metrics}"
        )

    missing_metrics = (
        REQUIRED_METRICS
        - set(data["metric"].unique())
    )

    if missing_metrics:
        raise ValueError(
            "Missing required metrics: "
            f"{sorted(missing_metrics)}"
        )

    # --------------------------------------------------------
    # Duplicate metric observations
    # --------------------------------------------------------

    duplicate_mask = data.duplicated(
        subset=[
            "country",
            "year",
            "metric",
            "unit",
        ],
        keep=False,
    )

    return {
        "status": "VALID",
        "records": int(len(data)),
        "countries": int(
            data["country"].nunique()
        ),
        "years": int(
            data["year"].nunique()
        ),
        "units": sorted(
            data["unit"].unique().tolist()
        ),
        "metrics": sorted(
            data["metric"].unique().tolist()
        ),
        "duplicate_observation_rows": int(
            duplicate_mask.sum()
        ),
        "validated_at": utc_timestamp(),
    }


# ============================================================
# PREPARATION
# ============================================================

def prepare_data(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Normalize validated renewable generation records."""

    validate_data(
        df
    )

    data = df.copy()

    data["country"] = (
        data["country"]
        .astype(str)
        .str.strip()
    )

    data["metric"] = (
        data["metric"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    data["unit"] = (
        data["unit"]
        .astype(str)
        .str.strip()
        .str.lower()
        .str.replace(" ", "", regex=False)
    )

    data["year"] = pd.to_numeric(
        data["year"],
        errors="raise",
    ).astype(int)

    data["value"] = pd.to_numeric(
        data["value"],
        errors="raise",
    )

    return data


# ============================================================
# RENEWABLE MIX ANALYSIS
# ============================================================

def analyse_renewable_mix(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate renewable generation share by country and year.

    Aggregation is performed separately by unit.

    A renewable and total generation record is compared
    only when country, year and unit are identical.
    """

    data = prepare_data(
        df
    )

    renewable = data[
        data["metric"] == "renewable_generation"
    ].copy()

    total = data[
        data["metric"] == "total_generation"
    ].copy()

    # --------------------------------------------------------
    # Aggregate records
    # --------------------------------------------------------

    grouping = [
        "country",
        "year",
        "unit",
    ]

    renewable = renewable.groupby(
        grouping,
        as_index=False,
    ).agg(
        renewable_generation=(
            "value",
            "sum",
        )
    )

    total = total.groupby(
        grouping,
        as_index=False,
    ).agg(
        total_generation=(
            "value",
            "sum",
        )
    )

    # --------------------------------------------------------
    # Match generation observations
    # --------------------------------------------------------

    results = renewable.merge(
        total,
        on=grouping,
        how="inner",
        validate="one_to_one",
    )

    if results.empty:
        raise ValueError(
            "No matching country, year and unit combinations "
            "were found."
        )

    # --------------------------------------------------------
    # Physical consistency
    # --------------------------------------------------------

    invalid_share = (
        results["renewable_generation"]
        > results["total_generation"]
    )

    if invalid_share.any():

        invalid_records = results.loc[
            invalid_share,
            grouping + [
                "renewable_generation",
                "total_generation",
            ],
        ]

        raise ValueError(
            "Renewable generation exceeds total generation "
            f"for {len(invalid_records)} observations."
        )

    # --------------------------------------------------------
    # Renewable share
    # --------------------------------------------------------

    results["renewable_share_percent"] = np.where(
        results["total_generation"] > 0,

        (
            results["renewable_generation"]
            / results["total_generation"]
        ) * 100,

        np.nan,
    )

    results["renewable_share_status"] = np.where(
        results["total_generation"] > 0,
        "VALID",
        "ZERO_TOTAL_GENERATION",
    )

    # --------------------------------------------------------
    # Sort
    # --------------------------------------------------------

    results = results.sort_values(
        ["country", "unit", "year"],
        kind="stable",
    ).reset_index(
        drop=True
    )

    # --------------------------------------------------------
    # Renewable share changes
    # --------------------------------------------------------

    group_keys = [
        "country",
        "unit",
    ]

    results["share_change_percentage_points"] = (
        results.groupby(
            group_keys
        )["renewable_share_percent"].diff()
    )

    # --------------------------------------------------------
    # Year-over-year generation changes
    # --------------------------------------------------------

    results["renewable_generation_yoy_percent"] = (
        results.groupby(
            group_keys
        )["renewable_generation"].pct_change()
        * 100
    )

    results["total_generation_yoy_percent"] = (
        results.groupby(
            group_keys
        )["total_generation"].pct_change()
        * 100
    )

    # --------------------------------------------------------
    # Annual continuity flag
    # --------------------------------------------------------

    results["year_gap_from_previous"] = (
        results.groupby(
            group_keys
        )["year"].diff()
    )

    results["year_comparison_status"] = np.select(
        [
            results["year_gap_from_previous"].isna(),
            results["year_gap_from_previous"] == 1,
        ],
        [
            "BASELINE_YEAR",
            "CONSECUTIVE_YEAR",
        ],
        default="NON_CONSECUTIVE_YEAR",
    )

    # A growth comparison across a gap is not a genuine
    # year-over-year comparison.
    non_consecutive = (
        results["year_comparison_status"]
        == "NON_CONSECUTIVE_YEAR"
    )

    results.loc[
        non_consecutive,
        [
            "share_change_percentage_points",
            "renewable_generation_yoy_percent",
            "total_generation_yoy_percent",
        ],
    ] = np.nan

    results = results.drop(
        columns=[
            "year_gap_from_previous",
        ]
    )

    return results


# ============================================================
# COUNTRY SUMMARY
# ============================================================

def calculate_country_summary(
    results: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate latest-year renewable generation indicators.

    Uses each country's latest available year and unit.

    Countries with multiple units are kept separate.
    """

    required = [
        "country",
        "year",
        "unit",
        "renewable_generation",
        "total_generation",
        "renewable_share_percent",
    ]

    missing = [
        column
        for column in required
        if column not in results.columns
    ]

    if missing:
        raise ValueError(
            f"Missing result columns: {missing}"
        )

    latest = (
        results.sort_values(
            ["country", "unit", "year"]
        )
        .groupby(
            ["country", "unit"],
            as_index=False,
        )
        .tail(1)
        .copy()
    )

    latest = latest.rename(
        columns={
            "year": "latest_year",
        }
    )

    return latest.sort_values(
        [
            "renewable_share_percent",
            "country",
        ],
        ascending=[
            False,
            True,
        ],
        na_position="last",
    ).reset_index(
        drop=True
    )


# ============================================================
# QUALITY REPORT
# ============================================================

def generate_renewable_quality_report(
    df: pd.DataFrame,
    results: pd.DataFrame,
) -> dict:
    """Generate a structured renewable analysis quality report."""

    validation = validate_data(
        df
    )

    unmatched = (
        int(validation["records"])
        - int(len(results)) * 2
    )

    return {
        "report_name": (
            "INFRAWISE Renewable Energy Quality Report"
        ),

        "generated_at": utc_timestamp(),

        "input_validation": validation,

        "analysis_summary": {
            "matched_country_year_unit_records": int(
                len(results)
            ),

            "countries": int(
                results["country"].nunique()
            ),

            "years": int(
                results["year"].nunique()
            ),

            "units": sorted(
                results["unit"].unique().tolist()
            ),

            "mean_renewable_share_percent": safe_float(
                results[
                    "renewable_share_percent"
                ].mean()
            ),

            "maximum_renewable_share_percent": safe_float(
                results[
                    "renewable_share_percent"
                ].max()
            ),

            "minimum_renewable_share_percent": safe_float(
                results[
                    "renewable_share_percent"
                ].min()
            ),

            "unmatched_input_records": max(
                unmatched,
                0,
            ),
        },

        "limitations": [
            (
                "Generation comparisons require matching "
                "country, year and measurement unit."
            ),
            (
                "Different units are not automatically converted."
            ),
            (
                "Aggregated input records are summed within "
                "each country-year-metric-unit group."
            ),
            (
                "Renewable share is not installed-capacity share."
            ),
            (
                "Growth rates are suppressed across missing years."
            ),
            (
                "The latest available year may differ by country."
            ),
        ],
    }


# ============================================================
# REPORT DISPLAY
# ============================================================

def display_renewable_report(
    results: pd.DataFrame,
) -> None:
    """Print renewable energy analysis."""

    columns = [
        "country",
        "year",
        "renewable_generation",
        "total_generation",
        "renewable_share_percent",
        "share_change_percentage_points",
        "unit",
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
        "\nINFRAWISE — RENEWABLE ENERGY REPORT"
    )

    print(
        "=" * 95
    )

    print(
        results[columns]
        .round(2)
        .to_string(index=False)
    )


# ============================================================
# EXPORT
# ============================================================

def export_renewable_results(
    results: pd.DataFrame,
    output_dir: Path,
) -> dict:
    """Export renewable analysis datasets."""

    output_dir = Path(
        output_dir
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    country_summary = calculate_country_summary(
        results
    )

    exports = {
        "renewable_mix": (
            results,
            "renewable_mix_analysis.csv",
        ),

        "country_summary": (
            country_summary,
            "renewable_country_summary.csv",
        ),
    }

    output_paths = {}

    for name, (
        dataframe,
        filename,
    ) in exports.items():

        output_path = (
            output_dir
            / filename
        )

        temporary_path = output_path.with_name(
            output_path.name + ".tmp"
        )

        dataframe.to_csv(
            temporary_path,
            index=False,
        )

        temporary_path.replace(
            output_path
        )

        output_paths[name] = str(
            output_path
        )

    return output_paths


# ============================================================
# SYNTHETIC DEMONSTRATION
# ============================================================

def run_demo() -> None:
    """Demonstration with illustrative synthetic data."""

    sample = pd.DataFrame({
        "country": [
            "India",
            "India",
            "India",
            "India",
            "India",
            "India",
        ],

        "year": [
            2023,
            2023,
            2024,
            2024,
            2025,
            2025,
        ],

        "metric": [
            "renewable_generation",
            "total_generation",
            "renewable_generation",
            "total_generation",
            "renewable_generation",
            "total_generation",
        ],

        "value": [
            350,
            1500,
            390,
            1600,
            430,
            1700,
        ],

        "unit": [
            "twh",
            "twh",
            "twh",
            "twh",
            "twh",
            "twh",
        ],
    })

    results = analyse_renewable_mix(
        sample
    )

    display_renewable_report(
        results
    )

    quality_report = generate_renewable_quality_report(
        sample,
        results,
    )

    print(
        "\nQUALITY SUMMARY"
    )

    print(
        f'Countries: {quality_report["analysis_summary"]["countries"]}'
    )

    print(
        "Matched observations:",
        quality_report[
            "analysis_summary"
        ][
            "matched_country_year_unit_records"
        ],
    )

    print(
        "\nSynthetic demonstration completed."
    )

    print(
        "Illustrative values are not official electricity statistics."
    )


# ============================================================
# EXECUTION
# ============================================================

if __name__ == "__main__":
    run_demo()
