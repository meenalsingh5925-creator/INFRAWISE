
"""
INFRAWISE — Forecasting API
============================

Serves registered India electricity forecasting artifacts.

This API reads existing forecast outputs.
It does not train models or generate forecasts.

Features:
- Forecasting overview
- Dataset catalog
- Supply forecasts
- Generation forecasts
- Model evaluation
- Rolling validation
- Scenario analysis
- Dataset metadata and schema
- Paginated dataset retrieval
- Safe file access
"""

from __future__ import annotations

from pathlib import Path
from datetime import date, datetime, timezone
from typing import Any

import pandas as pd

from fastapi import APIRouter, HTTPException, Query


# ============================================================
# ROUTER AND PATHS
# ============================================================

router = APIRouter(
    prefix="/api/forecasting",
    tags=["Forecasting"],
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


# ============================================================
# FORECAST DATASET REGISTRY
# ============================================================

FORECAST_DATASETS = {

    "supply": {

        "forecast": {
            "path": (
                "india/forecast_analytics/"
                "india_supply_12_month_forecast.csv"
            ),
            "description": (
                "India electricity supply forecast "
                "for the next 12 months."
            ),
        },

        "model_comparison": {
            "path": (
                "india/forecast_analytics/"
                "india_supply_forecast_model_comparison.csv"
            ),
            "description": (
                "Comparison of India supply forecasting models."
            ),
        },

        "validation": {
            "path": (
                "india/forecast_analytics/"
                "india_supply_forecast_validation.csv"
            ),
            "description": (
                "Validation results for India supply forecasts."
            ),
        },

    },

    "generation": {

        "baseline": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_baseline_forecast.csv"
            ),
            "description": (
                "India electricity generation baseline forecast."
            ),
        },

        "model_evaluation": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_model_evaluation.csv"
            ),
            "description": (
                "Evaluation results for generation forecasting models."
            ),
        },

        "model_performance": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_model_performance.csv"
            ),
            "description": (
                "Generation forecasting model performance."
            ),
        },

        "rolling_model_performance": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_rolling_model_performance.csv"
            ),
            "description": (
                "Rolling-origin generation model performance."
            ),
        },

        "rolling_validation": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_rolling_validation.csv"
            ),
            "description": (
                "Rolling-origin generation forecast validation results."
            ),
        },

        "scenario_fuel_detail": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_scenario_fuel_detail.csv"
            ),
            "description": (
                "Fuel-level generation scenario details."
            ),
        },

        "scenario_fuel_shares": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_scenario_fuel_shares.csv"
            ),
            "description": (
                "Fuel shares used in generation scenarios."
            ),
        },

        "scenarios": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_scenario_summary.csv"
            ),
            "description": (
                "Summary of illustrative generation scenarios."
            ),
        },

        "selected_models": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_selected_models.csv"
            ),
            "description": (
                "Selected models for generation forecasting."
            ),
        },

        "historical_summary": {
            "path": (
                "india/generation_forecasting/"
                "india_historical_generation_summary.csv"
            ),
            "description": (
                "Historical generation summary used by the "
                "forecasting pipeline."
            ),
        },

        "actual_vs_forecast": {
            "path": (
                "india/generation_forecasting/"
                "india_generation_actual_vs_forecast.csv"
            ),
            "description": (
                "Historical actual generation compared "
                "with forecast values."
            ),
        },

    },

}


# ============================================================
# METHODOLOGICAL NOTES
# ============================================================

METHODOLOGICAL_NOTES = [

    (
        "This API serves previously generated forecast artifacts; "
        "it does not recompute forecasts."
    ),

    (
        "Forecast validation results describe the available "
        "validation design and should not be interpreted as "
        "a guarantee of future accuracy."
    ),

    (
        "Generation scenarios are illustrative analytical "
        "scenarios, not official government projections."
    ),

    (
        "Forecast confidence labels or heuristic ranges should "
        "not be interpreted as statistically calibrated "
        "prediction intervals."
    ),

    (
        "Source-unit and time-basis limitations documented "
        "in the underlying datasets remain applicable."
    ),

]


# ============================================================
# GENERAL HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return a timezone-aware UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def clean_value(value: Any) -> Any:
    """Convert pandas and NumPy values to JSON-safe values."""

    if value is None:
        return None

    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()

    try:

        if pd.isna(value):
            return None

    except (TypeError, ValueError):

        pass

    if hasattr(value, "item"):

        try:
            value = value.item()

        except (ValueError, TypeError):
            pass

    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()

    if isinstance(value, float):

        if not pd.notna(value):
            return None

    return value


def records_from_dataframe(
    dataframe: pd.DataFrame,
) -> list[dict]:

    """Convert DataFrame rows to JSON-safe dictionaries."""

    records = dataframe.to_dict(
        orient="records"
    )

    return [

        {
            str(key): clean_value(value)
            for key, value in record.items()
        }

        for record in records

    ]


# ============================================================
# SAFE DATASET PATH RESOLUTION
# ============================================================

def resolve_dataset_path(
    relative_path: str,
) -> Path:

    """Resolve a registered dataset without allowing traversal."""

    base = PROCESSED_DIR.resolve()

    target = (
        base / relative_path
    ).resolve()

    if not target.is_relative_to(base):

        raise HTTPException(
            status_code=400,
            detail="Invalid dataset path.",
        )

    return target


# ============================================================
# DATASET LOADER
# ============================================================

def load_dataframe(
    path: Path,
) -> pd.DataFrame:

    """Load a registered CSV or Parquet artifact."""

    if not path.exists() or not path.is_file():

        raise HTTPException(
            status_code=404,
            detail=(
                "Forecast dataset file not found: "
                f"{path.name}"
            ),
        )

    try:

        suffix = path.suffix.lower()

        if suffix == ".csv":

            dataframe = pd.read_csv(
                path,
                low_memory=False,
            )

        elif suffix in {".parquet", ".pq"}:

            dataframe = pd.read_parquet(
                path
            )

        else:

            raise HTTPException(
                status_code=415,
                detail="Unsupported forecast dataset format.",
            )

        return dataframe

    except HTTPException:

        raise

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                "Could not read forecast dataset: "
                f"{str(exc)}"
            ),
        ) from exc


# ============================================================
# DATASET REGISTRY LOOKUP
# ============================================================

def get_dataset_config(
    forecast_type: str,
    dataset: str,
) -> dict:

    """Find a dataset in the forecast registry."""

    forecast_type = forecast_type.strip().lower()

    dataset = dataset.strip().lower()

    if forecast_type not in FORECAST_DATASETS:

        raise HTTPException(
            status_code=404,
            detail=f"Unknown forecast type: {forecast_type}",
        )

    if dataset not in FORECAST_DATASETS[forecast_type]:

        available = sorted(
            FORECAST_DATASETS[forecast_type].keys()
        )

        raise HTTPException(
            status_code=404,
            detail={
                "message": (
                    f"Unknown dataset '{dataset}' "
                    f"for '{forecast_type}'."
                ),
                "available_datasets": available,
            },
        )

    return FORECAST_DATASETS[forecast_type][dataset]


# ============================================================
# FORECASTING OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="Forecasting module overview",
)
def forecasting_overview():

    """Return registered forecasting domains and datasets."""

    catalog = {}

    for forecast_type, datasets in FORECAST_DATASETS.items():

        catalog[forecast_type] = [

            {
                "dataset": name,
                "description": config["description"],
                "path": config["path"],
            }

            for name, config in datasets.items()

        ]

    return {

        "platform": "INFRAWISE",

        "module": "Forecasting API",

        "status": "available",

        "forecast_types": list(
            FORECAST_DATASETS.keys()
        ),

        "dataset_count": sum(
            len(datasets)
            for datasets in FORECAST_DATASETS.values()
        ),

        "catalog": catalog,

        "methodological_notes": METHODOLOGICAL_NOTES,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# FORECAST DATASET CATALOG
# ============================================================

@router.get(
    "/catalog",
    summary="List registered forecasting datasets",
)
def forecasting_catalog(

    forecast_type: str | None = Query(
        default=None,
        description="Optional filter: supply or generation.",
    ),

):

    """Return registered forecast artifacts and availability."""

    if forecast_type:

        forecast_type = forecast_type.strip().lower()

        if forecast_type not in FORECAST_DATASETS:

            raise HTTPException(
                status_code=404,
                detail=f"Unknown forecast type: {forecast_type}",
            )

        selected = {
            forecast_type: FORECAST_DATASETS[forecast_type]
        }

    else:

        selected = FORECAST_DATASETS

    results = []

    for category, datasets in selected.items():

        for dataset_name, config in datasets.items():

            path = resolve_dataset_path(
                config["path"]
            )

            available = (
                path.exists()
                and path.is_file()
            )

            results.append({

                "forecast_type": category,

                "dataset": dataset_name,

                "description": config["description"],

                "relative_path": config["path"],

                "available": available,

                "format": path.suffix.lstrip(".").lower(),

                "file_size_bytes": (
                    path.stat().st_size
                    if available
                    else None
                ),

            })

    return {

        "total_registered": len(results),

        "available_count": sum(
            item["available"]
            for item in results
        ),

        "unavailable_count": sum(
            not item["available"]
            for item in results
        ),

        "datasets": results,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# FORECAST DATASET METADATA
# ============================================================

@router.get(
    "/{forecast_type}/{dataset}/metadata",
    summary="Get forecasting dataset metadata",
)
def forecasting_dataset_metadata(

    forecast_type: str,

    dataset: str,

):

    """Return file metadata and column-level schema."""

    config = get_dataset_config(
        forecast_type,
        dataset,
    )

    path = resolve_dataset_path(
        config["path"]
    )

    dataframe = load_dataframe(
        path
    )

    columns = []

    for column in dataframe.columns:

        series = dataframe[column]

        columns.append({

            "name": str(column),

            "dtype": str(series.dtype),

            "null_count": int(
                series.isna().sum()
            ),

            "non_null_count": int(
                series.notna().sum()
            ),

            "unique_count": int(
                series.nunique(dropna=True)
            ),

        })

    return {

        "forecast_type": forecast_type.lower(),

        "dataset": dataset.lower(),

        "description": config["description"],

        "file_name": path.name,

        "format": path.suffix.lstrip(".").lower(),

        "file_size_bytes": path.stat().st_size,

        "rows": int(len(dataframe)),

        "columns_count": int(len(dataframe.columns)),

        "columns": columns,

        "methodological_notes": METHODOLOGICAL_NOTES,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# FORECAST DATASET RETRIEVAL
# ============================================================

@router.get(
    "/{forecast_type}/{dataset}",
    summary="Retrieve forecasting dataset records",
)
def get_forecasting_dataset(

    forecast_type: str,

    dataset: str,

    limit: int = Query(
        default=100,
        ge=1,
        le=1000,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),

):

    """Retrieve paginated records from a forecast artifact."""

    config = get_dataset_config(
        forecast_type,
        dataset,
    )

    path = resolve_dataset_path(
        config["path"]
    )

    dataframe = load_dataframe(
        path
    )

    total = len(
        dataframe
    )

    page = dataframe.iloc[
        offset:offset + limit
    ]

    records = records_from_dataframe(
        page
    )

    return {

        "forecast_type": forecast_type.lower(),

        "dataset": dataset.lower(),

        "description": config["description"],

        "file_name": path.name,

        "total_rows": int(total),

        "offset": offset,

        "limit": limit,

        "returned_rows": len(records),

        "has_more": (
            offset + len(records) < total
        ),

        "columns": [

            str(column)

            for column in dataframe.columns

        ],

        "records": records,

        "methodological_notes": METHODOLOGICAL_NOTES,

        "generated_at": utc_timestamp(),

    }
