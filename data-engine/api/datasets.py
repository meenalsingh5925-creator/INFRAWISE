
"""
INFRAWISE — Dataset Registry and Access API
============================================

Provides centralized access to processed datasets.

Capabilities:
- Dataset catalog
- Domain filtering
- Dataset search
- Dataset preview
- Dataset metadata
- Dataset schema
- Pagination
- Unified data access
- Consistent error handling

All dataset access is delegated to UnifiedDataAccess.
"""

from __future__ import annotations

import json

from datetime import datetime, timezone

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
    prefix="/api/datasets",
    tags=["Datasets"],
)


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_LIMIT = 50

MAX_LIMIT = 200

DEFAULT_PREVIEW_ROWS = 10

MAX_PREVIEW_ROWS = 100


# ============================================================
# UNIFIED DATA ACCESS
# ============================================================

try:

    data_access = UnifiedDataAccess()

    DATA_ACCESS_ERROR = None

except Exception as exc:

    data_access = None

    DATA_ACCESS_ERROR = str(exc)


def get_access() -> UnifiedDataAccess:
    """Return the initialized unified data access engine."""

    if data_access is None:

        raise HTTPException(
            status_code=503,
            detail=(
                "Dataset access is unavailable: "
                f"{DATA_ACCESS_ERROR}"
            ),
        )

    return data_access


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def safe_int(value, default=0) -> int:
    """Convert a value to an integer safely."""

    try:

        if pd.isna(value):

            return default

        return int(value)

    except (TypeError, ValueError, OverflowError):

        return default


def catalog_record(record) -> dict:
    """Normalize a dataset catalog row."""

    return {

        "dataset_id": str(
            record.get("dataset_id", "")
        ),

        "dataset_name": str(
            record.get("dataset_name", "")
        ),

        "domain": str(
            record.get("domain", "")
        ),

        "format": str(
            record.get("format", "")
        ),

        "file_size_bytes": safe_int(
            record.get("file_size_bytes", 0)
        ),

    }


def serialize_dataframe(
    dataframe: pd.DataFrame,
) -> list:
    """Convert DataFrame records into JSON-safe values."""

    serialized = dataframe.to_json(
        orient="records",
        date_format="iso",
    )

    return json.loads(
        serialized
    )


def handle_dataset_error(exc: Exception):
    """Convert unified data access errors to HTTP errors."""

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

    if isinstance(exc, ValueError):

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    raise HTTPException(
        status_code=500,
        detail=f"Dataset operation failed: {str(exc)}",
    ) from exc


# ============================================================
# DATASET CATALOG
# ============================================================

@router.get(
    "/",
    summary="List available datasets",
)
def list_datasets(
    domain: str | None = Query(
        default=None
    ),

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
    """Return a paginated dataset catalog."""

    access = get_access()

    try:

        catalog = access.list_datasets(
            domain=domain
        )

        if not isinstance(catalog, pd.DataFrame):

            raise HTTPException(
                status_code=500,
                detail="Dataset catalog returned an invalid format.",
            )

        total = len(
            catalog
        )

        selected = catalog.iloc[
            offset:offset + limit
        ]

        records = [

            catalog_record(row)

            for _, row in selected.iterrows()

        ]

    except HTTPException:

        raise

    except Exception as exc:

        handle_dataset_error(exc)

    return {

        "total": int(total),

        "domain": domain,

        "limit": limit,

        "offset": offset,

        "count": len(records),

        "has_more": (
            offset + len(records) < total
        ),

        "datasets": records,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET SEARCH
# ============================================================

@router.get(
    "/search",
    summary="Search registered datasets",
)
def search_datasets(
    keyword: str = Query(
        min_length=1,
        max_length=200,
    ),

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
    """Search the registered dataset catalog."""

    access = get_access()

    try:

        results = access.search_datasets(
            keyword.strip()
        )

        if not isinstance(results, pd.DataFrame):

            raise HTTPException(
                status_code=500,
                detail="Dataset search returned an invalid format.",
            )

        total = len(
            results
        )

        selected = results.iloc[
            offset:offset + limit
        ]

        records = [

            catalog_record(row)

            for _, row in selected.iterrows()

        ]

    except HTTPException:

        raise

    except Exception as exc:

        handle_dataset_error(exc)

    return {

        "keyword": keyword.strip(),

        "total_matches": int(total),

        "limit": limit,

        "offset": offset,

        "count": len(records),

        "has_more": (
            offset + len(records) < total
        ),

        "datasets": records,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET PREVIEW
# ============================================================

@router.get(
    "/preview",
    summary="Preview dataset records",
)
def preview_dataset(
    dataset_id: str = Query(
        min_length=1,
        max_length=1024,
    ),

    rows: int = Query(
        default=DEFAULT_PREVIEW_ROWS,
        ge=1,
        le=MAX_PREVIEW_ROWS,
    ),

):
    """Return a limited preview of a registered dataset."""

    access = get_access()

    try:

        dataframe = access.load_dataset(
            dataset_id
        )

        if not isinstance(dataframe, pd.DataFrame):

            raise HTTPException(
                status_code=500,
                detail="Dataset returned an invalid data format.",
            )

        preview = dataframe.head(
            rows
        )

        records = serialize_dataframe(
            preview
        )

    except HTTPException:

        raise

    except Exception as exc:

        handle_dataset_error(exc)

    return {

        "dataset_id": dataset_id,

        "total_rows": int(
            len(dataframe)
        ),

        "returned_rows": len(records),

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
    "/{dataset_id:path}",
    summary="Get dataset metadata",
)
def get_dataset_details(
    dataset_id: str,
):
    """Return metadata for a registered dataset."""

    access = get_access()

    try:

        description = access.describe_dataset(
            dataset_id
        )

    except Exception as exc:

        handle_dataset_error(exc)

    if isinstance(description, dict):

        return {

            **description,

            "generated_at": utc_timestamp(),

        }

    return {

        "dataset_id": dataset_id,

        "metadata": description,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET SCHEMA
# ============================================================

@router.get(
    "/{dataset_id:path}/schema",
    summary="Get dataset schema",
)
def get_dataset_schema(
    dataset_id: str,
):
    """Return column names and data types."""

    access = get_access()

    try:

        schema = access.get_dataset_schema(
            dataset_id
        )

    except Exception as exc:

        handle_dataset_error(exc)

    if isinstance(schema, dict):

        return {

            "dataset_id": dataset_id,

            **schema,

            "generated_at": utc_timestamp(),

        }

    return {

        "dataset_id": dataset_id,

        "schema": schema,

        "generated_at": utc_timestamp(),

    }
