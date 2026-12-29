
"""
INFRAWISE — Reliability Intelligence API
=========================================

Serves precomputed India electricity reliability analytics.

Capabilities:
- Reliability overview
- Dataset catalog
- Annual reliability summaries
- Monthly reliability trends
- National monthly indicators
- Regional reliability
- State reliability
- Seasonal reliability
- Reliability anomaly register
- Dataset metadata and schema
- Paginated data access

This API serves existing analytical outputs.
It does not independently recalculate reliability indicators.
"""

from __future__ import annotations

import json

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)

from processing.unified_data_access import (
    UnifiedDataAccess,
    DatasetNotFoundError,
    AmbiguousDatasetError,
    DatasetAccessError,
)


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/reliability",
    tags=["Reliability Intelligence"],
)


# ============================================================
# DATA ACCESS
# ============================================================

try:

    DATA_ACCESS = UnifiedDataAccess()

    DATA_ACCESS_ERROR = None

except Exception as exc:

    DATA_ACCESS = None

    DATA_ACCESS_ERROR = str(exc)


def get_data_access() -> UnifiedDataAccess:
    """Return the unified data access engine."""

    if DATA_ACCESS is None:

        raise HTTPException(
            status_code=503,
            detail=(
                "Reliability data access is unavailable: "
                f"{DATA_ACCESS_ERROR}"
            ),
        )

    return DATA_ACCESS


# ============================================================
# DATASET REGISTRY
# ============================================================

RELIABILITY_DATASETS = {

    "annual_summary": (
        "india",
        "reliability_analytics",
        "india_annual_reliability_summary.csv",
    ),

    "monthly_trends": (
        "india",
        "reliability_analytics",
        "india_monthly_reliability_trends.csv",
    ),

    "national_monthly": (
        "india",
        "reliability_analytics",
        "india_national_reliability_monthly.csv",
    ),

    "regional_summary": (
        "india",
        "reliability_analytics",
        "india_regional_reliability_summary.csv",
    ),

    "anomaly_register": (
        "india",
        "reliability_analytics",
        "india_reliability_anomaly_register.csv",
    ),

    "seasonal_summary": (
        "india",
        "reliability_analytics",
        "india_seasonal_reliability_summary.csv",
    ),

    "state_summary": (
        "india",
        "reliability_analytics",
        "india_state_reliability_summary.csv",
    ),

}


# ============================================================
# METHODOLOGICAL NOTES
# ============================================================

METHODOLOGICAL_NOTES = [

    "This API serves precomputed reliability analytics.",

    "It does not recalculate reliability indicators.",

    (
        "Historical trends describe the underlying "
        "source reporting periods."
    ),

    (
        "Anomaly records indicate data patterns flagged "
        "by the existing analytics pipeline."
    ),

    (
        "Anomaly flags do not independently establish "
        "infrastructure failures."
    ),

    (
        "Regional and state summaries depend on "
        "source coverage and definitions."
    ),

    (
        "Missing observations must not be interpreted as zero."
    ),

    (
        "Reliability indicators require consistent "
        "customer, outage and interruption definitions."
    ),

]


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return the current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def get_relative_path(
    dataset_name: str,
) -> str:

    """Return the registered relative dataset path."""

    if dataset_name not in RELIABILITY_DATASETS:

        raise HTTPException(
            status_code=404,
            detail=(
                f"Unknown reliability dataset: {dataset_name}"
            ),
        )

    return str(
        Path(
            *RELIABILITY_DATASETS[dataset_name]
        )
    )


def handle_dataset_error(
    exc: Exception,
):

    """Convert data access errors into HTTP responses."""

    if isinstance(exc, DatasetNotFoundError):

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    if isinstance(exc, AmbiguousDatasetError):

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    if isinstance(exc, DatasetAccessError):

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    if isinstance(exc, FileNotFoundError):

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    if isinstance(exc, ValueError):

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    raise HTTPException(
        status_code=500,
        detail=(
            "Unable to load reliability dataset: "
            f"{str(exc)}"
        ),
    ) from exc


def dataframe_records(
    dataframe: pd.DataFrame,
) -> list[dict]:

    """Serialize records into JSON-safe dictionaries."""

    serialized = dataframe.to_json(
        orient="records",
        date_format="iso",
    )

    return json.loads(
        serialized
    )


# ============================================================
# DATASET LOADER
# ============================================================

def load_reliability_dataset(
    dataset_name: str,
) -> pd.DataFrame:

    """Load a registered reliability dataset."""

    access = get_data_access()

    relative_path = get_relative_path(
        dataset_name
    )

    try:

        dataframe = access.load_dataset(
            relative_path
        )

        if not isinstance(dataframe, pd.DataFrame):

            raise HTTPException(
                status_code=500,
                detail=(
                    "Reliability dataset returned "
                    "an invalid data format."
                ),
            )

        if dataframe.empty:

            raise HTTPException(
                status_code=404,
                detail=(
                    "Reliability dataset is empty: "
                    f"{dataset_name}"
                ),
            )

        return dataframe

    except HTTPException:

        raise

    except Exception as exc:

        handle_dataset_error(exc)


# ============================================================
# RELIABILITY OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="Reliability intelligence overview",
)
def reliability_overview():

    """Return dataset availability and reliability coverage."""

    access = get_data_access()

    available = []

    for name, path_parts in RELIABILITY_DATASETS.items():

        relative_path = str(
            Path(*path_parts)
        )

        try:

            dataframe = access.load_dataset(
                relative_path
            )

            valid = (
                isinstance(dataframe, pd.DataFrame)
                and not dataframe.empty
            )

            available.append({

                "dataset": name,

                "available": valid,

                "rows": (
                    int(len(dataframe))
                    if valid
                    else 0
                ),

                "columns": (
                    int(len(dataframe.columns))
                    if valid
                    else 0
                ),

            })

        except Exception:

            available.append({

                "dataset": name,

                "available": False,

                "rows": 0,

                "columns": 0,

            })

    available_count = sum(
        item["available"]
        for item in available
    )

    total = len(
        RELIABILITY_DATASETS
    )

    if available_count == total:

        status = "operational"

    elif available_count > 0:

        status = "partially_available"

    else:

        status = "unavailable"

    return {

        "platform": "INFRAWISE",

        "module": (
            "Reliability Intelligence API"
        ),

        "status": status,

        "dataset_count": total,

        "available_count": available_count,

        "unavailable_count": (
            total - available_count
        ),

        "datasets": available,

        "methodological_notes": (
            METHODOLOGICAL_NOTES
        ),

        "generated_at": utc_timestamp(),

    }


# ============================================================
# RELIABILITY DATASET CATALOG
# ============================================================

@router.get(
    "/catalog",
    summary="List reliability datasets",
)
def reliability_catalog():

    """Return all registered reliability datasets."""

    datasets = []

    for name, path_parts in RELIABILITY_DATASETS.items():

        datasets.append({

            "name": name,

            "domain": path_parts[0],

            "category": path_parts[1],

            "file": path_parts[2],

            "relative_path": str(
                Path(*path_parts)
            ),

        })

    return {

        "total_registered": len(datasets),

        "datasets": datasets,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# RELIABILITY DATASET RETRIEVAL
# ============================================================

@router.get(
    "/{dataset_name}",
    summary="Retrieve reliability dataset records",
)
def get_reliability_dataset(

    dataset_name: str,

    limit: int = Query(
        default=100,
        ge=1,
        le=5000,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),

):

    """Return paginated reliability dataset records."""

    dataframe = load_reliability_dataset(
        dataset_name
    )

    total = len(
        dataframe
    )

    page = dataframe.iloc[
        offset:offset + limit
    ]

    records = dataframe_records(
        page
    )

    return {

        "dataset": dataset_name,

        "domain": RELIABILITY_DATASETS[dataset_name][0],

        "total_rows": int(total),

        "returned_rows": len(records),

        "limit": limit,

        "offset": offset,

        "has_more": (
            offset + len(records) < total
        ),

        "columns": [

            str(column)

            for column in dataframe.columns

        ],

        "records": records,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# RELIABILITY DATASET METADATA
# ============================================================

@router.get(
    "/{dataset_name}/metadata",
    summary="Get reliability dataset metadata",
)
def get_reliability_metadata(
    dataset_name: str,
):

    """Return column-level schema and missing-value statistics."""

    dataframe = load_reliability_dataset(
        dataset_name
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

        "dataset": dataset_name,

        "domain": RELIABILITY_DATASETS[dataset_name][0],

        "rows": int(len(dataframe)),

        "columns": columns,

        "column_count": int(
            len(dataframe.columns)
        ),

        "missing_values": {

            str(column): int(count)

            for column, count
            in dataframe.isna().sum().items()

        },

        "methodological_notes": (
            METHODOLOGICAL_NOTES
        ),

        "generated_at": utc_timestamp(),

    }
