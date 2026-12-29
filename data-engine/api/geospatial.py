
"""
INFRAWISE — Regional and Geospatial Intelligence API
=====================================================

Serves precomputed regional analytics for India and global
electricity datasets.

Capabilities:
- Regional intelligence overview
- Regional dataset catalog
- India regional analytics
- Global regional generation analytics
- Dataset previews
- Dataset metadata and schema
- Pagination
- Availability reporting

Important:
Regional statistical summaries are not geographic boundary
geometries. This API does not infer coordinates.
"""

from __future__ import annotations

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
    prefix="/api/geospatial",
    tags=["Regional and Geospatial Intelligence"],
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
    """Return the initialized unified data access engine."""

    if DATA_ACCESS is None:

        raise HTTPException(
            status_code=503,
            detail=(
                "Regional dataset access is unavailable: "
                f"{DATA_ACCESS_ERROR}"
            ),
        )

    return DATA_ACCESS


# ============================================================
# DATASET REGISTRY
# ============================================================

REGIONAL_DATASETS = {

    "india_region_summary": (
        "india",
        "",
        "region_summary.csv",
    ),

    "india_demand_summary": (
        "india",
        "demand_analytics",
        "india_regional_demand_summary.csv",
    ),

    "india_monthly_demand_supply": (
        "india",
        "demand_supply",
        "monthly_region_demand_supply.csv",
    ),

    "india_region_insights": (
        "india",
        "insights",
        "region_insights.csv",
    ),

    "india_reliability_summary": (
        "india",
        "reliability_analytics",
        "india_regional_reliability_summary.csv",
    ),

    "india_renewable_summary": (
        "india",
        "renewable_analytics",
        "india_regional_renewable_summary.csv",
    ),

    "india_risk_ranking": (
        "india",
        "risk_engine",
        "india_regional_risk_ranking.csv",
    ),

    "global_regional_generation": (
        "global",
        "ember_analytics",
        "ember_regional_total_generation.csv",
    ),

}


# ============================================================
# METHODOLOGICAL NOTES
# ============================================================

METHODOLOGICAL_NOTES = [

    "This API serves precomputed regional analytics.",

    (
        "Regional summaries are not geographic "
        "boundary geometries."
    ),

    "No latitude or longitude coordinates are inferred.",

    (
        "India and global regional classifications "
        "may differ."
    ),

    (
        "Cross-domain comparisons require compatible "
        "definitions and units."
    ),

    (
        "Underlying source coverage and reporting "
        "periods should be checked."
    ),

    (
        "Regional rankings are descriptive outputs "
        "and should not automatically be interpreted "
        "as causal assessments."
    ),

]


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def get_relative_dataset_path(
    dataset_name: str,
) -> str:

    """Resolve a registered dataset identifier to its path."""

    if dataset_name not in REGIONAL_DATASETS:

        raise HTTPException(
            status_code=404,
            detail=(
                f"Unknown regional dataset: {dataset_name}"
            ),
        )

    path_parts = REGIONAL_DATASETS[dataset_name]

    return str(
        Path(
            *[
                part
                for part in path_parts
                if part
            ]
        )
    )


def handle_dataset_error(
    exc: Exception,
):

    """Convert unified data access errors into HTTP responses."""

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
            "Unable to access regional dataset: "
            f"{str(exc)}"
        ),
    ) from exc


def load_regional_dataset(
    dataset_name: str,
) -> pd.DataFrame:

    """Load a registered regional dataset."""

    access = get_data_access()

    relative_path = get_relative_dataset_path(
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
                    "Regional dataset returned "
                    "an invalid data format."
                ),
            )

        if dataframe.empty:

            raise HTTPException(
                status_code=404,
                detail=(
                    "Regional dataset is empty: "
                    f"{dataset_name}"
                ),
            )

        return dataframe

    except HTTPException:

        raise

    except Exception as exc:

        handle_dataset_error(exc)


def dataframe_records(
    dataframe: pd.DataFrame,
) -> list[dict]:

    """Serialize DataFrame records safely."""

    serialized = dataframe.to_json(
        orient="records",
        date_format="iso",
    )

    import json

    return json.loads(
        serialized
    )


# ============================================================
# REGIONAL INTELLIGENCE OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="Regional intelligence overview",
)
def regional_overview():

    """Return regional dataset availability and coverage."""

    access = get_data_access()

    available = []

    for name, path_parts in REGIONAL_DATASETS.items():

        relative_path = str(
            Path(
                *[
                    part
                    for part in path_parts
                    if part
                ]
            )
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

                "domain": path_parts[0],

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

                "domain": path_parts[0],

                "available": False,

                "rows": 0,

                "columns": 0,

            })

    available_count = sum(
        item["available"]
        for item in available
    )

    total = len(
        REGIONAL_DATASETS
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
            "Regional and Geospatial Intelligence API"
        ),

        "status": status,

        "dataset_count": total,

        "available_count": available_count,

        "unavailable_count": (
            total - available_count
        ),

        "datasets": available,

        "methodological_notes": METHODOLOGICAL_NOTES,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# REGIONAL DATASET CATALOG
# ============================================================

@router.get(
    "/catalog",
    summary="List regional datasets",
)
def regional_catalog(

    domain: str | None = Query(
        default=None,
        pattern="^(india|global)$",
    ),

):

    """Return registered regional datasets."""

    datasets = []

    for name, path_parts in REGIONAL_DATASETS.items():

        dataset_domain = path_parts[0]

        if (
            domain is not None
            and dataset_domain != domain
        ):

            continue

        relative_path = str(
            Path(
                *[
                    part
                    for part in path_parts
                    if part
                ]
            )
        )

        datasets.append({

            "name": name,

            "domain": dataset_domain,

            "category": (
                path_parts[1]
                or "regional"
            ),

            "file": path_parts[2],

            "relative_path": relative_path,

        })

    return {

        "total_registered": len(datasets),

        "domain_filter": domain,

        "datasets": datasets,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# REGIONAL DATASET RETRIEVAL
# ============================================================

@router.get(
    "/{dataset_name}",
    summary="Retrieve regional dataset records",
)
def get_regional_dataset(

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

    """Return paginated regional dataset records."""

    dataframe = load_regional_dataset(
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

        "domain": REGIONAL_DATASETS[dataset_name][0],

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
# REGIONAL DATASET METADATA
# ============================================================

@router.get(
    "/{dataset_name}/metadata",
    summary="Get regional dataset metadata",
)
def get_regional_metadata(
    dataset_name: str,
):

    """Return regional dataset schema and metadata."""

    dataframe = load_regional_dataset(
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

        "domain": REGIONAL_DATASETS[dataset_name][0],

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

        "methodological_notes": METHODOLOGICAL_NOTES,

        "generated_at": utc_timestamp(),

    }
