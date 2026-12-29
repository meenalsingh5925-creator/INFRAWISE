"""
INFRAWISE — Demand and Peak Load Analyzer

Analyses:
- Average electricity demand
- Peak and minimum demand
- Annual energy consumption estimate
- Load factor
- Year-over-year demand growth
- Observation coverage and data quality

Expected columns:
country, region, year, period, demand_mw

Important:
Each row represents one demand observation.

Energy estimation assumes equally spaced observations.
It is not calculated unless the caller supplies a valid
observation interval in hours.
"""

from typing import Any

import numpy as np
import pandas as pd


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

REQUIRED_COLUMNS = [
    "country",
    "region",
    "year",
    "period",
    "demand_mw",
]

IDENTIFICATION_COLUMNS = [
    "country",
    "region",
    "year",
    "period",
]


# ---------------------------------------------------------
# VALIDATION
# ---------------------------------------------------------

def validate_demand_data(
    df: pd.DataFrame
) -> None:
    """Validate demand observations without modifying input."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Demand data must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Demand dataset is empty."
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

    for column in [
        "country",
        "region",
        "period",
    ]:

        values = df[column].astype("string").str.strip()

        if values.isna().any() or values.eq("").any():
            raise ValueError(
                f"Required identification field '{column}' "
                "contains missing or empty values."
            )

    years = pd.to_numeric(
        df["year"],
        errors="coerce"
    )

    if years.isna().any():
        raise ValueError(
            "Year contains invalid or missing values."
        )

    if not np.isfinite(years.astype(float)).all():
        raise ValueError(
            "Year contains non-finite values."
        )

    if not years.mod(1).eq(0).all():
        raise ValueError(
            "Year values must be whole numbers."
        )

    if not years.between(1900, 2100).all():
        raise ValueError(
            "Year must be between 1900 and 2100."
        )

    demand = pd.to_numeric(
        df["demand_mw"],
        errors="coerce"
    )

    if demand.isna().any():
        raise ValueError(
            "Invalid or missing demand values found."
        )

    if not np.isfinite(demand).all():
        raise ValueError(
            "Non-finite demand values found."
        )

    if (demand < 0).any():
        raise ValueError(
            "Demand cannot be negative."
        )

    identifiers = df[
        IDENTIFICATION_COLUMNS
    ].copy()

    identifiers["year"] = years

    if identifiers.duplicated().any():
        raise ValueError(
            "Duplicate demand observations detected."
        )


# ---------------------------------------------------------
# PREPARATION
# ---------------------------------------------------------

def prepare_demand_data(
    df: pd.DataFrame
) -> pd.DataFrame:
    """Return a standardised working copy of demand data."""

    validate_demand_data(df)

    data = df.copy()

    for column in [
        "country",
        "region",
        "period",
    ]:

        data[column] = (
            data[column]
            .astype("string")
            .str.strip()
        )

    data["year"] = pd.to_numeric(
        data["year"],
        errors="raise"
    ).astype("int64")

    data["demand_mw"] = pd.to_numeric(
        data["demand_mw"],
        errors="raise"
    ).astype("float64")

    return data


# ---------------------------------------------------------
# DEMAND ANALYSIS
# ---------------------------------------------------------

def analyse_demand(
    df: pd.DataFrame,
    observation_interval_hours: float | None = None,
) -> pd.DataFrame:
    """
    Calculate annual demand and peak-load indicators.

    observation_interval_hours:
        Optional duration represented by each observation.

        When supplied, estimated annual energy is calculated
        as the sum of demand_mw multiplied by interval hours.

        Do not supply this parameter unless the observation
        intervals are known and consistent.
    """

    data = prepare_demand_data(df)

    if observation_interval_hours is not None:

        if (
            not np.isfinite(observation_interval_hours)
            or observation_interval_hours <= 0
        ):
            raise ValueError(
                "Observation interval must be a positive "
                "finite number of hours."
            )

    grouping_columns = [
        "country",
        "region",
        "year",
    ]

    results = (
        data.groupby(
            grouping_columns,
            as_index=False,
            dropna=False
        )
        .agg(
            average_demand_mw=(
                "demand_mw",
                "mean"
            ),
            peak_demand_mw=(
                "demand_mw",
                "max"
            ),
            minimum_demand_mw=(
                "demand_mw",
                "min"
            ),
            total_observed_demand_mw=(
                "demand_mw",
                "sum"
            ),
            demand_observations=(
                "demand_mw",
                "count"
            ),
            demand_standard_deviation_mw=(
                "demand_mw",
                "std"
            ),
        )
    )

    # -----------------------------------------------------
    # LOAD FACTOR
    # -----------------------------------------------------

    results["load_factor_percent"] = np.where(
        results["peak_demand_mw"] > 0,
        (
            results["average_demand_mw"]
            / results["peak_demand_mw"]
        ) * 100,
        np.nan,
    )

    # -----------------------------------------------------
    # OBSERVATION VARIABILITY
    # -----------------------------------------------------

    results["demand_variability_percent"] = np.where(
        results["average_demand_mw"] > 0,
        (
            results["demand_standard_deviation_mw"]
            / results["average_demand_mw"]
        ) * 100,
        np.nan,
    )

    # -----------------------------------------------------
    # OPTIONAL ENERGY ESTIMATION
    # -----------------------------------------------------

    if observation_interval_hours is not None:

        energy = (
            data.assign(
                estimated_energy_mwh=(
                    data["demand_mw"]
                    * observation_interval_hours
                )
            )
            .groupby(
                grouping_columns,
                as_index=False
            )
            .agg(
                estimated_energy_mwh=(
                    "estimated_energy_mwh",
                    "sum"
                )
            )
        )

        results = results.merge(
            energy,
            on=grouping_columns,
            how="left"
        )

    # -----------------------------------------------------
    # YEAR-OVER-YEAR GROWTH
    # -----------------------------------------------------

    results = results.sort_values(
        grouping_columns
    ).reset_index(drop=True)

    grouped = results.groupby(
        ["country", "region"],
        sort=False
    )

    results["peak_demand_growth_percent"] = (
        grouped["peak_demand_mw"]
        .pct_change()
        .mul(100)
    )

    results["average_demand_growth_percent"] = (
        grouped["average_demand_mw"]
        .pct_change()
        .mul(100)
    )

    # -----------------------------------------------------
    # YEAR-OVER-YEAR OBSERVATION CHANGE
    # -----------------------------------------------------

    results["observation_count_change"] = (
        grouped["demand_observations"]
        .diff()
    )

    # -----------------------------------------------------
    # REPORTING METADATA
    # -----------------------------------------------------

    results["analysis_method"] = (
        "ANNUAL_GROUPED_OBSERVATIONAL_ANALYSIS"
    )

    results["energy_estimation_available"] = (
        observation_interval_hours is not None
    )

    return results


# ---------------------------------------------------------
# DATA QUALITY REPORT
# ---------------------------------------------------------

def get_demand_quality_summary(
    df: pd.DataFrame
) -> dict[str, Any]:
    """Generate a structured demand data-quality summary."""

    data = prepare_demand_data(df)

    return {
        "total_observations": int(len(data)),
        "unique_countries": int(
            data["country"].nunique()
        ),
        "unique_regions": int(
            data["region"].nunique()
        ),
        "year_range": {
            "minimum": int(data["year"].min()),
            "maximum": int(data["year"].max()),
        },
        "missing_values": {
            str(column): int(count)
            for column, count in (
                data.isna().sum().items()
            )
        },
        "demand_statistics_mw": {
            "minimum": float(
                data["demand_mw"].min()
            ),
            "maximum": float(
                data["demand_mw"].max()
            ),
            "mean": float(
                data["demand_mw"].mean()
            ),
            "median": float(
                data["demand_mw"].median()
            ),
        },
        "duplicate_observations": int(
            data.duplicated(
                IDENTIFICATION_COLUMNS
            ).sum()
        ),
        "validation_status": "PASSED",
    }


# ---------------------------------------------------------
# REPORT DISPLAY
# ---------------------------------------------------------

def display_demand_report(
    results: pd.DataFrame
) -> None:
    """Display the demand analysis report."""

    if not isinstance(results, pd.DataFrame):
        raise TypeError(
            "Results must be a pandas DataFrame."
        )

    if results.empty:
        print("\nNo demand analysis results available.")
        return

    columns = [
        "country",
        "region",
        "year",
        "average_demand_mw",
        "peak_demand_mw",
        "minimum_demand_mw",
        "load_factor_percent",
        "peak_demand_growth_percent",
        "average_demand_growth_percent",
    ]

    available_columns = [
        column
        for column in columns
        if column in results.columns
    ]

    print(
        "\nINFRAWISE — DEMAND INTELLIGENCE REPORT"
    )

    print("=" * 110)

    print(
        results[available_columns]
        .round(2)
        .to_string(index=False)
    )

    print("\nTOTAL ANALYSED GROUPS:", len(results))


# ---------------------------------------------------------
# DEMONSTRATION
# ---------------------------------------------------------

def run_demo() -> None:
    """
    Run the analyzer with illustrative synthetic observations.

    These values are not actual electricity measurements.
    """

    sample = pd.DataFrame({

        "country": [
            "India", "India", "India",
            "India", "India", "India",
        ],

        "region": [
            "North", "North", "North",
            "South", "South", "South",
        ],

        "year": [
            2024, 2024, 2025,
            2024, 2024, 2025,
        ],

        "period": [
            "Jan", "Feb", "Jan",
            "Jan", "Feb", "Jan",
        ],

        "demand_mw": [
            42000, 48000, 52000,
            30000, 34000, 36000,
        ],

    })

    results = analyse_demand(sample)

    display_demand_report(results)

    print("\nDEMAND DATA QUALITY")
    print("=" * 60)

    summary = get_demand_quality_summary(sample)

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nSynthetic demonstration completed.")
    print(
        "Values are illustrative, "
        "not measured grid demand."
    )


if __name__ == "__main__":
    run_demo()