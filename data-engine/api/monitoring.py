
"""
INFRAWISE — System Monitoring and Platform Health API
======================================================

Monitors local project and filesystem health.

Capabilities:
- Platform monitoring overview
- Directory health
- Detailed health checks
- Storage monitoring
- Pipeline module availability
- Environment and disk information

Security:
All endpoints require administrator access.

Limitations:
This module monitors local filesystem state.
It does not claim cloud infrastructure health,
pipeline execution history, or production uptime.
"""

from __future__ import annotations

import os
import shutil
import sys

from datetime import datetime, timezone
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from api.security import require_role


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/monitoring",
    tags=["System Monitoring and Platform Health"],
)


# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"

RAW_DIR = DATA_DIR / "raw"

PROCESSED_DIR = DATA_DIR / "processed"

REPORTS_DIR = DATA_DIR / "reports"


# ============================================================
# MONITORING NOTES
# ============================================================

MONITORING_NOTES = [

    "Monitoring reports local filesystem state.",

    "It does not represent cloud infrastructure health.",

    "Pipeline execution history is not currently tracked.",

    "Disk usage describes the filesystem containing this project.",

]


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return a timezone-aware UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def directory_status(
    path: Path,
) -> dict:

    """
    Return directory existence, file count and total size.

    File inspection errors are reported rather than silently
    treated as zero-sized files.
    """

    if not path.exists():

        return {

            "exists": False,

            "is_directory": False,

            "file_count": 0,

            "size_bytes": 0,

            "inspection_error": None,

        }

    if not path.is_dir():

        return {

            "exists": True,

            "is_directory": False,

            "file_count": 0,

            "size_bytes": 0,

            "inspection_error": (
                "Expected a directory but found another file type."
            ),

        }

    file_count = 0

    size_bytes = 0

    inspection_error = None

    try:

        for item in path.rglob("*"):

            if item.is_file():

                file_count += 1

                try:

                    size_bytes += item.stat().st_size

                except OSError:

                    inspection_error = (
                        "One or more files could not be inspected."
                    )

    except OSError as exc:

        inspection_error = str(exc)

    return {

        "exists": True,

        "is_directory": True,

        "file_count": file_count,

        "size_bytes": size_bytes,

        "inspection_error": inspection_error,

    }


def require_admin():

    """Reusable administrator dependency."""

    return Depends(
        require_role("admin")
    )


# ============================================================
# MONITORING OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="System monitoring overview",
)
def monitoring_overview(
    principal=Depends(require_role("admin")),
):

    """Return the filesystem monitoring overview."""

    directories = {

        "project": PROJECT_ROOT,

        "data": DATA_DIR,

        "raw": RAW_DIR,

        "processed": PROCESSED_DIR,

        "reports": REPORTS_DIR,

    }

    results = {

        name: directory_status(path)

        for name, path in directories.items()

    }

    existing_count = sum(

        item["exists"] and item["is_directory"]

        for item in results.values()

    )

    total_count = len(
        results
    )

    status = (

        "operational"

        if existing_count == total_count

        else "partially_available"

        if existing_count > 0

        else "unavailable"

    )

    return {

        "platform": "INFRAWISE",

        "module": (
            "System Monitoring and Platform Health API"
        ),

        "status": status,

        "directories": results,

        "directory_count": total_count,

        "available_directories": existing_count,

        "timestamp_utc": utc_timestamp(),

        "notes": MONITORING_NOTES,

    }


# ============================================================
# DETAILED HEALTH CHECK
# ============================================================

@router.get(
    "/health",
    summary="Detailed local platform health",
)
def detailed_health(
    principal=Depends(require_role("admin")),
):

    """Check essential project directory availability."""

    checks = {

        "project_root": (
            PROJECT_ROOT.exists()
            and PROJECT_ROOT.is_dir()
        ),

        "data_directory": (
            DATA_DIR.exists()
            and DATA_DIR.is_dir()
        ),

        "raw_directory": (
            RAW_DIR.exists()
            and RAW_DIR.is_dir()
        ),

        "processed_directory": (
            PROCESSED_DIR.exists()
            and PROCESSED_DIR.is_dir()
        ),

        "reports_directory": (
            REPORTS_DIR.exists()
            and REPORTS_DIR.is_dir()
        ),

    }

    passed = sum(
        checks.values()
    )

    total = len(
        checks
    )

    status = (

        "healthy"

        if passed == total

        else "degraded"

    )

    return {

        "platform": "INFRAWISE",

        "status": status,

        "checks": checks,

        "passed_checks": passed,

        "total_checks": total,

        "failed_checks": [

            name

            for name, result in checks.items()

            if not result

        ],

        "timestamp_utc": utc_timestamp(),

        "scope": "LOCAL_FILESYSTEM",

    }


# ============================================================
# STORAGE MONITORING
# ============================================================

@router.get(
    "/storage",
    summary="Monitor project storage",
)
def storage_monitoring(
    principal=Depends(require_role("admin")),
):

    """Return storage usage for project data directories."""

    directories = {

        "raw": RAW_DIR,

        "processed": PROCESSED_DIR,

        "reports": REPORTS_DIR,

    }

    results = {

        name: directory_status(path)

        for name, path in directories.items()

    }

    total_bytes = sum(

        item["size_bytes"]

        for item in results.values()

    )

    total_files = sum(

        item["file_count"]

        for item in results.values()

    )

    return {

        "storage": results,

        "total_files": total_files,

        "total_size_bytes": total_bytes,

        "total_size_mb": round(
            total_bytes / (1024 ** 2),
            3,
        ),

        "total_size_gb": round(
            total_bytes / (1024 ** 3),
            6,
        ),

        "timestamp_utc": utc_timestamp(),

        "notes": [

            "Directory sizes are calculated recursively.",

            (
                "Overlapping directory paths are not included "
                "in the same storage category."
            ),

            (
                "This is project data usage, not total "
                "system storage consumption."
            ),

        ],

    }


# ============================================================
# PIPELINE MONITORING
# ============================================================

@router.get(
    "/pipeline",
    summary="Monitor pipeline module availability",
)
def pipeline_monitoring(
    principal=Depends(require_role("admin")),
):

    """Check pipeline code presence without claiming execution."""

    pipeline_file = (
        PROJECT_ROOT
        / "processing"
        / "pipeline.py"
    )

    exists = pipeline_file.is_file()

    return {

        "pipeline_module_exists": exists,

        "pipeline_module_path": str(
            pipeline_file
        ),

        "pipeline_execution_status": "NOT_TRACKED",

        "last_execution_timestamp": None,

        "execution_history_available": False,

        "scheduler_status": "NOT_TRACKED",

        "notes": [

            "Pipeline code presence is checked.",

            (
                "No execution history or scheduler status "
                "is currently registered."
            ),

            (
                "NOT_TRACKED does not mean the pipeline failed."
            ),

            (
                "Execution monitoring requires a separate "
                "persistent execution-log mechanism."
            ),

        ],

        "timestamp_utc": utc_timestamp(),

    }


# ============================================================
# ENVIRONMENT MONITORING
# ============================================================

@router.get(
    "/environment",
    summary="Monitor runtime environment",
)
def environment_monitoring(
    principal=Depends(require_role("admin")),
):

    """Return Python, operating system and disk information."""

    try:

        disk = shutil.disk_usage(
            PROJECT_ROOT
        )

    except OSError as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to inspect project disk usage: "
                f"{str(exc)}"
            ),
        ) from exc

    used_percent = (

        round(
            (disk.used / disk.total) * 100,
            2,
        )

        if disk.total > 0

        else None

    )

    return {

        "python_version": sys.version.split()[0],

        "platform": sys.platform,

        "project_root": str(PROJECT_ROOT),

        "disk": {

            "total_bytes": disk.total,

            "used_bytes": disk.used,

            "free_bytes": disk.free,

            "used_percent": used_percent,

            "free_percent": (

                round(
                    100 - used_percent,
                    2,
                )

                if used_percent is not None

                else None

            ),

        },

        "timestamp_utc": utc_timestamp(),

        "notes": [

            (
                "Disk figures describe the filesystem "
                "containing the project."
            ),

            (
                "They are not a cloud infrastructure "
                "or production server health check."
            ),

            (
                "Sensitive environment variables and "
                "credentials are not exposed."
            ),

        ],

    }
