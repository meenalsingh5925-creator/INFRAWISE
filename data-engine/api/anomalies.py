
"""
INFRAWISE — Anomaly Detection and Alerts API
=============================================

Serves precomputed anomaly detection and data-quality outputs.

Capabilities:
- Anomaly API overview
- Dataset availability
- Dataset catalog
- Domain/category filtering
- Paginated anomaly records
- Dataset metadata
- Column-level statistics
- Methodological transparency

This API does not execute new anomaly detection calculations.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from fastapi import APIRouter, HTTPException, Query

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
    prefix="/api/anomalies",
    tags=["Anomaly Detection and Alerts"],
)


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_LIMIT = 100

MAX_LIMIT = 5000


# ============================================================
# UNIFIED DATA ACCESS
# ============================================================

try:

    DATA_ACCESS = UnifiedDataAccess()

    DATA_ACCESS_ERROR = None

except Exception as exc:

    DATA_ACCESS = None

    DATA_ACCESS_ERROR = str(exc)


def get_data_access() -> UnifiedDataAccess:
    """Return the initialized unified data access layer."""

    if DATA_ACCESS is None:

        raise HTTPException(
            status_code=503,
            detail=(
                "Anomaly data access unavailable: "
                f"{DATA_ACCESS_ERROR}"
            ),
        )

    return DATA_ACCESS


# ============================================================
# DATASET REGISTRY
# ============================================================

ANOMALY_DATASETS = {

    "detection_summary": (
        "india",
        "anomaly_detection",
        "india_anomaly_detection_summary.csv",
    ),

    "data_quality_anomalies": (
        "india",
        "anomaly_detection",
        "india_data_quality_anomalies.csv",
    ),

    "national_time_series": (
        "india",
        "anomaly_detection",
        "india_national_time_series_anomalies.csv",
    ),

    "peak_demand": (
        "india",
        "anomaly_detection",
        "india_peak_demand_anomalies.csv",
    ),

    "state_statistical": (
        "india",
        "anomaly_detection",
        "india_state_statistical_anomalies.csv",
    ),

    "supply_anomaly_register": (
        "india",
        "demand_supply",
        "india_supply_anomaly_register.csv",
    ),

    "reliability_anomaly_register": (
        "india",
        "reliability_analytics",
        "india_reliability_anomaly_register.csv",
    ),

}


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return the current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def resolve_dataset_path(
    dataset_name: str,
) -> str:
    """Resolve a dataset using the approved registry."""

    if dataset_name not in ANOMALY_DATASETS:

        raise HTTPException(
            status_code=404,
            detail=f"Unknown anomaly dataset: {dataset_name}",
        )

    return str(
        Path(
            *ANOMALY_DATASETS[dataset_name]
        )
    )


def load_anomaly_dataset(
    dataset_name: str,
    allow_empty: bool = False,
) -> pd.DataFrame:
    """Load a registered anomaly dataset."""

    relative_path = resolve_dataset_path(
        dataset_name
    )

    access = get_data_access()

    try:

        dataframe = access.load_dataset(
            relative_path
        )

        if dataframe is None:

            raise HTTPException(
                status_code=404,
                detail=(
                    "Anomaly dataset unavailable: "
                    f"{dataset_name}"
                ),
            )

        if not isinstance(dataframe, pd.DataFrame):

            raise HTTPException(
                status_code=500,
                detail=(
                    "Anomaly dataset returned an "
                    "unexpected data format."
                ),
            )

        if dataframe.empty and not allow_empty:

            raise HTTPException(
                status_code=404,
                detail=(
                    "Anomaly dataset is empty: "
                    f"{dataset_name}"
                ),
            )

        return dataframe

    except HTTPException:

        raise

    except DatasetNotFoundError as exc:

        raise HTTPException(
            status_code=404,
            detail=(
                "Anomaly dataset file not found: "
                f"{dataset_name}"
            ),
        ) from exc

    except AmbiguousDatasetError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except DatasetAccessError as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to load anomaly dataset: "
                f"{str(exc)}"
            ),
        ) from exc


def dataframe_records(
    dataframe: pd.DataFrame,
) -> list:
    """Convert DataFrame rows to JSON-safe records."""

    clean_dataframe = dataframe.astype(
        object
    ).where(
        pd.notna(dataframe),
        None,
    )

    return clean_dataframe.to_dict(
        orient="records"
    )


def get_column_metadata(
    dataframe: pd.DataFrame,
) -> list:
    """Generate metadata for every dataset column."""

    metadata = []

    for column in dataframe.columns:

        series = dataframe[column]

        metadata.append({

            "column": str(column),

            "dtype": str(
                series.dtype
            ),

            "null_count": int(
                series.isna().sum()
            ),

            "non_null_count": int(
                series.notna().sum()
            ),

            "unique_values": int(
                series.nunique(
                    dropna=True
                )
            ),

        })

    return metadata


def get_dataset_availability(
    dataset_name: str,
) -> dict:
    """Return availability information without stopping the catalog."""

    try:

        dataframe = load_anomaly_dataset(
            dataset_name,
            allow_empty=True,
        )

        return {

            "dataset": dataset_name,

            "domain": ANOMALY_DATASETS[dataset_name][0],

            "category": ANOMALY_DATASETS[dataset_name][1],

            "file": ANOMALY_DATASETS[dataset_name][2],

            "available": True,

            "rows": int(
                len(dataframe)
            ),

            "columns": int(
                len(dataframe.columns)
            ),

            "empty": bool(
                dataframe.empty
            ),

        }

    except HTTPException as exc:

        return {

            "dataset": dataset_name,

            "domain": ANOMALY_DATASETS[dataset_name][0],

            "category": ANOMALY_DATASETS[dataset_name][1],

            "file": ANOMALY_DATASETS[dataset_name][2],

            "available": False,

            "rows": 0,

            "columns": 0,

            "empty": None,

            "error": exc.detail,

        }


# ============================================================
# API OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="Anomaly detection API overview",
)
def anomaly_overview():
    """Return anomaly module status and dataset availability."""

    available = [

        get_dataset_availability(name)

        for name in ANOMALY_DATASETS

    ]

    available_count = sum(
        item["available"]
        for item in available
    )

    total_count = len(
        ANOMALY_DATASETS
    )

    if available_count == total_count:

        status = "operational"

    elif available_count > 0:

        status = "partially_available"

    else:

        status = "unavailable"

    return {

        "application": "INFRAWISE",

        "module": "Anomaly Detection and Alerts API",

        "status": status,

        "dataset_count": total_count,

        "available_count": int(
            available_count
        ),

        "unavailable_count": int(
            total_count - available_count
        ),

        "datasets": available,

        "methodological_notes": [

            "This API serves precomputed anomaly detection outputs.",

            "It does not execute new anomaly detection calculations.",

            "Anomaly flags identify statistically or analytically unusual observations.",

            "An anomaly does not independently establish an infrastructure failure.",

            "Supply and reliability anomaly registers retain their original source definitions.",

            "Data quality anomalies may reflect missing, inconsistent or unusual records.",

            "Investigate source coverage and reporting definitions before operational action.",

        ],

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET CATALOG
# ============================================================

@router.get(
    "/catalog",
    summary="List registered anomaly datasets",
)
def anomaly_catalog(
    domain: str | None = Query(
        default=None
    ),

    category: str | None = Query(
        default=None
    ),

):
    """Return the registered anomaly dataset catalog."""

    datasets = []

    for name, path_parts in ANOMALY_DATASETS.items():

        dataset_domain = path_parts[0]

        dataset_category = path_parts[1]

        if domain and dataset_domain != domain:

            continue

        if category and dataset_category != category:

            continue

        datasets.append({

            "name": name,

            "domain": dataset_domain,

            "category": dataset_category,

            "file": path_parts[2],

            "dataset_id": str(
                Path(*path_parts)
            ),

        })

    return {

        "total_registered": len(
            ANOMALY_DATASETS
        ),

        "total_matching": len(
            datasets
        ),

        "domain_filter": domain,

        "category_filter": category,

        "datasets": datasets,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# CATALOG STATISTICS
# ============================================================

@router.get(
    "/catalog/statistics",
    summary="Anomaly catalog statistics",
)
def anomaly_catalog_statistics():
    """Return dataset counts by domain and category."""

    domain_counts = {}

    category_counts = {}

    for path_parts in ANOMALY_DATASETS.values():

        domain = path_parts[0]

        category = path_parts[1]

        domain_counts[domain] = (
            domain_counts.get(domain, 0) + 1
        )

        key = f"{domain}.{category}"

        category_counts[key] = (
            category_counts.get(key, 0) + 1
        )

    return {

        "total_registered": len(
            ANOMALY_DATASETS
        ),

        "domain_counts": domain_counts,

        "category_counts": category_counts,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# ANOMALY DATASET RETRIEVAL
# ============================================================

@router.get(
    "/{dataset_name}",
    summary="Retrieve anomaly dataset records",
)
def get_anomaly_dataset(
    dataset_name: str,

    limit: int = Query(
        default=DEFAULT_LIMIT,
        ge=1,
        le=MAX_LIMIT,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),

):
    """Return paginated records from an anomaly dataset."""

    dataframe = load_anomaly_dataset(
        dataset_name
    )

    total_rows = len(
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

        "dataset_id": resolve_dataset_path(
            dataset_name
        ),

        "total_rows": int(
            total_rows
        ),

        "returned_rows": len(
            records
        ),

        "limit": limit,

        "offset": offset,

        "has_more": (
            offset + len(records) < total_rows
        ),

        "columns": [

            str(column)

            for column in dataframe.columns

        ],

        "records": records,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET METADATA
# ============================================================

@router.get(
    "/{dataset_name}/metadata",
    summary="Retrieve anomaly dataset metadata",
)
def get_anomaly_metadata(
    dataset_name: str,
):
    """Return detailed metadata for an anomaly dataset."""

    dataframe = load_anomaly_dataset(
        dataset_name
    )

    return {

        "dataset": dataset_name,

        "dataset_id": resolve_dataset_path(
            dataset_name
        ),

        "rows": int(
            len(dataframe)
        ),

        "column_count": int(
            len(dataframe.columns)
        ),

        "columns": [

            str(column)

            for column in dataframe.columns

        ],

        "dtypes": {

            str(column): str(dtype)

            for column, dtype in dataframe.dtypes.items()

        },

        "missing_values": {

            str(column): int(count)

            for column, count in dataframe.isna().sum().items()

        },

        "column_metadata": get_column_metadata(
            dataframe
        ),

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET SCHEMA
# ============================================================

@router.get(
    "/{dataset_name}/schema",
    summary="Retrieve anomaly dataset schema",
)
def get_anomaly_schema(
    dataset_name: str,
):
    """Return column names and data types."""

    dataframe = load_anomaly_dataset(
        dataset_name
    )

    return {

        "dataset": dataset_name,

        "dataset_id": resolve_dataset_path(
            dataset_name
        ),

        "column_count": int(
            len(dataframe.columns)
        ),

        "columns": [

            {

                "name": str(column),

                "dtype": str(
                    dataframe[column].dtype
                ),

                "nullable": bool(
                    dataframe[column].isna().any()
                ),

            }

            for column in dataframe.columns

        ],

        "generated_at": utc_timestamp(),

    }
