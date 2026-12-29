
import pandas as pd
import numpy as np


def calculate_metric_total(
    df: pd.DataFrame,
    metric: str,
    group_by: list = None,
) -> pd.DataFrame:
    """Calculate totals for a selected metric."""

    selected = df[
        df["metric"].astype(str).str.lower() == metric.lower()
    ].copy()

    if selected.empty:
        return pd.DataFrame()

    selected["value"] = pd.to_numeric(
        selected["value"],
        errors="coerce"
    )

    if group_by:
        return (
            selected.groupby(
                group_by,
                dropna=False
            )["value"]
            .sum()
            .reset_index(name="total_value")
        )

    return pd.DataFrame({
        "metric": [metric],
        "total_value": [selected["value"].sum()]
    })


def calculate_renewable_share(
    df: pd.DataFrame,
    generation_metric: str = "electricity_generation",
    renewable_metric: str = "renewable_generation",
) -> pd.DataFrame:
    """
    Calculate renewable generation as a percentage
    of total generation.

    Both metrics must use the same unit and time basis.
    """

    required = {"country", "year", "metric", "value", "unit"}

    if not required.issubset(df.columns):
        raise ValueError(
            f"Missing columns: {sorted(required - set(df.columns))}"
        )

    selected = df[
        df["metric"].isin(
            [generation_metric, renewable_metric]
        )
    ].copy()

    selected["value"] = pd.to_numeric(
        selected["value"],
        errors="coerce"
    )

    grouped = selected.pivot_table(
        index=["country", "year", "unit"],
        columns="metric",
        values="value",
        aggfunc="sum"
    ).reset_index()

    if (
        generation_metric not in grouped.columns
        or renewable_metric not in grouped.columns
    ):
        return pd.DataFrame()

    grouped["renewable_share_percent"] = np.where(
        grouped[generation_metric] > 0,
        (
            grouped[renewable_metric]
            / grouped[generation_metric]
        ) * 100,
        np.nan
    )

    return grouped


def calculate_year_over_year_growth(
    df: pd.DataFrame,
    metric: str,
) -> pd.DataFrame:
    """Calculate annual percentage change by country and unit."""

    selected = df[
        df["metric"].astype(str).str.lower() == metric.lower()
    ].copy()

    if selected.empty:
        return pd.DataFrame()

    selected["year"] = pd.to_numeric(
        selected["year"],
        errors="coerce"
    )

    selected["value"] = pd.to_numeric(
        selected["value"],
        errors="coerce"
    )

    grouped = (
        selected.groupby(
            ["country", "year", "unit"],
            as_index=False
        )["value"]
        .sum()
        .sort_values(["country", "unit", "year"])
    )

    grouped["growth_percent"] = (
        grouped.groupby(["country", "unit"])["value"]
        .pct_change(fill_method=None)
        * 100
    )

    return grouped


def calculate_capacity_summary(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Summarise installed capacity by country and year."""

    return calculate_metric_total(
        df,
        metric="installed_capacity",
        group_by=["country", "year", "unit"]
    )


if __name__ == "__main__":

    # Synthetic records for testing only.
    sample = pd.DataFrame([
        {
            "country": "India",
            "year": 2024,
            "metric": "electricity_generation",
            "value": 1000,
            "unit": "GWh",
        },
        {
            "country": "India",
            "year": 2025,
            "metric": "electricity_generation",
            "value": 1200,
            "unit": "GWh",
        },
        {
            "country": "India",
            "year": 2025,
            "metric": "renewable_generation",
            "value": 300,
            "unit": "GWh",
        },
        {
            "country": "India",
            "year": 2025,
            "metric": "installed_capacity",
            "value": 450,
            "unit": "GW",
        },
    ])

    print("\nINFRAWISE INDICATOR CALCULATOR")
    print("=" * 45)

    print("\nGeneration totals:")
    print(
        calculate_metric_total(
            sample,
            "electricity_generation",
            ["country", "year", "unit"]
        )
    )

    print("\nYear-over-year growth:")
    print(
        calculate_year_over_year_growth(
            sample,
            "electricity_generation"
        )
    )

    print("\nCapacity summary:")
    print(calculate_capacity_summary(sample))

    print("\nRenewable share:")
    print(calculate_renewable_share(sample))

    print("\nINDICATOR CALCULATOR TEST COMPLETED")
