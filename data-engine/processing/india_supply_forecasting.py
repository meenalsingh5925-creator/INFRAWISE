
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error


# ============================================================
# INFRAWISE | INDIA SUPPLY FORECASTING V2
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
    / "demand_supply"
    / "india_demand_supply_cleaned.csv"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
    / "forecast_analytics"
)

MODULE_VERSION = "2.0.0"

TARGET = "energy_requirement"

FORECAST_HORIZON = 12

TEST_MONTHS = 24

MIN_TRAIN_MONTHS = 36

MAX_ROLLING_FOLDS = 5

ROLLING_VALIDATION_HORIZON = 12

RANDOM_STATE = 42

LAGS = [1, 2, 3, 6, 12]

FEATURE_COLUMNS = [
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_6",
    "lag_12",
    "rolling_mean_3",
    "rolling_mean_6",
    "rolling_mean_12",
    "month",
    "year",
]


# ============================================================
# ATOMIC OUTPUT UTILITIES
# ============================================================

def atomic_save_csv(dataframe, path):

    temporary = path.with_name(
        path.stem + ".tmp" + path.suffix
    )

    dataframe.to_csv(
        temporary,
        index=False,
    )

    os.replace(
        temporary,
        path,
    )


def atomic_save_json(data, path):

    temporary = path.with_name(
        path.stem + ".tmp" + path.suffix
    )

    with open(
        temporary,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            default=str,
        )

    os.replace(
        temporary,
        path,
    )


# ============================================================
# METRICS
# ============================================================

def calculate_metrics(actual, predicted):

    actual = np.asarray(
        actual,
        dtype=float,
    )

    predicted = np.asarray(
        predicted,
        dtype=float,
    )

    if len(actual) != len(predicted):

        raise ValueError(
            "Actual and predicted arrays have different lengths."
        )

    if len(actual) == 0:

        raise ValueError(
            "Cannot calculate metrics on empty arrays."
        )

    valid = (
        np.isfinite(actual)
        & np.isfinite(predicted)
    )

    actual = actual[valid]
    predicted = predicted[valid]

    if len(actual) == 0:

        raise ValueError(
            "No valid observations for metric calculation."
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

    if nonzero.any():

        mape = np.mean(
            np.abs(
                (
                    actual[nonzero]
                    - predicted[nonzero]
                )
                / actual[nonzero]
            )
        ) * 100

    else:

        mape = np.nan

    wape_denominator = np.abs(actual).sum()

    if wape_denominator > 0:

        wape = (
            np.abs(actual - predicted).sum()
            / wape_denominator
            * 100
        )

    else:

        wape = np.nan

    return {

        "mae": float(mae),

        "rmse": float(rmse),

        "mape_pct": float(mape),

        "wape_pct": float(wape),

    }


# ============================================================
# DATA LOADING
# ============================================================

def load_data():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Dataset not found: {INPUT_FILE}"
        )

    df = pd.read_csv(
        INPUT_FILE,
        low_memory=False,
    )

    if df.empty:

        raise ValueError(
            "India demand-supply dataset is empty."
        )

    df.columns = [
        str(column).strip().lower()
        for column in df.columns
    ]

    if df.columns.duplicated().any():

        raise ValueError(
            "Duplicate columns detected after normalization."
        )

    required_columns = [
        "date",
        "level",
        "energy_requirement",
        "energy_supplied",
        "energy_not_supplied",
    ]

    missing = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Missing required columns: {missing}"
        )

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
    )

    df["level"] = (
        df["level"]
        .astype("string")
        .str.strip()
        .str.lower()
    )

    df = df[
        df["level"] == "all india"
    ].copy()

    if df.empty:

        raise ValueError(
            "No national All India observations found."
        )

    numeric_audit = {}

    for column in [
        "energy_requirement",
        "energy_supplied",
        "energy_not_supplied",
    ]:

        original_non_null = int(
            df[column].notna().sum()
        )

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        df[column] = df[column].replace(
            [np.inf, -np.inf],
            np.nan,
        )

        numeric_audit[column] = {

            "source_non_null": original_non_null,

            "valid_numeric": int(
                df[column].notna().sum()
            ),

            "invalid_numeric": int(
                original_non_null
                - df[column].notna().sum()
            ),

        }

    audit = {

        "national_records": int(len(df)),

        "invalid_dates": int(
            df["date"].isna().sum()
        ),

        "numeric_conversion": numeric_audit,

    }

    df = df.dropna(
        subset=[
            "date",
            TARGET,
        ]
    ).copy()

    df["date"] = (
        df["date"]
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    df = df.sort_values(
        "date"
    )

    if df["date"].duplicated().any():

        duplicates = df.loc[
            df["date"].duplicated(keep=False),
            "date",
        ].astype(str).tolist()

        raise ValueError(
            "Duplicate national monthly records detected: "
            + ", ".join(duplicates[:10])
        )

    # The forecasting target must be non-negative.
    # Do not silently remove invalid business observations.

    if (df[TARGET] < 0).any():

        raise ValueError(
            "Negative national energy requirement values detected."
        )

    series = (
        df.set_index("date")[TARGET]
        .astype(float)
        .sort_index()
    )

    if len(series) < MIN_TRAIN_MONTHS + TEST_MONTHS:

        raise ValueError(
            "Insufficient observations. Required at least "
            f"{MIN_TRAIN_MONTHS + TEST_MONTHS}; "
            f"found {len(series)}."
        )

    expected_dates = pd.date_range(
        start=series.index.min(),
        end=series.index.max(),
        freq="MS",
    )

    missing_dates = expected_dates.difference(
        series.index,
    )

    if len(missing_dates) > 0:

        raise ValueError(
            "Missing monthly observations detected: "
            + ", ".join(
                str(date.date())
                for date in missing_dates[:15]
            )
        )

    if not np.isfinite(series.values).all():

        raise ValueError(
            "Non-finite target values detected."
        )

    return series, audit


# ============================================================
# FEATURE ENGINEERING
# ============================================================

def build_features(series):

    data = pd.DataFrame({
        "target": series.astype(float),
    })

    for lag in LAGS:

        data[f"lag_{lag}"] = (
            data["target"].shift(lag)
        )

    data["rolling_mean_3"] = (
        data["target"]
        .shift(1)
        .rolling(3)
        .mean()
    )

    data["rolling_mean_6"] = (
        data["target"]
        .shift(1)
        .rolling(6)
        .mean()
    )

    data["rolling_mean_12"] = (
        data["target"]
        .shift(1)
        .rolling(12)
        .mean()
    )

    data["month"] = data.index.month

    data["year"] = data.index.year

    return data.dropna()


# ============================================================
# RANDOM FOREST
# ============================================================

def create_random_forest():

    return RandomForestRegressor(
        n_estimators=300,
        max_depth=5,
        min_samples_leaf=2,
        max_features=0.8,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )


def predict_random_forest(
    model,
    history,
    date,
):

    if len(history) < 12:

        raise ValueError(
            "Random Forest requires at least 12 historical months."
        )

    row = {

        "lag_1": history[-1],

        "lag_2": history[-2],

        "lag_3": history[-3],

        "lag_6": history[-6],

        "lag_12": history[-12],

        "rolling_mean_3": np.mean(
            history[-3:]
        ),

        "rolling_mean_6": np.mean(
            history[-6:]
        ),

        "rolling_mean_12": np.mean(
            history[-12:]
        ),

        "month": date.month,

        "year": date.year,

    }

    features = pd.DataFrame(
        [row],
        columns=FEATURE_COLUMNS,
    )

    return float(
        model.predict(features)[0]
    )


# ============================================================
# FORECAST STRATEGIES
# ============================================================

def forecast_naive(history, horizon):

    return np.repeat(
        float(history[-1]),
        horizon,
    )


def forecast_seasonal_naive(history, horizon):

    history = list(
        np.asarray(history, dtype=float)
    )

    predictions = []

    for _ in range(horizon):

        prediction = float(
            history[-12]
        )

        predictions.append(
            prediction
        )

        history.append(
            prediction
        )

    return np.asarray(
        predictions,
        dtype=float,
    )


def forecast_trailing_mean(history, horizon):

    history = list(
        np.asarray(history, dtype=float)
    )

    predictions = []

    for _ in range(horizon):

        prediction = float(
            np.mean(history[-12:])
        )

        predictions.append(
            prediction
        )

        history.append(
            prediction
        )

    return np.asarray(
        predictions,
        dtype=float,
    )


def forecast_random_forest(
    training_series,
    horizon,
):

    training_features = build_features(
        training_series
    )

    if training_features.empty:

        raise ValueError(
            "Insufficient training observations for Random Forest."
        )

    model = create_random_forest()

    model.fit(
        training_features[FEATURE_COLUMNS],
        training_features["target"],
    )

    history = list(
        training_series.astype(float).values
    )

    future_dates = pd.date_range(
        start=training_series.index[-1]
        + pd.offsets.MonthBegin(1),
        periods=horizon,
        freq="MS",
    )

    predictions = []

    for date in future_dates:

        prediction = predict_random_forest(
            model,
            history,
            date,
        )

        predictions.append(
            prediction
        )

        history.append(
            prediction
        )

    return np.asarray(
        predictions,
        dtype=float,
    )


def generate_predictions(
    model_name,
    training_series,
    horizon,
):

    if model_name == "Naive":

        return forecast_naive(
            training_series.values,
            horizon,
        )

    if model_name == "Seasonal Naive (12)":

        return forecast_seasonal_naive(
            training_series.values,
            horizon,
        )

    if model_name == "Trailing Mean (12)":

        return forecast_trailing_mean(
            training_series.values,
            horizon,
        )

    if model_name == "Random Forest":

        return forecast_random_forest(
            training_series,
            horizon,
        )

    raise ValueError(
        f"Unsupported model: {model_name}"
    )


# ============================================================
# ROLLING-ORIGIN VALIDATION
# ============================================================

def build_validation_origins(series):

    total = len(series)

    horizon = ROLLING_VALIDATION_HORIZON

    latest_origin = total - horizon

    earliest_origin = max(
        MIN_TRAIN_MONTHS,
        latest_origin
        - (MAX_ROLLING_FOLDS - 1) * horizon,
    )

    origins = list(
        range(
            earliest_origin,
            latest_origin + 1,
            horizon,
        )
    )

    if not origins:

        raise ValueError(
            "Unable to create rolling validation folds."
        )

    return origins


def run_rolling_validation(series):

    model_names = [
        "Naive",
        "Seasonal Naive (12)",
        "Trailing Mean (12)",
        "Random Forest",
    ]

    origins = build_validation_origins(
        series
    )

    fold_rows = []

    prediction_rows = []

    for fold_number, origin in enumerate(
        origins,
        start=1,
    ):

        training = series.iloc[:origin]

        validation = series.iloc[
            origin:
            origin + ROLLING_VALIDATION_HORIZON
        ]

        if len(validation) != ROLLING_VALIDATION_HORIZON:

            continue

        for model_name in model_names:

            predictions = generate_predictions(
                model_name,
                training,
                len(validation),
            )

            metrics = calculate_metrics(
                validation.values,
                predictions,
            )

            fold_rows.append({

                "fold": fold_number,

                "model": model_name,

                "training_observations": len(training),

                "validation_observations": len(validation),

                **metrics,

            })

            for index, date in enumerate(validation.index):

                prediction_rows.append({

                    "fold": fold_number,

                    "date": date,

                    "model": model_name,

                    "actual_requirement": float(
                        validation.iloc[index]
                    ),

                    "predicted_requirement": float(
                        predictions[index]
                    ),

                })

    fold_metrics = pd.DataFrame(
        fold_rows
    )

    predictions = pd.DataFrame(
        prediction_rows
    )

    if fold_metrics.empty or predictions.empty:

        raise ValueError(
            "Rolling-origin validation produced no results."
        )

    pooled_rows = []

    for model_name in model_names:

        model_predictions = predictions[
            predictions["model"] == model_name
        ]

        metrics = calculate_metrics(
            model_predictions["actual_requirement"],
            model_predictions["predicted_requirement"],
        )

        pooled_rows.append({

            "model": model_name,

            "validation_folds": int(
                model_predictions["fold"].nunique()
            ),

            "validation_observations": int(
                len(model_predictions)
            ),

            **metrics,

        })

    comparison = pd.DataFrame(
        pooled_rows
    ).sort_values(
        [
            "wape_pct",
            "mae",
        ],
        na_position="last",
    ).reset_index(
        drop=True
    )

    if comparison["wape_pct"].isna().all():

        raise ValueError(
            "All candidate model WAPE values are unavailable."
        )

    best_model = str(
        comparison.iloc[0]["model"]
    )

    return (
        comparison,
        fold_metrics,
        predictions,
        best_model,
    )


# ============================================================
# FINAL HOLDOUT VALIDATION
# ============================================================

def run_holdout_validation(series):

    train = series.iloc[:-TEST_MONTHS]

    test = series.iloc[-TEST_MONTHS:]

    model_names = [
        "Naive",
        "Seasonal Naive (12)",
        "Trailing Mean (12)",
        "Random Forest",
    ]

    prediction_columns = {}

    rows = []

    for model_name in model_names:

        predictions = generate_predictions(
            model_name,
            train,
            len(test),
        )

        prediction_columns[model_name] = predictions

        metrics = calculate_metrics(
            test.values,
            predictions,
        )

        rows.append({

            "model": model_name,

            "training_observations": len(train),

            "validation_observations": len(test),

            **metrics,

        })

    comparison = pd.DataFrame(
        rows
    ).sort_values(
        "wape_pct",
        na_position="last",
    ).reset_index(
        drop=True
    )

    validation = pd.DataFrame({

        "date": test.index,

        "actual_requirement": test.values,

        "naive_forecast": prediction_columns["Naive"],

        "seasonal_naive_forecast": (
            prediction_columns["Seasonal Naive (12)"]
        ),

        "trailing_mean_forecast": (
            prediction_columns["Trailing Mean (12)"]
        ),

        "random_forest_forecast": (
            prediction_columns["Random Forest"]
        ),

    })

    return (
        train,
        test,
        comparison,
        validation,
    )


# ============================================================
# FUTURE FORECAST
# ============================================================

def build_future_forecast(
    series,
    best_model,
):

    predictions = generate_predictions(
        best_model,
        series,
        FORECAST_HORIZON,
    )

    future_dates = pd.date_range(
        start=series.index[-1]
        + pd.offsets.MonthBegin(1),
        periods=FORECAST_HORIZON,
        freq="MS",
    )

    forecast = pd.DataFrame({

        "date": future_dates,

        "forecast_energy_requirement": predictions,

        "model": best_model,

    })

    forecast["forecast_status"] = "EXPERIMENTAL"

    forecast["units_verified"] = False

    return forecast


# ============================================================
# FORECAST DIAGNOSTICS
# ============================================================

def build_diagnostics(
    series,
    forecast,
    rolling_comparison,
    holdout_comparison,
):

    values = series.values.astype(float)

    recent = values[-12:]

    historical_mean = float(
        np.mean(values)
    )

    recent_mean = float(
        np.mean(recent)
    )

    recent_std = float(
        np.std(recent)
    )

    forecast_mean = float(
        forecast["forecast_energy_requirement"].mean()
    )

    forecast_min = float(
        forecast["forecast_energy_requirement"].min()
    )

    forecast_max = float(
        forecast["forecast_energy_requirement"].max()
    )

    forecast_vs_recent_pct = safe_percentage(
        forecast_mean - recent_mean,
        recent_mean,
    )

    return {

        "historical_mean": historical_mean,

        "recent_12_month_mean": recent_mean,

        "recent_12_month_std": recent_std,

        "forecast_mean": forecast_mean,

        "forecast_min": forecast_min,

        "forecast_max": forecast_max,

        "forecast_mean_vs_recent_pct": float(
            forecast_vs_recent_pct
        ),

        "rolling_validation_best_model": str(
            rolling_comparison.iloc[0]["model"]
        ),

        "holdout_best_model": str(
            holdout_comparison.iloc[0]["model"]
        ),

        "forecast_negative_values": int(
            (
                forecast["forecast_energy_requirement"] < 0
            ).sum()
        ),

        "forecast_finite_values": bool(
            np.isfinite(
                forecast["forecast_energy_requirement"]
            ).all()
        ),

    }


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE | INDIA SUPPLY FORECASTING V2"
    )

    print("=" * 68)

    # 1. Load data.

    series, data_audit = load_data()

    print(
        f"\nObservations: {len(series)}"
    )

    print(
        f"Start: {series.index.min().date()}"
    )

    print(
        f"End: {series.index.max().date()}"
    )

    # 2. Rolling-origin model selection.

    (
        rolling_comparison,
        fold_metrics,
        rolling_predictions,
        best_model,
    ) = run_rolling_validation(
        series
    )

    print("\nROLLING-ORIGIN MODEL COMPARISON")

    print(
        rolling_comparison.round(3).to_string(
            index=False
        )
    )

    print(
        "\nSelected model:",
        best_model,
    )

    # 3. Independent chronological holdout.

    (
        train,
        test,
        holdout_comparison,
        validation,
    ) = run_holdout_validation(
        series
    )

    print("\nCHRONOLOGICAL HOLDOUT COMPARISON")

    print(
        holdout_comparison.round(3).to_string(
            index=False
        )
    )

    # 4. Future forecast using rolling-selected model.

    forecast = build_future_forecast(
        series,
        best_model,
    )

    # 5. Forecast diagnostics.

    diagnostics = build_diagnostics(
        series,
        forecast,
        rolling_comparison,
        holdout_comparison,
    )

    # 6. Save comparison.

    atomic_save_csv(
        rolling_comparison,
        OUTPUT_DIR
        / "india_supply_forecast_model_comparison.csv",
    )

    # 7. Save validation predictions.

    atomic_save_csv(
        validation,
        OUTPUT_DIR
        / "india_supply_forecast_validation.csv",
    )

    # 8. Save future forecast.

    atomic_save_csv(
        forecast,
        OUTPUT_DIR
        / "india_supply_12_month_forecast.csv",
    )

    # 9. Save detailed rolling validation.

    atomic_save_csv(
        fold_metrics,
        OUTPUT_DIR
        / "india_supply_rolling_validation.csv",
    )

    atomic_save_csv(
        rolling_predictions,
        OUTPUT_DIR
        / "india_supply_rolling_predictions.csv",
    )

    # 10. Research report.

    report = {

        "project": "INFRAWISE",

        "module": "India Supply Forecasting",

        "module_version": MODULE_VERSION,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source_file": INPUT_FILE.name,

        "target": TARGET,

        "observations": int(len(series)),

        "training_observations": int(len(train)),

        "holdout_observations": int(len(test)),

        "date_coverage": {

            "start": str(
                series.index.min().date()
            ),

            "end": str(
                series.index.max().date()
            ),

        },

        "data_audit": data_audit,

        "validation": {

            "model_selection_method": (
                "Rolling-origin expanding-window validation"
            ),

            "rolling_validation_folds": int(
                fold_metrics["fold"].nunique()
            ),

            "rolling_validation_horizon_months": (
                ROLLING_VALIDATION_HORIZON
            ),

            "rolling_validation_metrics": (
                rolling_comparison.to_dict(
                    orient="records"
                )
            ),

            "holdout_method": (
                "Chronological final 24-month holdout"
            ),

            "holdout_metrics": (
                holdout_comparison.to_dict(
                    orient="records"
                )
            ),

            "selection_metric": "Pooled WAPE",

            "selected_model": best_model,

        },

        "forecast": {

            "horizon_months": FORECAST_HORIZON,

            "start": str(
                forecast["date"].min().date()
            ),

            "end": str(
                forecast["date"].max().date()
            ),

            "model": best_model,

            "diagnostics": diagnostics,

        },

        "units_verified": False,

        "uncertainty_intervals_available": False,

        "forecast_status": "EXPERIMENTAL",

        "limitations": [

            "National monthly observations represent aggregate energy requirement, not state-level demand.",

            "Only the available historical period is used; source coverage and completeness must be reviewed.",

            "Rolling-origin validation is more informative than a single split but does not guarantee future performance.",

            "The final 24-month holdout is reported separately from rolling model selection.",

            "Recursive Random Forest predictions can accumulate forecast errors.",

            "No calibrated prediction intervals are generated.",

            "No external weather, economic, fuel-price, or policy variables are included.",

            "Forecast units have not been independently verified.",

            "Forecasts are experimental analytical estimates, not operational grid dispatch predictions.",

        ],

        "outputs": [

            "india_supply_forecast_model_comparison.csv",

            "india_supply_forecast_validation.csv",

            "india_supply_12_month_forecast.csv",

            "india_supply_rolling_validation.csv",

            "india_supply_rolling_predictions.csv",

            "india_supply_forecasting_report.json",

        ],

    }

    atomic_save_json(
        report,
        OUTPUT_DIR
        / "india_supply_forecasting_report.json",
    )

    # 11. Terminal summary.

    print("\nFUTURE 12-MONTH FORECAST")

    print(
        forecast.to_string(
            index=False,
            formatters={
                "forecast_energy_requirement": (
                    "{:,.3f}".format
                )
            },
        )
    )

    print("\nFORECAST DIAGNOSTICS")

    print(
        json.dumps(
            diagnostics,
            indent=2,
        )
    )

    print("\nSELECTED MODEL")

    print(best_model)

    print("\nOUTPUT DIRECTORY")

    print(OUTPUT_DIR)

    print("\nSUPPLY FORECASTING V2 COMPLETED")


if __name__ == "__main__":
    main()
