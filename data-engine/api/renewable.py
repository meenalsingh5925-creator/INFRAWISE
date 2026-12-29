
"""
INFRAWISE — Renewable Energy Intelligence API
================================================

Serves precomputed India renewable analytics and global
energy transition datasets.

Capabilities:
- Renewable energy overview
- India and global dataset catalog
- Renewable generation summaries
- State and regional analytics
- Clean energy transition rankings
- Fossil fuel transition analytics
- Renewable transition trends
- Dataset metadata and schema
- Paginated dataset retrieval

India renewable analytics and global transition analytics
are maintained as separate data domains.

This API serves existing analytical outputs.
It does not independently recalculate indicators.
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
    prefix="/api/renewable",
    tags=["Renewable Energy Intelligence"],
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
                "Renewable data access is unavailable: "
                f"{DATA_ACCESS_ERROR}"
            ),
        )

    return DATA_ACCESS


# ============================================================
# DATASET REGISTRY
# ============================================================

RENEWABLE_DATASETS = {

    # --------------------------------------------------------
    # INDIA RENEWABLE ANALYTICS
    # --------------------------------------------------------

    "india_capacity_generation": (
        "india",
        "renewable_analytics",
        "india_capacity_generation_summary.csv",
    ),

    "india_fuel_generation": (
        "india",
        "renewable_analytics",
        "india_fuel_generation_summary.csv",
    ),

    "india_regional_summary": (
        "india",
        "renewable_analytics",
        "india_regional_renewable_summary.csv",
    ),

    "india_renewable_comparison": (
        "india",
        "renewable_analytics",
        "india_renewable_vs_nonrenewable.csv",
    ),

    "india_state_fuel_breakdown": (
        "india",
        "renewable_analytics",
        "india_state_renewable_fuel_breakdown.csv",
    ),

    "india_state_summary": (
        "india",
        "renewable_analytics",
        "india_state_renewable_summary.csv",
    ),

    # --------------------------------------------------------
    # GLOBAL ENERGY TRANSITION ANALYTICS
    # --------------------------------------------------------

    "global_clean_share_ranking": (
        "global",
        "energy_transition",
        "global_clean_share_ranking.csv",
    ),

    "global_clean_transition_trends": (
        "global",
        "energy_transition",
        "global_clean_transition_trends.csv",
    ),

    "global_energy_transition_history": (
        "global",
        "energy_transition",
        "global_energy_transition_history.csv",
    ),

    "global_fossil_share_ranking": (
        "global",
        "energy_transition",
        "global_fossil_share_ranking.csv",
    ),

    "global_fossil_transition_trends": (
        "global",
        "energy_transition",
        "global_fossil_transition_trends.csv",
    ),

    "global_latest_indicators": (
        "global",
        "energy_transition",
        "global_latest_transition_indicators.csv",
    ),

    "global_renewable_share_ranking": (
        "global",
        "energy_transition",
        "global_renewable_share_ranking.csv",
    ),

    "global_renewables_transition_trends": (
        "global",
        "energy_transition",
        "global_renewables_transition_trends.csv",
    ),

    "global_transition_coverage": (
        "global",
        "energy_transition",
        "global_transition_data_coverage.csv",
    ),

    "india_transition_history": (
        "global",
        "energy_transition",
        "india_energy_transition_history.csv",
    ),

    "india_transition_summary": (
        "global",
        "energy_transition",
        "india_energy_transition_summary.csv",
    ),

    "india_fossil_clean_transition": (
        "global",
        "energy_transition",
        "india_fossil_clean_transition.csv",
    ),

    "india_renewable_transition_trend": (
        "global",
        "energy_transition",
        "india_renewable_transition_trend.csv",
    ),

}


# ============================================================
# METHODOLOGICAL NOTES
# ============================================================

METHODOLOGICAL_NOTES = [

    (
        "This API serves precomputed renewable and "
        "energy transition analytics."
    ),

    (
        "It does not independently recalculate forecasts "
        "or renewable indicators."
    ),

    (
        "India renewable analytics and global transition "
        "analytics are separate data domains."
    ),

    (
        "Clean energy and renewable energy are not "
        "necessarily identical categories."
    ),

    (
        "Historical trends and rankings depend on "
        "underlying source coverage."
    ),

    (
        "Missing observations must not be interpreted as zero."
    ),

    (
        "Source definitions, units and reporting periods "
        "should be checked before comparisons."
    ),

    (
        "Global country totals and aggregate regional "
        "records must not be added together."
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

    if dataset_name not in RENEWABLE_DATASETS:

        raise HTTPException(
            status_code=404,
            detail=(
                f"Unknown renewable dataset: {dataset_name}"
            ),
        )

    return str(
        Path(
            *RENEWABLE_DATASETS[dataset_name]
        )
    )


def handle_dataset_error(
    exc: Exception,
):

    """Translate unified data access errors into HTTP errors."""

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
            "Unable to load renewable dataset: "
            f"{str(exc)}"
        ),
    ) from exc


def dataframe_records(
    dataframe: pd.DataFrame,
) -> list[dict]:

    """Convert dataframe records into JSON-safe objects."""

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

def load_renewable_dataset(
    dataset_name: str,
) -> pd.DataFrame:

    """Load a registered renewable energy dataset."""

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
                    "Renewable dataset returned "
                    "an invalid data format."
                ),
            )

        if dataframe.empty:

            raise HTTPException(
                status_code=404,
                detail=(
                    "Renewable dataset is empty: "
                    f"{dataset_name}"
                ),
            )

        return dataframe

    except HTTPException:

        raise

    except Exception as exc:

        handle_dataset_error(exc)


# ============================================================
# RENEWABLE ENERGY OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="Renewable energy intelligence overview",
)
def renewable_overview():

    """Return India and global renewable dataset availability."""

    access = get_data_access()

    available = []

    for name, path_parts in RENEWABLE_DATASETS.items():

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
        RENEWABLE_DATASETS
    )

    if available_count == total:

        status = "operational"

    elif available_count > 0:

        status = "partially_available"

    else:

        status = "unavailable"

    india_count = sum(
        item["domain"] == "india"
        for item in available
    )

    global_count = sum(
        item["domain"] == "global"
        for item in available
    )

    return {

        "platform": "INFRAWISE",

        "module": (
            "Renewable Energy Intelligence API"
        ),

        "status": status,

        "dataset_count": total,

        "available_count": available_count,

        "unavailable_count": (
            total - available_count
        ),

        "domain_summary": {

            "india_registered": india_count,

            "global_registered": global_count,

            "india_available": sum(
                item["available"]
                for item in available
                if item["domain"] == "india"
            ),

            "global_available": sum(
                item["available"]
                for item in available
                if item["domain"] == "global"
            ),

        },

        "datasets": available,

        "methodological_notes": (
            METHODOLOGICAL_NOTES
        ),

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET CATALOG
# ============================================================

@router.get(
    "/catalog",
    summary="List renewable energy datasets",
)
def renewable_catalog(

    domain: str | None = Query(
        default=None,
        pattern="^(india|global)$",
    ),

):

    """Return registered renewable and transition datasets."""

    datasets = []

    for name, path_parts in RENEWABLE_DATASETS.items():

        if (
            domain is not None
            and path_parts[0] != domain
        ):

            continue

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

        "domain_filter": domain,

        "datasets": datasets,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET RETRIEVAL
# ============================================================

@router.get(
    "/{dataset_name}",
    summary="Retrieve renewable dataset records",
)
def get_renewable_dataset(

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

    """Return paginated renewable dataset records."""

    dataframe = load_renewable_dataset(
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

        "domain": RENEWABLE_DATASETS[dataset_name][0],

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
# DATASET METADATA
# ============================================================

@router.get(
    "/{dataset_name}/metadata",
    summary="Get renewable dataset metadata",
)
def get_renewable_metadata(
    dataset_name: str,
):

    """Return dataset schema and quality metadata."""

    dataframe = load_renewable_dataset(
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

        "domain": RENEWABLE_DATASETS[dataset_name][0],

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
