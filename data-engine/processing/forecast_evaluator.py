
"""
INFRAWISE — Forecast Model Evaluator
=====================================

Evaluates annual forecasting models using chronological
holdout validation and expanding-window backtesting.

Models:
1. Naive
2. Moving Average
3. Linear Regression

Metrics:
- MAE
- RMSE
- MAPE
- WAPE
- sMAPE

Important:
Model evaluation is based on historical observations.
It does not establish operational forecasting accuracy.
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

MIN_OBSERVATIONS = 4

DEFAULT_MOVING_AVERAGE_WINDOW = 3

MODEL_NAMES = [
    "Naive",
    "Moving Average",
    "Linear Regression",
]


# ============================================================
# DATA VALIDATION
# ============================================================

def prepare_evaluation_data(
    history: pd.DataFrame,
) -> pd.DataFrame:
    """Validate and prepare annual historical observations."""

    if not isinstance(history, pd.DataFrame):
        raise TypeError(
            "History must be a pandas DataFrame."
        )

    if history.empty:
        raise ValueError(
            "History cannot be empty."
        )

    required = {
        "year",
        "value",
    }

    missing = required - set(
        history.columns
    )

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    data = history[
        ["year", "value"]
    ].copy()

    data["year"] = pd.to_numeric(
        data["year"],
        errors="coerce",
    )

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    data = data.dropna(
        subset=["year", "value"]
    )

    data = data[
        np.isfinite(data["year"])
        & np.isfinite(data["value"])
    ]

    if data.empty:
        raise ValueError(
            "No valid numerical observations remain."
        )

    if (data["year"] % 1 != 0).any():
        raise ValueError(
            "Annual year values must be whole numbers."
        )

    data["year"] = data["year"].astype(int)

    data = data.sort_values(
        "year"
    ).reset_index(
        drop=True
    )

    if data["year"].duplicated().any():
        raise ValueError(
            "History must have unique annual observations."
        )

    if len(data) < MIN_OBSERVATIONS:
        raise ValueError(
            f"At least {MIN_OBSERVATIONS} observations are required."
        )

    return data


# ============================================================
# METRIC CALCULATIONS
# ============================================================

def calculate_metrics(
    actual,
    predicted,
) -> dict:
    """Calculate forecasting evaluation metrics."""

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
            "Evaluation values must be finite."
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

    absolute_sum = np.sum(
        np.abs(actual)
    )

    wape = (
        np.sum(
            np.abs(actual - predicted)
        )
        / absolute_sum
        * 100
        if absolute_sum > 0
        else np.nan
    )

    smape_denominator = (
        np.abs(actual)
        + np.abs(predicted)
    )

    valid_smape = (
        smape_denominator > 0
    )

    smape = (
        np.mean(
            2
            * np.abs(
                actual[valid_smape]
                - predicted[valid_smape]
            )
            / smape_denominator[valid_smape]
        ) * 100
        if valid_smape.any()
        else 0.0
    )

    return {
        "MAE": float(mae),
        "RMSE": float(rmse),
        "MAPE_percent": float(mape),
        "WAPE_percent": float(wape),
        "sMAPE_percent": float(smape),
    }


# ============================================================
# MODEL PREDICTIONS
# ============================================================

def _predict_naive(
    train: pd.DataFrame,
    test: pd.DataFrame,
) -> np.ndarray:
    """Repeat the last observed training value."""

    last_value = float(
        train["value"].iloc[-1]
    )

    return np.repeat(
        last_value,
        len(test),
    )


def _predict_moving_average(
    train: pd.DataFrame,
    test: pd.DataFrame,
    window: int = DEFAULT_MOVING_AVERAGE_WINDOW,
) -> np.ndarray:
    """Repeat the latest moving average."""

    if window < 1:
        raise ValueError(
            "Moving average window must be positive."
        )

    recent = train["value"].tail(
        min(window, len(train))
    )

    average = float(
        recent.mean()
    )

    return np.repeat(
        average,
        len(test),
    )


def _predict_linear_regression(
    train: pd.DataFrame,
    test: pd.DataFrame,
) -> np.ndarray:
    """Fit linear regression using training observations only."""

    if len(train) < 2:
        raise ValueError(
            "Linear regression requires at least two training observations."
        )

    model = LinearRegression()

    model.fit(
        train[["year"]].to_numpy(
            dtype=float
        ),
        train["value"].to_numpy(
            dtype=float
        ),
    )

    return model.predict(
        test[["year"]].to_numpy(
            dtype=float
        )
    )


def generate_model_predictions(
    train: pd.DataFrame,
    test: pd.DataFrame,
) -> dict:
    """Generate predictions from all supported baseline models."""

    if train.empty or test.empty:
        raise ValueError(
            "Training and testing datasets cannot be empty."
        )

    return {
        "Naive": _predict_naive(
            train,
            test,
        ),

        "Moving Average": _predict_moving_average(
            train,
            test,
        ),

        "Linear Regression": _predict_linear_regression(
            train,
            test,
        ),
    }


# ============================================================
# CHRONOLOGICAL HOLDOUT EVALUATION
# ============================================================

def evaluate_models(
    history: pd.DataFrame,
    test_size: int = 2,
) -> pd.DataFrame:
    """
    Compare baseline forecasting models using a chronological holdout.

    The most recent observations are reserved for testing.
    """

    data = prepare_evaluation_data(
        history
    )

    if isinstance(test_size, bool) or not isinstance(
        test_size,
        (int, np.integer),
    ):
        raise TypeError(
            "Test size must be an integer."
        )

    if test_size < 1:
        raise ValueError(
            "Test size must be at least 1."
        )

    if len(data) <= test_size:
        raise ValueError(
            "Training data must contain observations."
        )

    train = data.iloc[
        :-test_size
    ].copy()

    test = data.iloc[
        -test_size:
    ].copy()

    if len(train) < 3:
        raise ValueError(
            "At least three training observations are required."
        )

    actual = test["value"].to_numpy(
        dtype=float
    )

    predictions = generate_model_predictions(
        train,
        test,
    )

    results = []

    for model_name, predicted in predictions.items():

        metrics = calculate_metrics(
            actual,
            predicted,
        )

        results.append({
            "model": model_name,
            **metrics,
            "training_observations": len(train),
            "testing_observations": len(test),
            "training_start_year": int(
                train["year"].min()
            ),
            "training_end_year": int(
                train["year"].max()
            ),
            "testing_start_year": int(
                test["year"].min()
            ),
            "testing_end_year": int(
                test["year"].max()
            ),
        })

    comparison = pd.DataFrame(
        results
    )

    comparison = comparison.sort_values(
        ["MAE", "RMSE"],
        ascending=True,
        na_position="last",
    ).reset_index(
        drop=True
    )

    comparison["rank"] = np.arange(
        1,
        len(comparison) + 1,
    )

    return comparison


# ============================================================
# HOLDOUT PREDICTION DETAILS
# ============================================================

def get_holdout_predictions(
    history: pd.DataFrame,
    test_size: int = 2,
) -> pd.DataFrame:
    """Return actual and predicted values for every holdout year."""

    data = prepare_evaluation_data(
        history
    )

    if isinstance(test_size, bool) or not isinstance(
        test_size,
        (int, np.integer),
    ):
        raise TypeError(
            "Test size must be an integer."
        )

    if test_size < 1 or len(data) - test_size < 3:
        raise ValueError(
            "Holdout must leave at least three training observations."
        )

    train = data.iloc[
        :-test_size
    ].copy()

    test = data.iloc[
        -test_size:
    ].copy()

    predictions = generate_model_predictions(
        train,
        test,
    )

    records = []

    for model_name, predicted in predictions.items():

        for index, (_, row) in enumerate(
            test.iterrows()
        ):

            actual = float(
                row["value"]
            )

            prediction = float(
                predicted[index]
            )

            records.append({
                "model": model_name,
                "year": int(row["year"]),
                "actual": actual,
                "predicted": prediction,
                "error": actual - prediction,
                "absolute_error": abs(
                    actual - prediction
                ),
            })

    return pd.DataFrame(
        records
    )


# ============================================================
# EXPANDING-WINDOW BACKTESTING
# ============================================================

def run_expanding_backtest(
    history: pd.DataFrame,
    min_train_size: int = 3,
) -> pd.DataFrame:
    """
    Evaluate models using expanding-window one-step predictions.

    Each model is retrained using only the observations
    available before the target year.
    """

    data = prepare_evaluation_data(
        history
    )

    if isinstance(min_train_size, bool) or not isinstance(
        min_train_size,
        (int, np.integer),
    ):
        raise TypeError(
            "Minimum training size must be an integer."
        )

    if min_train_size < 3:
        raise ValueError(
            "Minimum training size must be at least 3."
        )

    if min_train_size >= len(data):
        raise ValueError(
            "Minimum training size must leave testing observations."
        )

    records = []

    for position in range(
        min_train_size,
        len(data),
    ):

        train = data.iloc[
            :position
        ].copy()

        test = data.iloc[
            position:position + 1
        ].copy()

        actual = float(
            test["value"].iloc[0]
        )

        year = int(
            test["year"].iloc[0]
        )

        predictions = generate_model_predictions(
            train,
            test,
        )

        for model_name, predicted in predictions.items():

            prediction = float(
                predicted[0]
            )

            records.append({
                "year": year,
                "model": model_name,
                "actual": actual,
                "predicted": prediction,
                "error": actual - prediction,
                "absolute_error": abs(
                    actual - prediction
                ),
                "training_observations": len(train),
            })

    return pd.DataFrame(
        records
    )


# ============================================================
# BACKTEST SUMMARY
# ============================================================

def summarize_backtest(
    backtest_results: pd.DataFrame,
) -> pd.DataFrame:
    """Summarize performance across expanding-window predictions."""

    required = {
        "model",
        "actual",
        "predicted",
    }

    if not isinstance(
        backtest_results,
        pd.DataFrame,
    ):
        raise TypeError(
            "Backtest results must be a DataFrame."
        )

    missing = required - set(
        backtest_results.columns
    )

    if missing:
        raise ValueError(
            f"Missing backtest columns: {sorted(missing)}"
        )

    if backtest_results.empty:
        raise ValueError(
            "Backtest results are empty."
        )

    results = []

    for model_name, group in backtest_results.groupby(
        "model"
    ):

        metrics = calculate_metrics(
            group["actual"].to_numpy(),
            group["predicted"].to_numpy(),
        )

        results.append({
            "model": model_name,
            "observations": len(group),
            **metrics,
        })

    summary = pd.DataFrame(
        results
    )

    summary = summary.sort_values(
        ["MAE", "RMSE"],
        ascending=True,
        na_position="last",
    ).reset_index(
        drop=True
    )

    summary["rank"] = np.arange(
        1,
        len(summary) + 1,
    )

    return summary


# ============================================================
# BEST MODEL IDENTIFICATION
# ============================================================

def identify_best_model(
    comparison: pd.DataFrame,
    metric: str = "WAPE_percent",
) -> str:
    """Identify the model with the lowest selected error metric."""

    if comparison.empty:
        raise ValueError(
            "Model comparison is empty."
        )

    if "model" not in comparison.columns:
        raise ValueError(
            "Comparison must contain a model column."
        )

    if metric not in comparison.columns:
        raise ValueError(
            f"Metric '{metric}' is unavailable."
        )

    valid = comparison.dropna(
        subset=[metric]
    )

    if valid.empty:
        raise ValueError(
            "No valid model evaluation scores are available."
        )

    best = valid.sort_values(
        metric,
        ascending=True,
    ).iloc[0]

    return str(
        best["model"]
    )


# ============================================================
# COMPLETE EVALUATION WORKFLOW
# ============================================================

def run_model_evaluation(
    history: pd.DataFrame,
    test_size: int = 2,
    min_train_size: int = 3,
) -> dict:
    """Run holdout evaluation and expanding-window backtesting."""

    data = prepare_evaluation_data(
        history
    )

    holdout_comparison = evaluate_models(
        data,
        test_size=test_size,
    )

    holdout_predictions = get_holdout_predictions(
        data,
        test_size=test_size,
    )

    backtest = run_expanding_backtest(
        data,
        min_train_size=min_train_size,
    )

    backtest_summary = summarize_backtest(
        backtest
    )

    best_holdout_model = identify_best_model(
        holdout_comparison,
        metric="WAPE_percent",
    )

    best_backtest_model = identify_best_model(
        backtest_summary,
        metric="WAPE_percent",
    )

    return {
        "holdout_comparison": holdout_comparison,
        "holdout_predictions": holdout_predictions,
        "expanding_backtest": backtest,
        "backtest_summary": backtest_summary,
        "best_holdout_model": best_holdout_model,
        "best_backtest_model": best_backtest_model,
        "metadata": {
            "historical_observations": len(data),
            "historical_start_year": int(
                data["year"].min()
            ),
            "historical_end_year": int(
                data["year"].max()
            ),
            "holdout_size": test_size,
            "minimum_training_size": min_train_size,
            "evaluation_method": (
                "Chronological holdout and expanding-window backtesting"
            ),
            "models_evaluated": MODEL_NAMES.copy(),
        },
    }


# ============================================================
# DEMONSTRATION
# ============================================================

if __name__ == "__main__":

    # Synthetic observations for demonstration only.

    sample = pd.DataFrame({
        "year": [
            2018,
            2019,
            2020,
            2021,
            2022,
            2023,
            2024,
            2025,
        ],

        "value": [
            700,
            730,
            760,
            800,
            835,
            870,
            910,
            950,
        ],
    })

    results = run_model_evaluation(
        sample,
        test_size=2,
        min_train_size=3,
    )

    print("\nINFRAWISE FORECAST MODEL EVALUATION")
    print("=" * 65)

    print("\nHOLDOUT MODEL COMPARISON")

    print(
        results["holdout_comparison"].to_string(
            index=False
        )
    )

    print("\nHOLDOUT PREDICTIONS")

    print(
        results["holdout_predictions"].to_string(
            index=False
        )
    )

    print("\nEXPANDING-WINDOW BACKTEST SUMMARY")

    print(
        results["backtest_summary"].to_string(
            index=False
        )
    )

    print("\nBEST HOLDOUT MODEL:")
    print(
        results["best_holdout_model"]
    )

    print("\nBEST BACKTEST MODEL:")
    print(
        results["best_backtest_model"]
    )

    print("\nFORECAST EVALUATOR DEMONSTRATION COMPLETED")
    print(
        "Note: Synthetic observations were used."
    )
