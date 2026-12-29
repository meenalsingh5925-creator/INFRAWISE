
"""
INFRAWISE — Risk Intelligence API
===================================

Serves precomputed India electricity demand-supply
risk analytics.

Capabilities:
- Risk overview
- Dataset catalog
- Annual risk summaries
- Monthly risk priorities
- National monthly risk
- Regional risk rankings
- State risk rankings
- Data quality register
- Dataset metadata
- Paginated data access

Risk scores are prioritisation indicators.
They are not calibrated probabilities of infrastructure failure.

This API serves existing analytical outputs.
It does not independently recalculate risk.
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
    prefix="/api/risk",
    tags=["Risk Intelligence"],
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
                "Risk data access is unavailable: "
                f"{DATA_ACCESS_ERROR}"
            ),
        )

    return DATA_ACCESS


# ============================================================
# DATASET REGISTRY
# ============================================================

RISK_DATASETS = {

    "annual_summary": (
        "india",
        "risk_engine",
        "india_annual_risk_summary.csv",
    ),

    "monthly_priority": (
        "india",
        "risk_engine",
        "india_monthly_risk_priority.csv",
    ),

    "national_monthly": (
        "india",
        "risk_engine",
        "india_national_monthly_risk.csv",
    ),

    "regional_ranking": (
        "india",
        "risk_engine",
        "india_regional_risk_ranking.csv",
    ),

    "state_ranking": (
        "india",
        "risk_engine",
        "india_state_risk_ranking.csv",
    ),

    "data_quality": (
        "india",
        "risk_engine",
        "india_risk_data_quality_register.csv",
    ),

}


# ============================================================
# METHODOLOGICAL NOTES
# ============================================================

METHODOLOGICAL_NOTES = [

    (
        "Risk scores are prioritisation indicators, "
        "not calibrated probabilities."
    ),

    (
        "Regional and state rankings reflect "
        "the underlying processed dataset."
    ),

    (
        "Data quality limitations should be reviewed "
        "before operational decisions."
    ),

    (
        "This API serves precomputed risk outputs "
        "and does not recalculate risk."
    ),

    (
        "Relative risk scores depend on the comparison "
        "population and available observations."
    ),

    (
        "Missing observations must not be interpreted as zero."
    ),

    (
        "Risk classifications should not be treated "
        "as independently validated failure predictions."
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

    """Resolve a registered risk dataset path."""

    if dataset_name not in RISK_DATASETS:

        raise HTTPException(
            status_code=404,
            detail=(
                f"Unknown risk dataset: {dataset_name}"
            ),
        )

    return str(
        Path(
            *RISK_DATASETS[dataset_name]
        )
    )


def handle_dataset_error(
    exc: Exception,
):

    """Translate data access errors into HTTP responses."""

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
            "Unable to load risk dataset: "
            f"{str(exc)}"
        ),
    ) from exc


def dataframe_records(
    dataframe: pd.DataFrame,
) -> list[dict]:

    """Convert dataframe records into JSON-safe dictionaries."""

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

def load_risk_dataset(
    dataset_name: str,
) -> pd.DataFrame:

    """Load a registered risk dataset."""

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
                    "Risk dataset returned "
                    "an invalid data format."
                ),
            )

        if dataframe.empty:

            raise HTTPException(
                status_code=404,
                detail=(
                    "Risk dataset is empty: "
                    f"{dataset_name}"
                ),
            )

        return dataframe

    except HTTPException:

        raise

    except Exception as exc:

        handle_dataset_error(exc)


# ============================================================
# RISK OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="Risk intelligence overview",
)
def risk_overview():

    """Return risk dataset availability and coverage."""

    access = get_data_access()

    available = []

    for name, path_parts in RISK_DATASETS.items():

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
        RISK_DATASETS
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
            "Risk Intelligence API"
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
# RISK DATASET CATALOG
# ============================================================

@router.get(
    "/catalog",
    summary="List risk datasets",
)
def risk_catalog():

    """Return all registered risk datasets."""

    datasets = []

    for name, path_parts in RISK_DATASETS.items():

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
# RISK DATASET RETRIEVAL
# ============================================================

@router.get(
    "/{dataset_name}",
    summary="Retrieve risk dataset records",
)
def get_risk_dataset(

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

    """Return paginated risk dataset records."""

    dataframe = load_risk_dataset(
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

        "domain": RISK_DATASETS[dataset_name][0],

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
# RISK DATASET METADATA
# ============================================================

@router.get(
    "/{dataset_name}/metadata",
    summary="Get risk dataset metadata",
)
def get_risk_metadata(
    dataset_name: str,
):

    """Return schema and missing-value statistics."""

    dataframe = load_risk_dataset(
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

        "domain": RISK_DATASETS[dataset_name][0],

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
