
"""
INFRAWISE — Source Management and Acquisition API
=================================================

Provides:
- Source registry overview
- Master, India and Global source catalogs
- Individual source lookup
- Acquisition provenance records
- SHA-256 file integrity verification
- Pagination
- Registry consistency reporting

This API is read-only.
It does not initiate dataset downloads or acquisitions.
"""

from __future__ import annotations

import hashlib
import json

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from api.security import require_role


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/sources",
    tags=["Source Management and Acquisition"],
)


# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_ROOT = Path(
    __file__
).resolve().parents[1]

DATA_DIR = (
    PROJECT_ROOT / "data"
)

REGISTRIES = {

    "master": (
        DATA_DIR / "master_source_registry.json"
    ),

    "india": (
        DATA_DIR / "source_registry_india.json"
    ),

    "global": (
        DATA_DIR / "source_registry_global.json"
    ),

}

PROVENANCE_FILE = (
    DATA_DIR / "data_provenance.json"
)


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:

    return datetime.now(
        timezone.utc
    ).isoformat()


def load_json(
    path: Path,
) -> Any:

    """Load a JSON file with controlled API errors."""

    if not path.exists():

        raise HTTPException(
            status_code=404,
            detail=f"File not found: {path.name}",
        )

    if not path.is_file():

        raise HTTPException(
            status_code=500,
            detail=f"Expected a file: {path.name}",
        )

    try:

        with path.open(
            "r",
            encoding="utf-8",
        ) as file:

            return json.load(file)

    except json.JSONDecodeError as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Invalid JSON: {path.name}",
        ) from exc

    except OSError as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Unable to read file: {path.name}",
        ) from exc


def extract_registry_records(
    data: Any,
    scope: str,
) -> list[dict]:

    """
    Support both legacy list-based registries
    and versioned registry objects.
    """

    if isinstance(data, list):

        records = data

    elif isinstance(data, dict):

        records = data.get(
            "sources",
            data.get("records"),
        )

    else:

        records = None

    if not isinstance(records, list):

        raise HTTPException(
            status_code=500,
            detail=(
                f"Invalid registry structure: {scope}"
            ),
        )

    if not all(
        isinstance(record, dict)
        for record in records
    ):

        raise HTTPException(
            status_code=500,
            detail=(
                f"Invalid source records in registry: {scope}"
            ),
        )

    return records


def extract_provenance_records(
    data: Any,
) -> list[dict]:

    """
    Support legacy provenance lists and
    versioned provenance objects.
    """

    if isinstance(data, list):

        records = data

    elif isinstance(data, dict):

        records = data.get(
            "records",
            data.get("provenance"),
        )

    else:

        records = None

    if not isinstance(records, list):

        raise HTTPException(
            status_code=500,
            detail="Invalid provenance structure.",
        )

    if not all(
        isinstance(record, dict)
        for record in records
    ):

        raise HTTPException(
            status_code=500,
            detail="Invalid provenance records.",
        )

    return records


def load_registry(
    scope: str,
) -> list[dict]:

    if scope not in REGISTRIES:

        raise HTTPException(
            status_code=400,
            detail="Unsupported registry scope.",
        )

    data = load_json(
        REGISTRIES[scope]
    )

    return extract_registry_records(
        data,
        scope,
    )


def load_provenance() -> list[dict]:

    if not PROVENANCE_FILE.exists():

        return []

    data = load_json(
        PROVENANCE_FILE
    )

    return extract_provenance_records(
        data
    )


def safe_source_id(
    record: dict,
) -> str:

    value = record.get(
        "source_id",
        "",
    )

    return (
        str(value).strip().upper()
        if value is not None
        else ""
    )


def safe_file_name(
    record: dict,
) -> str:

    value = record.get(
        "file_name",
        "",
    )

    return (
        str(value)
        if value is not None
        else ""
    )


# ============================================================
# FILE INTEGRITY
# ============================================================

def resolve_provenance_path(
    record: dict,
) -> Path | None:

    """
    Resolve provenance paths safely.

    Relative paths are resolved against the project root.
    Absolute paths are accepted only if they remain
    inside the project directory.
    """

    raw_path = record.get(
        "file_path"
    )

    if not raw_path:

        return None

    try:

        candidate = Path(
            str(raw_path)
        )

        if not candidate.is_absolute():

            candidate = (
                PROJECT_ROOT / candidate
            )

        resolved = candidate.resolve()

        resolved.relative_to(
            PROJECT_ROOT
        )

        return resolved

    except (
        OSError,
        ValueError,
        RuntimeError,
    ):

        return None


def calculate_sha256(
    file_path: Path,
    chunk_size: int = 1024 * 1024,
) -> str:

    """Calculate SHA-256 incrementally."""

    digest = hashlib.sha256()

    with file_path.open("rb") as file:

        while True:

            chunk = file.read(
                chunk_size
            )

            if not chunk:
                break

            digest.update(chunk)

    return digest.hexdigest()


def source_integrity(
    record: dict,
) -> dict:

    """Verify the current local file against recorded SHA-256."""

    file_path = resolve_provenance_path(
        record
    )

    if file_path is None:

        return {

            "file_exists": False,

            "checksum_verified": False,

            "status": "INVALID_OR_UNAVAILABLE_PATH",

        }

    if not file_path.is_file():

        return {

            "file_exists": False,

            "checksum_verified": False,

            "status": "FILE_NOT_AVAILABLE",

        }

    try:

        actual_hash = calculate_sha256(
            file_path
        )

    except OSError:

        return {

            "file_exists": True,

            "checksum_verified": False,

            "status": "FILE_READ_ERROR",

        }

    expected_hash = record.get(
        "sha256"
    )

    if not isinstance(
        expected_hash,
        str,
    ):

        return {

            "file_exists": True,

            "checksum_verified": False,

            "status": "CHECKSUM_NOT_RECORDED",

            "actual_sha256": actual_hash,

        }

    verified = (
        actual_hash.lower()
        == expected_hash.strip().lower()
    )

    return {

        "file_exists": True,

        "checksum_verified": verified,

        "status": (
            "VERIFIED"
            if verified
            else "CHECKSUM_MISMATCH"
        ),

        "actual_sha256": actual_hash,

    }


# ============================================================
# SOURCE REGISTRY STATISTICS
# ============================================================

def registry_statistics(
    records: list[dict],
) -> dict:

    total = len(records)

    active = sum(
        str(
            record.get(
                "status",
                "active",
            )
        ).lower()
        in {
            "active",
            "available",
            "registered",
        }
        for record in records
    )

    return {

        "total": total,

        "active": active,

        "inactive": total - active,

        "unique_source_ids": len({
            safe_source_id(record)
            for record in records
            if safe_source_id(record)
        }),

    }


def get_registered_source_ids(
    records: list[dict],
) -> set[str]:

    return {
        safe_source_id(record)
        for record in records
        if safe_source_id(record)
    }


# ============================================================
# SOURCE OVERVIEW
# ============================================================

@router.get("/")
def source_overview(
    principal=Depends(
        require_role(
            "viewer",
            "analyst",
            "admin",
        )
    ),
):

    master = load_registry(
        "master"
    )

    india = load_registry(
        "india"
    )

    global_sources = load_registry(
        "global"
    )

    provenance = load_provenance()

    master_ids = get_registered_source_ids(
        master
    )

    india_ids = get_registered_source_ids(
        india
    )

    global_ids = get_registered_source_ids(
        global_sources
    )

    combined_ids = (
        india_ids | global_ids
    )

    consistency = (
        "CONSISTENT"
        if master_ids == combined_ids
        else "REQUIRES_INVESTIGATION"
    )

    return {

        "module": (
            "INFRAWISE Source Management API"
        ),

        "status": "operational",

        "registered_sources": {

            "master": len(master),

            "india": len(india),

            "global": len(global_sources),

        },

        "registry_statistics": {

            "master": registry_statistics(master),

            "india": registry_statistics(india),

            "global": registry_statistics(global_sources),

        },

        "acquired_datasets": len(provenance),

        "source_registry_consistency": consistency,

        "registry_consistency_details": {

            "master_unique_source_ids": len(
                master_ids
            ),

            "regional_unique_source_ids": len(
                combined_ids
            ),

            "missing_from_master": sorted(
                combined_ids - master_ids
            ),

            "missing_from_regional_registries": sorted(
                master_ids - combined_ids
            ),

        },

        "generated_at": utc_timestamp(),

        "notes": [

            (
                "Registration does not mean "
                "a dataset has been acquired."
            ),

            (
                "Acquisition is not triggered "
                "by read-only API endpoints."
            ),

            (
                "Provenance records describe "
                "acquired datasets."
            ),

            (
                "SHA-256 verification checks the current "
                "local file against its recorded hash."
            ),

            (
                "Registry consistency is based on "
                "unique source identifiers."
            ),

        ],

    }


# ============================================================
# REGISTRY CATALOG
# ============================================================

@router.get("/registry")
def registry_catalog(
    scope: str = Query(
        default="master",
        pattern="^(master|india|global)$",
    ),

    limit: int = Query(
        default=100,
        ge=1,
        le=5000,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),

    principal=Depends(
        require_role(
            "viewer",
            "analyst",
            "admin",
        )
    ),
):

    records = load_registry(
        scope
    )

    return {

        "scope": scope,

        "total_sources": len(records),

        "limit": limit,

        "offset": offset,

        "has_more": (
            offset + limit < len(records)
        ),

        "sources": records[
            offset:offset + limit
        ],

    }


# ============================================================
# INDIVIDUAL SOURCE
# ============================================================

@router.get("/registry/{source_id}")
def get_source(
    source_id: str,

    principal=Depends(
        require_role(
            "viewer",
            "analyst",
            "admin",
        )
    ),
):

    records = load_registry(
        "master"
    )

    normalized_id = source_id.strip().upper()

    matches = [

        source

        for source in records

        if safe_source_id(source) == normalized_id

    ]

    if not matches:

        raise HTTPException(
            status_code=404,
            detail=f"Source not found: {source_id}",
        )

    provenance = load_provenance()

    acquisition_records = [

        item

        for item in provenance

        if safe_source_id(item) == normalized_id

    ]

    return {

        "source": matches[0],

        "acquisition_status": (
            "ACQUIRED"
            if acquisition_records
            else "NOT_YET_ACQUIRED"
        ),

        "acquisition_record_count": len(
            acquisition_records
        ),

        "generated_at": utc_timestamp(),

    }


# ============================================================
# PROVENANCE CATALOG
# ============================================================

@router.get("/provenance")
def provenance_catalog(
    limit: int = Query(
        default=100,
        ge=1,
        le=5000,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),

    principal=Depends(
        require_role(
            "analyst",
            "admin",
        )
    ),
):

    records = load_provenance()

    return {

        "total_records": len(records),

        "limit": limit,

        "offset": offset,

        "has_more": (
            offset + limit < len(records)
        ),

        "records": records[
            offset:offset + limit
        ],

    }


# ============================================================
# INDIVIDUAL PROVENANCE
# ============================================================

@router.get("/provenance/{file_name}")
def get_provenance(
    file_name: str,

    principal=Depends(
        require_role(
            "analyst",
            "admin",
        )
    ),
):

    records = load_provenance()

    matches = [

        record

        for record in records

        if safe_file_name(record) == file_name

    ]

    if not matches:

        raise HTTPException(
            status_code=404,
            detail=f"Provenance not found: {file_name}",
        )

    record = matches[0]

    return {

        "record": record,

        "integrity": source_integrity(
            record
        ),

        "generated_at": utc_timestamp(),

    }


# ============================================================
# BULK FILE INTEGRITY
# ============================================================

@router.get("/integrity")
def verify_all_integrity(
    limit: int = Query(
        default=500,
        ge=1,
        le=5000,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),

    principal=Depends(
        require_role(
            "analyst",
            "admin",
        )
    ),
):

    records = load_provenance()

    selected_records = records[
        offset:offset + limit
    ]

    results = []

    for record in selected_records:

        results.append({

            "file_name": record.get(
                "file_name"
            ),

            "source_id": record.get(
                "source_id"
            ),

            **source_integrity(record),

        })

    verified = sum(
        item["status"] == "VERIFIED"
        for item in results
    )

    unavailable = sum(
        item["status"] in {
            "FILE_NOT_AVAILABLE",
            "INVALID_OR_UNAVAILABLE_PATH",
            "FILE_READ_ERROR",
        }
        for item in results
    )

    mismatched = sum(
        item["status"] == "CHECKSUM_MISMATCH"
        for item in results
    )

    return {

        "total_datasets": len(records),

        "checked_datasets": len(results),

        "limit": limit,

        "offset": offset,

        "has_more": (
            offset + limit < len(records)
        ),

        "verified": verified,

        "checksum_mismatches": mismatched,

        "unavailable": unavailable,

        "failed_or_unavailable": (
            len(results) - verified
        ),

        "results": results,

        "generated_at": utc_timestamp(),

    }
