
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA GENERATION FORECASTING ENGINE V4
# Rolling-origin validation + model selection + scenarios
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR
    / "data"
    / "processed"
    / "global"
    / "electricity_analytics"
    / "india_ember_detailed_fuel_mix.csv"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
    / "generation_forecasting"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODULE_VERSION = "4.0.0"

FORECAST_YEARS = 5
MAX_VALIDATION_HORIZON = 5
MIN_TRAIN_OBSERVATIONS = 15

DAMPING_FACTOR = 0.80

RENEWABLE_SOURCES = [
    "Bioenergy",
    "Hydro",
    "Solar",
    "Wind",
]

FOSSIL_SOURCES = [
    "Coal",
    "Gas",
    "Other fossil",
]

EXPECTED_SOURCES = (
    RENEWABLE_SOURCES
    + FOSSIL_SOURCES
    + ["Nuclear"]
)

REQUIRED_COLUMNS = [
    "year",
    "electricity_source",
    "generation_twh",
    "share_of_generation_pct",
]

SCENARIO_ASSUMPTIONS = {
    "conservative": {
        "renewables": -0.025,
        "fossil": 0.015,
        "nuclear": 0.0,
    },
    "baseline": {
        "renewables": 0.0,
        "fossil": 0.0,
        "nuclear": 0.0,
    },
    "accelerated_transition": {
        "renewables": 0.025,
        "fossil": -0.015,
        "nuclear": 0.0,
    },
}


# ============================================================
# GENERAL UTILITIES
# ============================================================

def utc_timestamp():

    return datetime.now(
        timezone.utc
    ).isoformat()


def atomic_save_csv(dataframe, filename):

    path = OUTPUT_DIR / filename

    temporary_path = path.with_name(
        path.stem + ".tmp" + path.suffix
    )

    dataframe.to_csv(
        temporary_path,
        index=False,
    )

    os.replace(
        temporary_path,
        path,
    )

    print(
        f"Saved: {filename} | Rows: {len(dataframe):,}"
    )


def atomic_save_json(data, filename):

    path = OUTPUT_DIR / filename

    temporary_path = path.with_name(
        path.stem + ".tmp" + path.suffix
    )

    with open(
        temporary_path,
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
        temporary_path,
        path,
    )


def source_group(source):

    if source in RENEWABLE_SOURCES:
        return "renewables"

    if source in FOSSIL_SOURCES:
        return "fossil"

    if source == "Nuclear":
        return "nuclear"

    return "other"


def safe_numeric(series):

    values = pd.to_numeric(
        series,
        errors="coerce",
    )

    return values.replace(
        [np.inf, -np.inf],
        np.nan,
    )


def calculate_metrics(actual, predicted):

    actual = np.asarray(
        actual,
        dtype=float,
    )

    predicted = np.asarray(
        predicted,
        dtype=float,
    )

    if len(actual) == 0 or len(predicted) == 0:

        return {
            "mae_twh": None,
            "rmse_twh": None,
            "wape_pct": None,
        }

    if len(actual) != len(predicted):

        raise ValueError(
            "Actual and predicted arrays have different lengths."
        )

    if (
        not np.isfinite(actual).all()
        or not np.isfinite(predicted).all()
    ):

        raise ValueError(
            "Non-finite values detected during metric calculation."
        )

    errors = actual - predicted

    mae = float(
        np.mean(np.abs(errors))
    )

    rmse = float(
        np.sqrt(np.mean(errors ** 2))
    )

    denominator = float(
        np.sum(np.abs(actual))
    )

    wape = (
        float(
            np.sum(np.abs(errors))
            / denominator
            * 100
        )
        if denominator > 0
        else None
    )

    return {
        "mae_twh": mae,
        "rmse_twh": rmse,
        "wape_pct": wape,
    }


def confidence_label(wape):

    if wape is None or not np.isfinite(wape):
        return "NOT ASSESSED"

    if wape <= 10:
        return "HIGH"

    if wape <= 20:
        return "MODERATE"

    return "LOW"


def validate_prediction(predictions, expected_length):

    predictions = np.asarray(
        predictions,
        dtype=float,
    )

    if len(predictions) != expected_length:

        raise ValueError(
            "Forecast model returned an unexpected number of predictions."
        )

    if not np.isfinite(predictions).all():

        raise ValueError(
            "Forecast model returned non-finite predictions."
        )

    return np.maximum(
        predictions,
        0.0,
    )


# ============================================================
# FORECASTING METHODS
# ============================================================

def predict_last_value(
    train_years,
    train_values,
    future_years,
):

    value = max(
        float(train_values[-1]),
        0.0,
    )

    return np.repeat(
        value,
        len(future_years),
    )


def predict_trailing_mean(
    train_years,
    train_values,
    future_years,
):

    value = float(
        np.mean(train_values[-5:])
    )

    return np.repeat(
        max(value, 0.0),
        len(future_years),
    )


def predict_linear_all(
    train_years,
    train_values,
    future_years,
):

    slope, intercept = np.polyfit(
        train_years,
        train_values,
        1,
    )

    predictions = (
        slope * np.asarray(future_years)
        + intercept
    )

    return np.maximum(
        predictions,
        0.0,
    )


def predict_linear_recent(
    train_years,
    train_values,
    future_years,
):

    recent_years = train_years[-10:]

    recent_values = train_values[-10:]

    slope, intercept = np.polyfit(
        recent_years,
        recent_values,
        1,
    )

    predictions = (
        slope * np.asarray(future_years)
        + intercept
    )

    return np.maximum(
        predictions,
        0.0,
    )


def predict_damped_trend(
    train_years,
    train_values,
    future_years,
):

    recent_years = train_years[-10:]

    recent_values = train_values[-10:]

    slope, _ = np.polyfit(
        recent_years,
        recent_values,
        1,
    )

    last_value = float(
        train_values[-1]
    )

    predictions = []

    for horizon in range(
        1,
        len(future_years) + 1,
    ):

        cumulative_trend = (
            DAMPING_FACTOR
            * (
                1 - DAMPING_FACTOR ** horizon
            )
            / (1 - DAMPING_FACTOR)
        )

        prediction = (
            last_value
            + slope * cumulative_trend
        )

        predictions.append(
            max(float(prediction), 0.0)
        )

    return np.asarray(
        predictions,
        dtype=float,
    )


def predict_recent_cagr(
    train_years,
    train_values,
    future_years,
):

    recent_values = train_values[-5:]

    start_value = float(
        recent_values[0]
    )

    end_value = float(
        recent_values[-1]
    )

    if start_value <= 0 or end_value <= 0:

        return predict_last_value(
            train_years,
            train_values,
            future_years,
        )

    periods = len(recent_values) - 1

    if periods <= 0:

        return predict_last_value(
            train_years,
            train_values,
            future_years,
        )

    cagr = (
        end_value / start_value
    ) ** (1 / periods) - 1

    predictions = []

    for horizon in range(
        1,
        len(future_years) + 1,
    ):

        prediction = (
            end_value
            * (1 + cagr) ** horizon
        )

        predictions.append(
            max(float(prediction), 0.0)
        )

    return np.asarray(
        predictions,
        dtype=float,
    )


MODELS = {
    "Last observation": predict_last_value,
    "Trailing five-year mean": predict_trailing_mean,
    "Linear trend all history": predict_linear_all,
    "Linear trend recent ten years": predict_linear_recent,
    "Damped linear trend recent ten years": predict_damped_trend,
    "Recent five-year CAGR": predict_recent_cagr,
}


def predict_with_model(
    model_name,
    train_years,
    train_values,
    future_years,
):

    if model_name not in MODELS:

        raise ValueError(
            f"Unknown forecasting model: {model_name}"
        )

    predictions = MODELS[model_name](
        np.asarray(train_years, dtype=float),
        np.asarray(train_values, dtype=float),
        np.asarray(future_years, dtype=float),
    )

    return validate_prediction(
        predictions,
        len(future_years),
    )


# ============================================================
# INPUT VALIDATION
# ============================================================

def load_and_prepare_data():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Generation input not found: {INPUT_FILE}"
        )

    if INPUT_FILE.stat().st_size == 0:

        raise ValueError(
            "Generation input file is empty."
        )

    df = pd.read_csv(
        INPUT_FILE,
        low_memory=False,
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

    df["year"] = safe_numeric(
        df["year"]
    )

    df["generation_twh"] = safe_numeric(
        df["generation_twh"]
    )

    df["share_of_generation_pct"] = safe_numeric(
        df["share_of_generation_pct"]
    )

    df["electricity_source"] = (
        df["electricity_source"]
        .astype("string")
        .str.strip()
    )

    original_records = len(df)

    invalid_years = int(
        df["year"].isna().sum()
    )

    invalid_generation = int(
        df["generation_twh"].isna().sum()
    )

    missing_sources = int(
        df["electricity_source"].isna().sum()
    )

    df = df.dropna(
        subset=[
            "year",
            "electricity_source",
            "generation_twh",
        ]
    ).copy()

    non_integer_years = (
        df["year"] % 1 != 0
    )

    if non_integer_years.any():

        raise ValueError(
            "Non-integer reporting years detected."
        )

    df["year"] = df["year"].astype(int)

    df = df[
        df["electricity_source"].isin(
            EXPECTED_SOURCES
        )
    ].copy()

    if df.empty:

        raise ValueError(
            "No expected fuel categories found in the input."
        )

    duplicates = int(
        df.duplicated(
            subset=[
                "year",
                "electricity_source",
            ],
            keep=False,
        ).sum()
    )

    if duplicates:

        raise ValueError(
            f"Duplicate year-source records detected: {duplicates}"
        )

    if (df["generation_twh"] < 0).any():

        raise ValueError(
            "Negative generation values detected."
        )

    actual_sources = set(
        df["electricity_source"].unique()
    )

    expected_sources = set(
        EXPECTED_SOURCES
    )

    missing_sources_list = sorted(
        expected_sources - actual_sources
    )

    unexpected_sources = sorted(
        actual_sources - expected_sources
    )

    if missing_sources_list:

        raise ValueError(
            "Missing expected fuel categories: "
            f"{missing_sources_list}"
        )

    if unexpected_sources:

        raise ValueError(
            f"Unexpected fuel categories: {unexpected_sources}"
        )

    years = sorted(
        df["year"].unique().tolist()
    )

    if len(years) <= MIN_TRAIN_OBSERVATIONS + MAX_VALIDATION_HORIZON:

        raise ValueError(
            "Insufficient historical observations for "
            "rolling-origin validation."
        )

    expected_years = np.asarray(
        years,
        dtype=int,
    )

    for source in EXPECTED_SOURCES:

        source_years = (
            df.loc[
                df["electricity_source"] == source,
                "year",
            ]
            .sort_values()
            .to_numpy(dtype=int)
        )

        if not np.array_equal(
            source_years,
            expected_years,
        ):

            raise ValueError(
                f"Incomplete or inconsistent year coverage for {source}."
            )

    audit = {
        "input_records": int(original_records),
        "retained_records": int(len(df)),
        "invalid_year_records": invalid_years,
        "invalid_generation_records": invalid_generation,
        "missing_source_records": missing_sources,
        "duplicate_year_source_records": duplicates,
        "historical_year_count": len(years),
        "fuel_category_count": len(actual_sources),
        "expected_fuel_categories": EXPECTED_SOURCES,
        "historical_years": years,
    }

    return (
        df.sort_values(
            [
                "year",
                "electricity_source",
            ]
        ).reset_index(drop=True),
        years,
        audit,
    )


# ============================================================
# HISTORICAL GENERATION SUMMARY
# ============================================================

def create_historical_summary(df):

    historical = df.pivot(
        index="year",
        columns="electricity_source",
        values="generation_twh",
    ).reset_index()

    historical.columns.name = None

    if historical[EXPECTED_SOURCES].isna().any().any():

        raise ValueError(
            "Missing fuel observations in historical summary."
        )

    historical["total_generation_twh"] = (
        historical[EXPECTED_SOURCES].sum(axis=1)
    )

    for source in EXPECTED_SOURCES:

        column = (
            source.lower().replace(" ", "_")
            + "_share_pct"
        )

        historical[column] = np.where(
            historical["total_generation_twh"] > 0,
            historical[source]
            / historical["total_generation_twh"]
            * 100,
            np.nan,
        )

    atomic_save_csv(
        historical,
        "india_historical_generation_summary.csv",
    )

    return historical


# ============================================================
# ROLLING-ORIGIN VALIDATION
# ============================================================

def rolling_origin_validation(
    source,
    years,
    values,
):

    rows = []

    for origin_index in range(
        MIN_TRAIN_OBSERVATIONS,
        len(values),
    ):

        train_years = years[:origin_index]

        train_values = values[:origin_index]

        origin_year = int(
            train_years[-1]
        )

        available_horizon = min(
            MAX_VALIDATION_HORIZON,
            len(values) - origin_index,
        )

        test_years = years[
            origin_index:
            origin_index + available_horizon
        ]

        actual_values = values[
            origin_index:
            origin_index + available_horizon
        ]

        for model_name in MODELS:

            predictions = predict_with_model(
                model_name,
                train_years,
                train_values,
                test_years,
            )

            for position, year in enumerate(test_years):

                actual = float(
                    actual_values[position]
                )

                predicted = float(
                    predictions[position]
                )

                rows.append({
                    "electricity_source": source,
                    "model": model_name,
                    "origin_year": origin_year,
                    "year": int(year),
                    "forecast_horizon": position + 1,
                    "actual_generation_twh": actual,
                    "predicted_generation_twh": predicted,
                    "absolute_error_twh": abs(
                        actual - predicted
                    ),
                    "signed_error_twh": (
                        actual - predicted
                    ),
                })

    return pd.DataFrame(rows)


def validate_all_models(df, years):

    all_validation = []

    print(
        "\nROLLING-ORIGIN MODEL VALIDATION"
    )

    print("=" * 78)

    for source in EXPECTED_SOURCES:

        series = (
            df[
                df["electricity_source"] == source
            ]
            .sort_values("year")
        )

        source_years = series["year"].to_numpy(
            dtype=int
        )

        source_values = series["generation_twh"].to_numpy(
            dtype=float
        )

        if not np.array_equal(
            source_years,
            np.asarray(years, dtype=int),
        ):

            raise ValueError(
                f"Year coverage mismatch for {source}."
            )

        validation = rolling_origin_validation(
            source,
            source_years,
            source_values,
        )

        if validation.empty:

            raise ValueError(
                f"No validation results generated for {source}."
            )

        all_validation.append(
            validation
        )

    evaluation = pd.concat(
        all_validation,
        ignore_index=True,
    )

    atomic_save_csv(
        evaluation,
        "india_generation_model_evaluation.csv",
    )

    atomic_save_csv(
        evaluation,
        "india_generation_rolling_validation.csv",
    )

    return evaluation


# ============================================================
# MODEL PERFORMANCE AND SELECTION
# ============================================================

def evaluate_and_select_models(evaluation):

    performance_rows = []

    selection_rows = []

    selected_models = {}

    validation_statistics = {}

    for source in EXPECTED_SOURCES:

        source_eval = evaluation[
            evaluation["electricity_source"] == source
        ]

        model_scores = []

        for model_name in MODELS:

            model_eval = source_eval[
                source_eval["model"] == model_name
            ]

            metrics = calculate_metrics(
                model_eval["actual_generation_twh"],
                model_eval["predicted_generation_twh"],
            )

            score = {
                "electricity_source": source,
                "model": model_name,
                **metrics,
                "validation_observations": int(
                    len(model_eval)
                ),
                "validation_origins": int(
                    model_eval["origin_year"].nunique()
                ),
                "mean_forecast_horizon": float(
                    model_eval["forecast_horizon"].mean()
                ),
            }

            model_scores.append(
                score
            )

        valid_scores = [
            row
            for row in model_scores
            if row["wape_pct"] is not None
            and np.isfinite(row["wape_pct"])
        ]

        if not valid_scores:

            raise ValueError(
                f"No valid model performance scores for {source}."
            )

        best = min(
            valid_scores,
            key=lambda row: (
                row["wape_pct"],
                row["mae_twh"],
            ),
        )

        selected_models[source] = best["model"]

        selected_eval = source_eval[
            source_eval["model"] == best["model"]
        ]

        residuals = (
            selected_eval["actual_generation_twh"].to_numpy(
                dtype=float
            )
            - selected_eval["predicted_generation_twh"].to_numpy(
                dtype=float
            )
        )

        validation_statistics[source] = {
            "wape_pct": float(best["wape_pct"]),
            "mae_twh": float(best["mae_twh"]),
            "rmse_twh": float(best["rmse_twh"]),
            "confidence": confidence_label(
                best["wape_pct"]
            ),
            "validation_origins": int(
                best["validation_origins"]
            ),
            "validation_observations": int(
                best["validation_observations"]
            ),
            "residuals": residuals.tolist(),
        }

        for score in model_scores:

            score["selected_model"] = (
                score["model"] == best["model"]
            )

            performance_rows.append(
                score
            )

        selection_rows.append({
            "electricity_source": source,
            "selected_model": best["model"],
            "validation_wape_pct": best["wape_pct"],
            "validation_mae_twh": best["mae_twh"],
            "validation_rmse_twh": best["rmse_twh"],
            "validation_origins": best["validation_origins"],
            "confidence": confidence_label(
                best["wape_pct"]
            ),
            "validation_method": (
                "Rolling-origin, up to five-year horizon"
            ),
        })

        print(
            f"{source:15s} | "
            f"{best['model']:39s} | "
            f"WAPE: {best['wape_pct']:8.2f}% | "
            f"Confidence: {confidence_label(best['wape_pct'])}"
        )

    performance = pd.DataFrame(
        performance_rows
    )

    selection = pd.DataFrame(
        selection_rows
    )

    atomic_save_csv(
        performance,
        "india_generation_model_performance.csv",
    )

    atomic_save_csv(
        performance,
        "india_generation_rolling_model_performance.csv",
    )

    atomic_save_csv(
        selection,
        "india_generation_selected_models.csv",
    )

    return (
        performance,
        selection,
        selected_models,
        validation_statistics,
    )


# ============================================================
# FULL-HISTORY FORECASTING
# ============================================================

def create_baseline_forecast(
    df,
    years,
    selected_models,
    validation_statistics,
):

    last_year = max(years)

    future_years = list(
        range(
            last_year + 1,
            last_year + FORECAST_YEARS + 1,
        )
    )

    forecast_rows = []

    for source in EXPECTED_SOURCES:

        series = (
            df[
                df["electricity_source"] == source
            ]
            .sort_values("year")
        )

        all_years = series["year"].to_numpy(
            dtype=int
        )

        all_values = series["generation_twh"].to_numpy(
            dtype=float
        )

        selected_model = selected_models[source]

        predictions = predict_with_model(
            selected_model,
            all_years,
            all_values,
            future_years,
        )

        stats = validation_statistics[source]

        validation_rmse = stats["rmse_twh"]

        validation_wape = stats["wape_pct"]

        for horizon, (year, prediction) in enumerate(
            zip(future_years, predictions),
            start=1,
        ):

            margin = (
                1.28
                * validation_rmse
                * np.sqrt(horizon)
            )

            forecast_rows.append({
                "year": int(year),
                "electricity_source": source,
                "selected_model": selected_model,
                "forecast_generation_twh": float(prediction),
                "validation_wape_pct": validation_wape,
                "validation_rmse_twh": validation_rmse,
                "validation_origins": stats["validation_origins"],
                "forecast_confidence": stats["confidence"],
                "heuristic_lower_twh": float(
                    max(0, prediction - margin)
                ),
                "heuristic_upper_twh": float(
                    prediction + margin
                ),
                "uncertainty_method": (
                    "Heuristic rolling-validation RMSE range; "
                    "not a calibrated prediction interval"
                ),
            })

    baseline = pd.DataFrame(
        forecast_rows
    )

    if baseline.empty:

        raise ValueError(
            "Baseline forecast generation produced no records."
        )

    expected_records = (
        FORECAST_YEARS * len(EXPECTED_SOURCES)
    )

    if len(baseline) != expected_records:

        raise ValueError(
            "Unexpected baseline forecast record count."
        )

    if baseline["forecast_generation_twh"].isna().any():

        raise ValueError(
            "Missing baseline forecast values."
        )

    atomic_save_csv(
        baseline,
        "india_generation_baseline_forecast.csv",
    )

    return baseline, future_years, last_year


# ============================================================
# SCENARIO GENERATION
# ============================================================

def create_scenarios(
    baseline,
    last_year,
):

    scenario_rows = []

    for scenario, assumptions in SCENARIO_ASSUMPTIONS.items():

        for _, row in baseline.iterrows():

            source = row["electricity_source"]

            category = source_group(source)

            annual_adjustment = assumptions[category]

            horizon = (
                int(row["year"]) - last_year
            )

            multiplier = (
                (1 + annual_adjustment) ** horizon
            )

            scenario_rows.append({
                "scenario": scenario,
                "year": int(row["year"]),
                "electricity_source": source,
                "baseline_generation_twh": float(
                    row["forecast_generation_twh"]
                ),
                "scenario_generation_twh": float(
                    row["forecast_generation_twh"]
                    * multiplier
                ),
                "heuristic_lower_twh": float(
                    row["heuristic_lower_twh"]
                    * multiplier
                ),
                "heuristic_upper_twh": float(
                    row["heuristic_upper_twh"]
                    * multiplier
                ),
                "annual_adjustment_pct": (
                    annual_adjustment * 100
                ),
                "forecast_confidence": row["forecast_confidence"],
            })

    detail = pd.DataFrame(
        scenario_rows
    )

    detail["fuel_group"] = (
        detail["electricity_source"]
        .apply(source_group)
    )

    atomic_save_csv(
        detail,
        "india_generation_scenario_fuel_detail.csv",
    )

    return detail


# ============================================================
# SCENARIO SHARES AND SUMMARY
# ============================================================

def create_scenario_summaries(detail):

    detail = detail.copy()

    detail["scenario_total_twh"] = (
        detail.groupby(
            ["scenario", "year"]
        )["scenario_generation_twh"]
        .transform("sum")
    )

    detail["generation_share_pct"] = np.where(
        detail["scenario_total_twh"] > 0,
        detail["scenario_generation_twh"]
        / detail["scenario_total_twh"]
        * 100,
        np.nan,
    )

    if detail["generation_share_pct"].isna().any():

        raise ValueError(
            "Scenario generation shares could not be calculated."
        )

    share_check = (
        detail.groupby(
            ["scenario", "year"]
        )["generation_share_pct"]
        .sum()
    )

    if not np.allclose(
        share_check.to_numpy(),
        100.0,
        atol=1e-6,
    ):

        raise ValueError(
            "Scenario fuel shares do not sum to 100%."
        )

    atomic_save_csv(
        detail,
        "india_generation_scenario_fuel_shares.csv",
    )

    scenario_summary = (
        detail.groupby(
            ["scenario", "year"]
        )
        .agg(
            total_generation_twh=(
                "scenario_generation_twh",
                "sum",
            )
        )
        .reset_index()
    )

    for category in [
        "renewables",
        "fossil",
        "nuclear",
    ]:

        category_totals = (
            detail[
                detail["fuel_group"] == category
            ]
            .groupby(
                ["scenario", "year"]
            )["scenario_generation_twh"]
            .sum()
            .rename(
                category + "_generation_twh"
            )
            .reset_index()
        )

        scenario_summary = scenario_summary.merge(
            category_totals,
            on=["scenario", "year"],
            how="left",
        )

        generation_column = (
            category + "_generation_twh"
        )

        scenario_summary[generation_column] = (
            scenario_summary[generation_column]
            .fillna(0)
        )

        scenario_summary[
            category + "_share_pct"
        ] = np.where(
            scenario_summary["total_generation_twh"] > 0,
            scenario_summary[generation_column]
            / scenario_summary["total_generation_twh"]
            * 100,
            np.nan,
        )

    atomic_save_csv(
        scenario_summary,
        "india_generation_scenario_summary.csv",
    )

    return (
        detail,
        scenario_summary,
        share_check,
    )


# ============================================================
# ACTUAL VS FORECAST
# ============================================================

def create_actual_forecast_comparison(
    historical,
    baseline,
    last_year,
    future_years,
):

    actual_latest = historical[
        historical["year"] == last_year
    ].iloc[0]

    baseline_first = baseline[
        baseline["year"] == future_years[0]
    ]

    actual_total = float(
        actual_latest["total_generation_twh"]
    )

    forecast_total = float(
        baseline_first["forecast_generation_twh"].sum()
    )

    renewable_actual = float(
        sum(
            actual_latest[source]
            for source in RENEWABLE_SOURCES
        )
    )

    renewable_forecast = float(
        baseline_first[
            baseline_first["electricity_source"].isin(
                RENEWABLE_SOURCES
            )
        ]["forecast_generation_twh"].sum()
    )

    comparison = pd.DataFrame([
        {
            "year": last_year,
            "type": "Actual historical",
            "total_generation_twh": actual_total,
            "renewable_generation_twh": renewable_actual,
            "renewable_share_pct": (
                renewable_actual / actual_total * 100
                if actual_total > 0
                else np.nan
            ),
        },
        {
            "year": future_years[0],
            "type": "V4 rolling-validation baseline",
            "total_generation_twh": forecast_total,
            "renewable_generation_twh": renewable_forecast,
            "renewable_share_pct": (
                renewable_forecast / forecast_total * 100
                if forecast_total > 0
                else np.nan
            ),
        },
    ])

    atomic_save_csv(
        comparison,
        "india_generation_actual_vs_forecast.csv",
    )

    return comparison


# ============================================================
# METHODOLOGY AND QUALITY REPORT
# ============================================================

def create_report(
    df,
    years,
    input_audit,
    selected_models,
    validation_statistics,
    future_years,
    last_year,
):

    return {
        "module": (
            "INFRAWISE India Generation Forecasting Engine V4"
        ),
        "module_version": MODULE_VERSION,
        "generated_at": utc_timestamp(),
        "status": "SUCCESS",

        "input": {
            "file": str(INPUT_FILE),
            "audit": input_audit,
        },

        "historical_period": {
            "first_year": int(min(years)),
            "last_year": int(last_year),
            "records": int(len(df)),
            "years": years,
        },

        "forecast_period": future_years,

        "fuel_categories": EXPECTED_SOURCES,

        "model_configuration": {
            "models": list(MODELS.keys()),
            "minimum_training_observations": MIN_TRAIN_OBSERVATIONS,
            "maximum_validation_horizon": MAX_VALIDATION_HORIZON,
            "forecast_years": FORECAST_YEARS,
            "damping_factor": DAMPING_FACTOR,
        },

        "validation_method": {
            "type": "Rolling-origin chronological validation",
            "model_selection_metric": (
                "Pooled WAPE across rolling origins and horizons"
            ),
            "origins_per_fuel": {
                source: validation_statistics[source]["validation_origins"]
                for source in EXPECTED_SOURCES
            },
            "validation_observations_per_fuel": {
                source: validation_statistics[source]["validation_observations"]
                for source in EXPECTED_SOURCES
            },
        },

        "selected_models": selected_models,

        "model_performance": {
            source: {
                "selected_model": selected_models[source],
                "wape_pct": validation_statistics[source]["wape_pct"],
                "mae_twh": validation_statistics[source]["mae_twh"],
                "rmse_twh": validation_statistics[source]["rmse_twh"],
                "confidence": validation_statistics[source]["confidence"],
                "validation_origins": validation_statistics[source]["validation_origins"],
            }
            for source in EXPECTED_SOURCES
        },

        "damped_trend": {
            "damping_factor": DAMPING_FACTOR,
            "training_window_years": 10,
            "description": (
                "Recent linear slope is progressively damped "
                "at each future horizon."
            ),
        },

        "scenario_assumptions": SCENARIO_ASSUMPTIONS,

        "uncertainty_method": {
            "method": (
                "Heuristic range based on pooled rolling-validation "
                "RMSE and square-root horizon scaling."
            ),
            "multiplier": 1.28,
            "calibrated_prediction_interval": False,
        },

        "methodology": [
            "All eight fuel categories are modelled separately.",
            "Rolling-origin validation uses only observations available before each origin.",
            "All candidate models are evaluated on identical chronological validation origins.",
            "Model selection minimises pooled rolling-validation WAPE.",
            "The selected model is refitted using all available historical observations.",
            "A damped linear trend is included as a candidate forecasting method.",
            "Confidence labels are descriptive thresholds based on validation WAPE.",
            "Scenario adjustments are applied after baseline forecasting.",
            "Scenario generation shares are recalculated from scenario generation values.",
        ],

        "limitations": [
            "Rolling validation observations overlap across origins and are not independent.",
            "Pooled WAPE weights observations according to their representation across validation horizons.",
            "Validation scores are historical backtest results, not guarantees of future accuracy.",
            "Confidence labels are heuristic and do not represent formal statistical confidence.",
            "The uncertainty range is not a calibrated statistical prediction interval.",
            "Capacity additions, demand, fuel prices, weather, policy and grid constraints are not modelled.",
            "Historical relationships may not continue.",
            "Scenario assumptions are illustrative sensitivity parameters, not official targets or policy projections.",
            "The input fuel mix must be interpreted according to its source definitions and units.",
        ],

        "outputs": [
            "india_historical_generation_summary.csv",
            "india_generation_model_evaluation.csv",
            "india_generation_rolling_validation.csv",
            "india_generation_model_performance.csv",
            "india_generation_rolling_model_performance.csv",
            "india_generation_selected_models.csv",
            "india_generation_baseline_forecast.csv",
            "india_generation_scenario_fuel_detail.csv",
            "india_generation_scenario_fuel_shares.csv",
            "india_generation_scenario_summary.csv",
            "india_generation_actual_vs_forecast.csv",
            "india_generation_forecasting_report.json",
        ],

        "output_directory": str(OUTPUT_DIR),
    }


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():

    print(
        "\nINFRAWISE | INDIA GENERATION FORECASTING ENGINE V4"
    )

    print("=" * 78)

    # --------------------------------------------------------
    # 1. LOAD AND VALIDATE DATA
    # --------------------------------------------------------

    print("\n1. LOADING AND VALIDATING INPUT DATA")

    df, years, input_audit = load_and_prepare_data()

    last_year = max(years)

    print(
        f"Historical records: {len(df):,}"
    )

    print(
        f"Fuel categories: {len(EXPECTED_SOURCES)}"
    )

    print(
        f"Historical period: {min(years)} - {last_year}"
    )

    print(
        f"Duplicate records: {input_audit['duplicate_year_source_records']}"
    )

    print(
        f"Invalid year records: {input_audit['invalid_year_records']}"
    )

    print(
        f"Invalid generation records: {input_audit['invalid_generation_records']}"
    )

    # --------------------------------------------------------
    # 2. HISTORICAL SUMMARY
    # --------------------------------------------------------

    print("\n2. BUILDING HISTORICAL GENERATION SUMMARY")

    historical = create_historical_summary(
        df
    )

    # --------------------------------------------------------
    # 3. ROLLING-ORIGIN VALIDATION
    # --------------------------------------------------------

    print("\n3. RUNNING ROLLING-ORIGIN VALIDATION")

    evaluation = validate_all_models(
        df,
        years,
    )

    # --------------------------------------------------------
    # 4. MODEL PERFORMANCE AND SELECTION
    # --------------------------------------------------------

    print("\n4. SELECTING BEST MODEL FOR EACH FUEL")

    (
        performance,
        selection,
        selected_models,
        validation_statistics,
    ) = evaluate_and_select_models(
        evaluation
    )

    # --------------------------------------------------------
    # 5. FULL-HISTORY BASELINE FORECAST
    # --------------------------------------------------------

    print("\n5. GENERATING FIVE-YEAR BASELINE FORECAST")

    (
        baseline,
        future_years,
        last_year,
    ) = create_baseline_forecast(
        df,
        years,
        selected_models,
        validation_statistics,
    )

    # --------------------------------------------------------
    # 6. SCENARIO GENERATION
    # --------------------------------------------------------

    print("\n6. GENERATING TRANSITION SCENARIOS")

    detail = create_scenarios(
        baseline,
        last_year,
    )

    # --------------------------------------------------------
    # 7. SCENARIO SHARES AND SUMMARY
    # --------------------------------------------------------

    print("\n7. CALCULATING SCENARIO SHARES")

    (
        detail,
        scenario_summary,
        share_check,
    ) = create_scenario_summaries(
        detail
    )

    # --------------------------------------------------------
    # 8. ACTUAL VS FORECAST
    # --------------------------------------------------------

    print("\n8. BUILDING ACTUAL VS FORECAST COMPARISON")

    comparison = create_actual_forecast_comparison(
        historical,
        baseline,
        last_year,
        future_years,
    )

    # --------------------------------------------------------
    # 9. METHODOLOGY REPORT
    # --------------------------------------------------------

    print("\n9. WRITING FORECASTING REPORT")

    report = create_report(
        df,
        years,
        input_audit,
        selected_models,
        validation_statistics,
        future_years,
        last_year,
    )

    atomic_save_json(
        report,
        "india_generation_forecasting_report.json",
    )

    # --------------------------------------------------------
    # 10. TERMINAL SUMMARY
    # --------------------------------------------------------

    print("\nSELECTED MODELS")

    print("=" * 78)

    print(
        selection.to_string(index=False)
    )

    print("\nSCENARIO SUMMARY")

    print("=" * 78)

    print(
        scenario_summary.to_string(index=False)
    )

    print("\nACTUAL VS FORECAST")

    print("=" * 78)

    print(
        comparison.to_string(index=False)
    )

    print("\nSCENARIO SHARE VALIDATION")

    print("=" * 78)

    print(
        "Minimum share sum:",
        round(float(share_check.min()), 6),
    )

    print(
        "Maximum share sum:",
        round(float(share_check.max()), 6),
    )

    print("\nFORECAST CONFIDENCE")

    print("=" * 78)

    print(
        selection[
            [
                "electricity_source",
                "validation_wape_pct",
                "confidence",
            ]
        ].to_string(index=False)
    )

    print("\nOUTPUT DIRECTORY")

    print(OUTPUT_DIR)

    print(
        "\nINDIA GENERATION FORECASTING ENGINE V4 COMPLETED."
    )


if __name__ == "__main__":
    main()
