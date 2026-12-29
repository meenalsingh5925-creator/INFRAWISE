
"""
INFRAWISE — Forecasting Engine
================================

Annual time-series forecasting for electricity metrics.

Models:
1. Naive Forecast
2. Moving Average Forecast
3. Linear Trend Forecast

Evaluation:
- MAE
- RMSE
- MAPE
- WAPE

Includes:
- Historical data preparation
- Duplicate-year aggregation
- Chronological backtesting
- Model comparison
- Forecast generation
- Forecast metadata

Forecasts are analytical estimates, not operational
electricity dispatch recommendations.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
)


# ============================================================
# CONFIGURATION
# ============================================================

MAX_FORECAST_HORIZON = 20
MIN_HISTORY_OBSERVATIONS = 3

SUPPORTED_MODELS = [
    "naive",
    "moving_average",
    "linear_trend",
]


# ============================================================
# VALIDATION HELPERS
# ============================================================

def validate_horizon(
    horizon: int,
) -> None:
    """Validate forecast horizon."""

    if isinstance(horizon, bool) or not isinstance(
        horizon,
        (int, np.integer),
    ):
        raise TypeError(
            "Forecast horizon must be an integer."
        )

    if horizon < 1 or horizon > MAX_FORECAST_HORIZON:
        raise ValueError(
            f"Horizon must be between 1 and "
            f"{MAX_FORECAST_HORIZON} years."
        )


def validate_history(
    history: pd.DataFrame,
) -> None:
    """Validate prepared historical forecasting data."""

    if not isinstance(history, pd.DataFrame):
        raise TypeError(
            "History must be a pandas DataFrame."
        )

    required = {"year", "value"}

    missing = required - set(history.columns)

    if missing:
        raise ValueError(
            f"Missing historical columns: {sorted(missing)}"
        )

    if history.empty:
        raise ValueError(
            "Historical dataset is empty."
        )

    if len(history) < MIN_HISTORY_OBSERVATIONS:
        raise ValueError(
            "At least three annual observations are required."
        )

    years = pd.to_numeric(
        history["year"],
        errors="coerce",
    )

    values = pd.to_numeric(
        history["value"],
        errors="coerce",
    )

    if years.isna().any() or values.isna().any():
        raise ValueError(
            "Historical data contains invalid year or value entries."
        )

    if not np.isfinite(years.to_numpy()).all():
        raise ValueError(
            "Historical years must be finite."
        )

    if not np.isfinite(values.to_numpy()).all():
        raise ValueError(
            "Historical values must be finite."
        )

    if (years % 1 != 0).any():
        raise ValueError(
            "Historical years must be whole numbers."
        )

    if years.duplicated().any():
        raise ValueError(
            "Historical years must be unique."
        )

    if not years.is_monotonic_increasing:
        raise ValueError(
            "Historical years must be sorted chronologically."
        )


# ============================================================
# HISTORICAL DATA PREPARATION
# ============================================================

def prepare_forecast_data(
    df: pd.DataFrame,
    country: str,
    metric: str,
    unit: str,
) -> pd.DataFrame:
    """Prepare one country's annual metric history."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Input must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Input dataset is empty."
        )

    required = {
        "country",
        "year",
        "metric",
        "value",
        "unit",
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns: {sorted(missing)}"
        )

    for name, value in {
        "country": country,
        "metric": metric,
        "unit": unit,
    }.items():

        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"{name} must be a non-empty string."
            )

    selected = df[
        (
            df["country"]
            .astype(str)
            .str.strip()
            .str.casefold()
            == country.strip().casefold()
        )
        & (
            df["metric"]
            .astype(str)
            .str.strip()
            .str.casefold()
            == metric.strip().casefold()
        )
        & (
            df["unit"]
            .astype(str)
            .str.strip()
            .str.casefold()
            == unit.strip().casefold()
        )
    ].copy()

    if selected.empty:
        raise ValueError(
            "No matching historical records found."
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
        subset=["year", "value"]
    )

    selected = selected[
        np.isfinite(selected["year"])
        & np.isfinite(selected["value"])
    ]

    if selected.empty:
        raise ValueError(
            "No valid numerical historical observations found."
        )

    if (selected["year"] % 1 != 0).any():
        raise ValueError(
            "Historical years must be whole numbers."
        )

    # Aggregate duplicate records within each year.
    selected = (
        selected
        .groupby(
            "year",
            as_index=False,
        )["value"]
        .sum()
        .sort_values("year")
        .reset_index(drop=True)
    )

    selected["year"] = selected["year"].astype(int)

    if len(selected) < MIN_HISTORY_OBSERVATIONS:
        raise ValueError(
            "At least three valid annual observations "
            "are required after aggregation."
        )

    validate_history(selected)

    return selected


# ============================================================
# FORECAST OUTPUT HELPER
# ============================================================

def _create_forecast_frame(
    history: pd.DataFrame,
    forecast_values,
    horizon: int,
) -> pd.DataFrame:
    """Create a standard forecast output DataFrame."""

    last_year = int(
        history["year"].max()
    )

    values = np.asarray(
        forecast_values,
        dtype=float,
    )

    if len(values) != horizon:
        raise ValueError(
            "Forecast output does not match requested horizon."
        )

    if not np.isfinite(values).all():
        raise ValueError(
            "Forecast contains non-finite values."
        )

    return pd.DataFrame({
        "year": np.arange(
            last_year + 1,
            last_year + horizon + 1,
        ),
        "forecast": values,
    })


# ============================================================
# NAIVE FORECAST
# ============================================================

def naive_forecast(
    history: pd.DataFrame,
    horizon: int,
) -> pd.DataFrame:
    """Repeat the most recent observed value."""

    validate_horizon(horizon)
    validate_history(history)

    last_value = float(
        history.iloc[-1]["value"]
    )

    return _create_forecast_frame(
        history,
        [last_value] * horizon,
        horizon,
    )


# ============================================================
# MOVING AVERAGE FORECAST
# ============================================================

def moving_average_forecast(
    history: pd.DataFrame,
    horizon: int,
    window: int = 3,
) -> pd.DataFrame:
    """Forecast using the latest rolling average."""

    validate_horizon(horizon)
    validate_history(history)

    if isinstance(window, bool) or not isinstance(
        window,
        (int, np.integer),
    ):
        raise TypeError(
            "Window must be an integer."
        )

    if window < 1:
        raise ValueError(
            "Window must be at least 1."
        )

    if window > len(history):
        raise ValueError(
            "Window cannot exceed available history."
        )

    average = float(
        history["value"].tail(window).mean()
    )

    return _create_forecast_frame(
        history,
        [average] * horizon,
        horizon,
    )


# ============================================================
# LINEAR TREND FORECAST
# ============================================================

def linear_trend_forecast(
    history: pd.DataFrame,
    horizon: int,
) -> pd.DataFrame:
    """Fit linear regression to historical observations."""

    validate_horizon(horizon)
    validate_history(history)

    model = LinearRegression()

    X = history[["year"]].to_numpy(
        dtype=float
    )

    y = history["value"].to_numpy(
        dtype=float
    )

    model.fit(X, y)

    last_year = int(
        history["year"].max()
    )

    future = pd.DataFrame({
        "year": np.arange(
            last_year + 1,
            last_year + horizon + 1,
        ),
    })

    predictions = model.predict(
        future[["year"]].to_numpy(
            dtype=float
        )
    )

    return _create_forecast_frame(
        history,
        predictions,
        horizon,
    )


# ============================================================
# FORECAST EVALUATION
# ============================================================

def evaluate_predictions(
    actual,
    predicted,
) -> dict:
    """Calculate forecasting error metrics."""

    actual = np.asarray(
        actual,
        dtype=float,
    )

    predicted = np.asarray(
        predicted,
        dtype=float,
    )

    if actual.ndim != 1 or predicted.ndim != 1:
        raise ValueError(
            "Actual and predicted values must be one-dimensional."
        )

    if (
        len(actual) != len(predicted)
        or len(actual) == 0
    ):
        raise ValueError(
            "Actual and predicted arrays must have equal non-zero length."
        )

    if (
        not np.isfinite(actual).all()
        or not np.isfinite(predicted).all()
    ):
        raise ValueError(
            "Evaluation arrays must contain finite values."
        )

    mae = mean_absolute_error(
        actual,
        predicted,
    )

    rmse = np.sqrt(
        mean_squared_error(
            actual,
            predicted,
        )
    )

    nonzero = actual != 0

    mape = (
        np.mean(
            np.abs(
                (
                    actual[nonzero]
                    - predicted[nonzero]
                )
                / actual[nonzero]
            )
        ) * 100
        if nonzero.any()
        else np.nan
    )

    denominator = np.sum(
        np.abs(actual)
    )

    wape = (
        np.sum(
            np.abs(actual - predicted)
        )
        / denominator
        * 100
        if denominator > 0
        else np.nan
    )

    return {
        "MAE": float(mae),
        "RMSE": float(rmse),
        "MAPE_percent": float(mape),
        "WAPE_percent": float(wape),
    }


# ============================================================
# WALK-FORWARD BACKTESTING
# ============================================================

def backtest_forecast_models(
    history: pd.DataFrame,
    min_train_size: int = 3,
) -> pd.DataFrame:
    """
    Evaluate models using expanding-window one-step forecasts.

    Each prediction uses only observations available before
    its corresponding target year.
    """

    validate_history(history)

    if isinstance(min_train_size, bool) or not isinstance(
        min_train_size,
        int,
    ):
        raise TypeError(
            "Minimum training size must be an integer."
        )

    if min_train_size < 3:
        raise ValueError(
            "Minimum training size must be at least 3."
        )

    if min_train_size >= len(history):
        raise ValueError(
            "Minimum training size must leave at least "
            "one observation for evaluation."
        )

    records = []

    for position in range(
        min_train_size,
        len(history),
    ):

        training = history.iloc[
            :position
        ].copy()

        actual_row = history.iloc[
            position
        ]

        actual = float(
            actual_row["value"]
        )

        target_year = int(
            actual_row["year"]
        )

        predictions = {
            "naive": float(
                naive_forecast(
                    training,
                    1,
                ).iloc[0]["forecast"]
            ),

            "moving_average": float(
                moving_average_forecast(
                    training,
                    1,
                    window=min(
                        3,
                        len(training),
                    ),
                ).iloc[0]["forecast"]
            ),

            "linear_trend": float(
                linear_trend_forecast(
                    training,
                    1,
                ).iloc[0]["forecast"]
            ),
        }

        for model_name, prediction in predictions.items():

            records.append({
                "year": target_year,
                "model": model_name,
                "actual": actual,
                "predicted": prediction,
                "absolute_error": abs(
                    actual - prediction
                ),
            })

    return pd.DataFrame(
        records,
        columns=[
            "year",
            "model",
            "actual",
            "predicted",
            "absolute_error",
        ],
    )


# ============================================================
# MODEL COMPARISON
# ============================================================

def compare_forecast_models(
    backtest_results: pd.DataFrame,
) -> pd.DataFrame:
    """Compare forecasting models using backtest predictions."""

    required = {
        "model",
        "actual",
        "predicted",
    }

    missing = required - set(
        backtest_results.columns
    )

    if missing:
        raise ValueError(
            f"Backtest results missing columns: {sorted(missing)}"
        )

    if backtest_results.empty:
        raise ValueError(
            "Backtest results are empty."
        )

    records = []

    for model_name, group in backtest_results.groupby(
        "model"
    ):

        metrics = evaluate_predictions(
            group["actual"].to_numpy(),
            group["predicted"].to_numpy(),
        )

        records.append({
            "model": model_name,
            "observations": len(group),
            **metrics,
        })

    comparison = pd.DataFrame(records)

    return (
        comparison
        .sort_values(
            "WAPE_percent",
            na_position="last",
        )
        .reset_index(drop=True)
    )


# ============================================================
# COMPLETE FORECAST WORKFLOW
# ============================================================

def run_forecast(
    df: pd.DataFrame,
    country: str,
    metric: str,
    unit: str,
    horizon: int = 3,
) -> dict:
    """Prepare history and run all baseline forecasting methods."""

    validate_horizon(horizon)

    history = prepare_forecast_data(
        df,
        country,
        metric,
        unit,
    )

    naive = naive_forecast(
        history,
        horizon,
    )

    moving_average = moving_average_forecast(
        history,
        horizon,
    )

    linear_trend = linear_trend_forecast(
        history,
        horizon,
    )

    return {
        "history": history,

        "naive": naive,

        "moving_average": moving_average,

        "linear_trend": linear_trend,

        "metadata": {
            "country": country,
            "metric": metric,
            "unit": unit,
            "historical_observations": len(history),
            "historical_start_year": int(
                history["year"].min()
            ),
            "historical_end_year": int(
                history["year"].max()
            ),
            "forecast_horizon": horizon,
            "models": SUPPORTED_MODELS.copy(),
            "methodology": (
                "Baseline annual time-series forecasting"
            ),
            "uncertainty_intervals_available": False,
        },
    }


# ============================================================
# DEMONSTRATION
# ============================================================

if __name__ == "__main__":

    # Synthetic test data, not measured electricity statistics.

    sample = pd.DataFrame({
        "country": ["India"] * 6,

        "year": [
            2020,
            2021,
            2022,
            2023,
            2024,
            2025,
        ],

        "metric": [
            "electricity_generation"
        ] * 6,

        "value": [
            800,
            840,
            880,
            910,
            960,
            1000,
        ],

        "unit": ["GWh"] * 6,
    })

    results = run_forecast(
        sample,
        country="India",
        metric="electricity_generation",
        unit="GWh",
        horizon=3,
    )

    print("\nINFRAWISE FORECASTING ENGINE")
    print("=" * 60)

    for model_name in SUPPORTED_MODELS:

        print(
            f"\n{model_name.upper()} FORECAST"
        )

        print(
            results[model_name].to_string(
                index=False
            )
        )

    backtest = backtest_forecast_models(
        results["history"]
    )

    comparison = compare_forecast_models(
        backtest
    )

    print("\nMODEL COMPARISON")

    print(
        comparison.to_string(
            index=False
        )
    )

    print("\nFORECAST METADATA")

    for key, value in results["metadata"].items():
        print(f"{key}: {value}")

    print("\nFORECAST ENGINE DEMONSTRATION COMPLETED")
    print(
        "Note: Forecasts use synthetic test observations."
    )
