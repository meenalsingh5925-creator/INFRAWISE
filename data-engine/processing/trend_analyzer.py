
"""
INFRAWISE — Electricity Trend Analysis Engine
============================================

Analyses annual electricity indicators by country and unit.

Features:
- Metric filtering
- Input validation and normalization
- Annual aggregation
- Moving averages
- Gap-aware annual changes
- Percentage changes
- CAGR
- Linear trend estimation
- Volatility analysis
- Trend classification
- Summary reporting

IMPORTANT:
Trend results describe historical observations.
They are not forecasts or causal explanations.
Different units are never combined.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

REQUIRED_COLUMNS = {
    "country",
    "year",
    "metric",
    "value",
    "unit",
}

MIN_VALID_YEAR = 1900
MAX_VALID_YEAR = 2100

DEFAULT_MOVING_AVERAGE_WINDOW = 3

TREND_TOLERANCE_PCT = 0.5


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return the current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def validate_window(window: int) -> int:
    """Validate moving-average window."""

    if isinstance(window, bool):
        raise ValueError(
            "Window must be a positive integer."
        )

    if not isinstance(
        window,
        (int, np.integer),
    ):
        raise ValueError(
            "Window must be a positive integer."
        )

    if window < 1:
        raise ValueError(
            "Window must be at least 1."
        )

    return int(window)


def safe_float(value):
    """Convert values into finite floats or None."""

    if pd.isna(value):
        return None

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


# ============================================================
# INPUT VALIDATION
# ============================================================

def validate_trend_input(
    df: pd.DataFrame,
) -> dict:
    """Validate the structure and contents of trend input."""

    if not isinstance(
        df,
        pd.DataFrame,
    ):
        raise TypeError(
            "Input must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Input dataset is empty."
        )

    if df.columns.duplicated().any():
        raise ValueError(
            "Duplicate column names are not allowed."
        )

    missing = (
        REQUIRED_COLUMNS
        - set(df.columns)
    )

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    return {
        "status": "VALID",
        "records": int(len(df)),
        "validated_at": utc_timestamp(),
    }


# ============================================================
# TIME-SERIES PREPARATION
# ============================================================

def prepare_time_series(
    df: pd.DataFrame,
    metric: str,
) -> pd.DataFrame:
    """
    Prepare annual electricity data for trend analysis.

    Aggregation is performed separately for each:
        country, year and unit.

    Different units are never combined.
    """

    if not isinstance(
        metric,
        str,
    ) or not metric.strip():

        raise ValueError(
            "Metric must be a non-empty string."
        )

    validate_trend_input(
        df
    )

    selected = df.copy()

    selected["country"] = (
        selected["country"]
        .astype("string")
        .str.strip()
    )

    selected["metric"] = (
        selected["metric"]
        .astype("string")
        .str.strip()
    )

    selected["unit"] = (
        selected["unit"]
        .astype("string")
        .str.strip()
    )

    selected = selected[
        selected["metric"].str.casefold()
        == metric.strip().casefold()
    ].copy()

    if selected.empty:
        return pd.DataFrame(
            columns=[
                "country",
                "year",
                "unit",
                "value",
            ]
        )

    selected["year"] = pd.to_numeric(
        selected["year"],
        errors="coerce",
    )

    selected["value"] = pd.to_numeric(
        selected["value"],
        errors="coerce",
    )

    selected = selected.dropna(
        subset=[
            "country",
            "year",
            "value",
            "unit",
        ]
    )

    selected = selected[
        selected["country"].ne("")
        & selected["unit"].ne("")
    ]

    selected = selected[
        selected["year"].between(
            MIN_VALID_YEAR,
            MAX_VALID_YEAR,
        )
    ]

    selected = selected[
        selected["year"]
        == np.floor(selected["year"])
    ]

    numeric_values = selected[
        "value"
    ].to_numpy(
        dtype=float
    )

    selected = selected.loc[
        np.isfinite(numeric_values)
    ].copy()

    if selected.empty:
        return pd.DataFrame(
            columns=[
                "country",
                "year",
                "unit",
                "value",
            ]
        )

    selected["year"] = (
        selected["year"].astype(int)
    )

    result = (
        selected.groupby(
            [
                "country",
                "year",
                "unit",
            ],
            as_index=False,
            sort=True,
        )["value"]
        .sum(min_count=1)
        .sort_values(
            [
                "country",
                "unit",
                "year",
            ],
            kind="stable",
        )
        .reset_index(drop=True)
    )

    return result


# ============================================================
# MOVING AVERAGE
# ============================================================

def calculate_moving_average(
    df: pd.DataFrame,
    window: int = DEFAULT_MOVING_AVERAGE_WINDOW,
) -> pd.DataFrame:
    """
    Calculate a trailing rolling average.

    Averages are calculated independently by country and unit.
    """

    window = validate_window(
        window
    )

    if df.empty:
        return df.copy()

    required = {
        "country",
        "unit",
        "year",
        "value",
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns for moving average: {sorted(missing)}"
        )

    result = df.copy()

    result = result.sort_values(
        [
            "country",
            "unit",
            "year",
        ],
        kind="stable",
    )

    result["moving_average"] = (
        result.groupby(
            [
                "country",
                "unit",
            ],
            sort=False,
        )["value"]
        .transform(
            lambda series: series.rolling(
                window=window,
                min_periods=1,
            ).mean()
        )
    )

    return result.reset_index(
        drop=True
    )


# ============================================================
# ANNUAL CHANGE
# ============================================================

def calculate_annual_change(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate annual absolute and percentage changes.

    A change is only calculated when the previous observation
    is exactly one calendar year earlier.

    This avoids incorrectly labelling multi-year gaps as
    annual changes.
    """

    if df.empty:
        return df.copy()

    required = {
        "country",
        "unit",
        "year",
        "value",
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns for annual changes: {sorted(missing)}"
        )

    result = df.copy()

    result = result.sort_values(
        [
            "country",
            "unit",
            "year",
        ],
        kind="stable",
    )

    grouped = result.groupby(
        [
            "country",
            "unit",
        ],
        sort=False,
    )

    result["previous_year"] = (
        grouped["year"].shift(1)
    )

    result["previous_year_value"] = (
        grouped["value"].shift(1)
    )

    consecutive = (
        result["year"]
        - result["previous_year"]
    ) == 1

    result["absolute_change"] = (
        result["value"]
        - result["previous_year_value"]
    ).where(
        consecutive
    )

    valid_previous = (
        consecutive
        & result["previous_year_value"].ne(0)
    )

    result["percentage_change"] = (
        (
            result["value"]
            / result["previous_year_value"]
            - 1
        ) * 100
    ).where(
        valid_previous
    )

    result["annual_observation_gap"] = (
        ~consecutive
    ).astype(bool)

    return result.reset_index(
        drop=True
    )


# ============================================================
# CAGR
# ============================================================

def calculate_cagr(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate compound annual growth rate by country and unit.

    Formula:
        CAGR = ((ending / beginning) ** (1 / years) - 1) * 100

    CAGR is undefined when:
    - The first value is zero or negative.
    - The final value is negative.
    - The observation period is not positive.
    """

    if df.empty:
        return pd.DataFrame(
            columns=[
                "country",
                "unit",
                "start_year",
                "end_year",
                "start_value",
                "end_value",
                "period_years",
                "cagr_pct",
            ]
        )

    records = []

    for (country, unit), group in df.groupby(
        [
            "country",
            "unit",
        ],
        sort=True,
    ):

        group = group.sort_values(
            "year"
        )

        first = group.iloc[0]
        last = group.iloc[-1]

        start_value = float(
            first["value"]
        )

        end_value = float(
            last["value"]
        )

        period = int(
            last["year"] - first["year"]
        )

        cagr = None

        if (
            period > 0
            and start_value > 0
            and end_value >= 0
        ):

            cagr = (
                (
                    end_value
                    / start_value
                ) ** (1 / period)
                - 1
            ) * 100

        records.append({
            "country": country,
            "unit": unit,
            "start_year": int(first["year"]),
            "end_year": int(last["year"]),
            "start_value": start_value,
            "end_value": end_value,
            "period_years": period,
            "cagr_pct": safe_float(cagr),
        })

    return pd.DataFrame(
        records
    )


# ============================================================
# LINEAR TREND
# ============================================================

def calculate_linear_trend(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate a simple historical linear trend.

    The regression uses observed annual values.
    It is descriptive, not a forecasting model.
    """

    if df.empty:
        return pd.DataFrame(
            columns=[
                "country",
                "unit",
                "observations",
                "trend_slope",
                "trend_r_squared",
                "trend_direction",
            ]
        )

    records = []

    for (country, unit), group in df.groupby(
        [
            "country",
            "unit",
        ],
        sort=True,
    ):

        group = group.sort_values(
            "year"
        )

        x = group["year"].to_numpy(
            dtype=float
        )

        y = group["value"].to_numpy(
            dtype=float
        )

        if len(group) < 2:
            slope = None
            r_squared = None
            direction = "INSUFFICIENT_DATA"

        elif np.all(y == y[0]):
            slope = 0.0
            r_squared = 1.0
            direction = "STABLE"

        else:
            slope, intercept = np.polyfit(
                x,
                y,
                1,
            )

            predicted = (
                slope * x + intercept
            )

            ss_total = np.sum(
                (y - y.mean()) ** 2
            )

            ss_residual = np.sum(
                (y - predicted) ** 2
            )

            r_squared = (
                1 - ss_residual / ss_total
            )

            slope = float(
                slope
            )

            r_squared = float(
                np.clip(
                    r_squared,
                    0,
                    1,
                )
            )

            if np.isclose(
                slope,
                0,
                atol=1e-12,
            ):
                direction = "STABLE"

            elif slope > 0:
                direction = "INCREASING"

            else:
                direction = "DECREASING"

        records.append({
            "country": country,
            "unit": unit,
            "observations": int(len(group)),
            "trend_slope": safe_float(slope),
            "trend_r_squared": safe_float(r_squared),
            "trend_direction": direction,
        })

    return pd.DataFrame(
        records
    )


# ============================================================
# VOLATILITY
# ============================================================

def calculate_volatility(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate descriptive variation in annual observations."""

    if df.empty:
        return pd.DataFrame(
            columns=[
                "country",
                "unit",
                "mean_value",
                "standard_deviation",
                "coefficient_of_variation_pct",
            ]
        )

    records = []

    for (country, unit), group in df.groupby(
        [
            "country",
            "unit",
        ],
        sort=True,
    ):

        values = group["value"].astype(
            float
        )

        mean_value = values.mean()

        standard_deviation = values.std(
            ddof=1
        )

        cv = None

        if (
            pd.notna(standard_deviation)
            and mean_value != 0
        ):

            cv = (
                standard_deviation
                / abs(mean_value)
            ) * 100

        records.append({
            "country": country,
            "unit": unit,
            "mean_value": safe_float(mean_value),
            "standard_deviation": safe_float(
                standard_deviation
            ),
            "coefficient_of_variation_pct": safe_float(cv),
        })

    return pd.DataFrame(
        records
    )


# ============================================================
# COMPLETE TREND WORKFLOW
# ============================================================

def analyse_trend(
    df: pd.DataFrame,
    metric: str,
    moving_average_window: int = DEFAULT_MOVING_AVERAGE_WINDOW,
) -> pd.DataFrame:
    """Run the complete historical trend-analysis workflow."""

    moving_average_window = validate_window(
        moving_average_window
    )

    series = prepare_time_series(
        df,
        metric,
    )

    if series.empty:
        return series

    series = calculate_moving_average(
        series,
        window=moving_average_window,
    )

    series = calculate_annual_change(
        series
    )

    cagr = calculate_cagr(
        series
    )

    linear_trend = calculate_linear_trend(
        series
    )

    volatility = calculate_volatility(
        series
    )

    result = series.merge(
        cagr[
            [
                "country",
                "unit",
                "cagr_pct",
            ]
        ],
        on=[
            "country",
            "unit",
        ],
        how="left",
        validate="many_to_one",
    )

    result = result.merge(
        linear_trend[
            [
                "country",
                "unit",
                "trend_slope",
                "trend_r_squared",
                "trend_direction",
            ]
        ],
        on=[
            "country",
            "unit",
        ],
        how="left",
        validate="many_to_one",
    )

    result = result.merge(
        volatility[
            [
                "country",
                "unit",
                "coefficient_of_variation_pct",
            ]
        ],
        on=[
            "country",
            "unit",
        ],
        how="left",
        validate="many_to_one",
    )

    result["analysis_metric"] = metric

    result["analysis_methodology"] = (
        "HISTORICAL_DESCRIPTIVE_TREND"
    )

    result["analysis_generated_at"] = (
        utc_timestamp()
    )

    return result.sort_values(
        [
            "country",
            "unit",
            "year",
        ],
        kind="stable",
    ).reset_index(
        drop=True
    )


# ============================================================
# SUMMARY REPORT
# ============================================================

def generate_trend_summary(
    results: pd.DataFrame,
) -> dict:
    """Generate a compact trend-analysis report."""

    if results.empty:
        return {
            "status": "NO_MATCHING_DATA",
            "generated_at": utc_timestamp(),
            "records": 0,
        }

    required = {
        "country",
        "unit",
        "year",
        "value",
    }

    missing = required - set(results.columns)

    if missing:
        raise ValueError(
            f"Missing summary columns: {sorted(missing)}"
        )

    return {
        "status": "SUCCESS",
        "generated_at": utc_timestamp(),
        "records": int(len(results)),
        "countries": int(
            results["country"].nunique()
        ),
        "units": sorted(
            results["unit"].dropna().astype(str).unique().tolist()
        ),
        "first_year": int(
            results["year"].min()
        ),
        "last_year": int(
            results["year"].max()
        ),
        "average_value": safe_float(
            results["value"].mean()
        ),
        "analysis_methodology": (
            "HISTORICAL_DESCRIPTIVE_TREND"
        ),
        "limitations": [
            "Historical trend analysis is not a forecast.",
            "Different units are analysed separately.",
            "Annual percentage changes require consecutive years.",
            "CAGR is undefined for non-positive starting values.",
            "Linear trends do not establish causation.",
        ],
    }


# ============================================================
# DEMONSTRATION
# ============================================================

if __name__ == "__main__":

    # Synthetic records for demonstration only.

    sample = pd.DataFrame([
        {
            "country": "India",
            "year": 2022,
            "metric": "electricity_generation",
            "value": 900,
            "unit": "GWh",
        },
        {
            "country": "India",
            "year": 2023,
            "metric": "electricity_generation",
            "value": 950,
            "unit": "GWh",
        },
        {
            "country": "India",
            "year": 2024,
            "metric": "electricity_generation",
            "value": 1050,
            "unit": "GWh",
        },
        {
            "country": "India",
            "year": 2025,
            "metric": "electricity_generation",
            "value": 1120,
            "unit": "GWh",
        },
    ])

    result = analyse_trend(
        sample,
        metric="electricity_generation",
        moving_average_window=3,
    )

    print(
        "\nINFRAWISE TREND ANALYSIS"
    )

    print(
        "=" * 70
    )

    print(
        result.to_string(
            index=False
        )
    )

    print(
        "\nTREND SUMMARY"
    )

    print(
        generate_trend_summary(
            result
        )
    )

    print(
        "\nSynthetic records were used."
    )

    print(
        "This analysis describes historical observations; "
        "it is not a forecast."
    )
