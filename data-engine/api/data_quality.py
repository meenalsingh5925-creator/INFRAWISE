
"""
INFRAWISE — Data Quality, Provenance and Audit API
==================================================

Provides controlled access to:
- Data quality reports
- CSV validation registers
- Source provenance
- Master data inventory
- Metric compatibility audits
- Dataset metadata

Access is controlled through role-based authorization.
"""

from __future__ import annotations

import json

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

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
    prefix="/api/data-quality",
    tags=["Data Quality, Provenance and Audit"],
)


# ============================================================
# PATHS AND CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"

DEFAULT_LIMIT = 100

MAX_LIMIT = 5000


# ============================================================
# REGISTERED JSON REPORTS
# ============================================================

JSON_REPORTS = {

    "global_carbon_quality": (
        "processed/global/carbon_intensity/"
        "global_carbon_quality_report.json"
    ),

    "global_ember_quality": (
        "processed/global/ember_analytics/"
        "ember_data_quality_report.json"
    ),

    "india_demand_supply_quality": (
        "processed/india/demand_supply/"
        "demand_supply_quality_report.json"
    ),

    "india_demand_supply_audit": (
        "processed/india/demand_supply/"
        "demand_supply_data_audit.json"
    ),

    "india_supply_anomaly_audit": (
        "processed/india/demand_supply/"
        "india_supply_anomaly_audit.json"
    ),

    "india_generation_quality": (
        "processed/india/generation_quality_report.json"
    ),

    "india_integration_audit": (
        "processed/india/integration/"
        "india_integration_audit.json"
    ),

}


# ============================================================
# REGISTERED CSV REPORTS
# ============================================================

CSV_REPORTS = {

    "india_data_quality_anomalies": (
        "processed/india/anomaly_detection/"
        "india_data_quality_anomalies.csv"
    ),

    "india_risk_data_quality": (
        "processed/india/risk_engine/"
        "india_risk_data_quality_register.csv"
    ),

    "india_metric_compatibility": (
        "processed/india/generation_demand_integration/"
        "india_metric_compatibility_audit.csv"
    ),

}


# ============================================================
# SHARED HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return the current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def resolve_data_path(
    relative_path: str,
) -> Path:
    """Resolve a registered file inside the project data directory."""

    root = DATA_DIR.resolve()

    path = (
        DATA_DIR / relative_path
    ).resolve()

    try:

        path.relative_to(root)

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail="Invalid data file path.",
        ) from exc

    return path


def read_json_file(
    relative_path: str,
):
    """Read a JSON file with structured error handling."""

    path = resolve_data_path(
        relative_path
    )

    if not path.exists():

        raise HTTPException(
            status_code=404,
            detail=f"Report file not found: {relative_path}",
        )

    if not path.is_file():

        raise HTTPException(
            status_code=400,
            detail="Requested report path is not a file.",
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
            detail="Invalid JSON report format.",
        ) from exc

    except OSError as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Unable to read JSON report: {str(exc)}",
        ) from exc


def read_csv_file(
    relative_path: str,
) -> pd.DataFrame:
    """Read a CSV report with structured error handling."""

    path = resolve_data_path(
        relative_path
    )

    if not path.exists():

        raise HTTPException(
            status_code=404,
            detail=f"CSV report file not found: {relative_path}",
        )

    if not path.is_file():

        raise HTTPException(
            status_code=400,
            detail="Requested CSV path is not a file.",
        )

    try:

        return pd.read_csv(
            path,
            low_memory=False,
        )

    except pd.errors.EmptyDataError as exc:

        raise HTTPException(
            status_code=422,
            detail="CSV report contains no readable columns.",
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Unable to read CSV report: {str(exc)}",
        ) from exc


def extract_records(
    payload,
    preferred_keys: tuple[str, ...] = (),
) -> list:
    """
    Support legacy list-based and versioned JSON structures.

    Examples:
    - [...]
    - {"records": [...]}
    - {"datasets": [...]}
    - {"sources": [...]}
    """

    if isinstance(payload, list):

        return payload

    if isinstance(payload, dict):

        for key in preferred_keys:

            value = payload.get(key)

            if isinstance(value, list):

                return value

        return []

    return []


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


def get_dataframe_metadata(
    dataframe: pd.DataFrame,
) -> list:
    """Return metadata for every DataFrame column."""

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


def report_availability(
    report_name: str,
    relative_path: str,
    report_format: str,
) -> dict:
    """Return report availability and file metadata."""

    path = resolve_data_path(
        relative_path
    )

    return {

        "name": report_name,

        "path": relative_path,

        "format": report_format,

        "available": path.is_file(),

        "size_bytes": (
            path.stat().st_size
            if path.is_file()
            else None
        ),

    }


# ============================================================
# OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="Data quality API overview",
)
def quality_overview(
    principal=Depends(
        require_role(
            "viewer",
            "analyst",
            "admin",
        )
    ),
):
    """Return quality report, inventory and provenance status."""

    json_status = [

        report_availability(
            name,
            relative_path,
            "json",
        )

        for name, relative_path in JSON_REPORTS.items()

    ]

    csv_status = [

        report_availability(
            name,
            relative_path,
            "csv",
        )

        for name, relative_path in CSV_REPORTS.items()

    ]

    provenance_path = DATA_DIR / "data_provenance.json"

    inventory_path = DATA_DIR / "data_inventory.json"

    provenance_available = provenance_path.is_file()

    inventory_available = inventory_path.is_file()

    provenance_records = None

    inventory_records = None

    if provenance_available:

        payload = read_json_file(
            "data_provenance.json"
        )

        provenance_records = extract_records(
            payload,
            (
                "records",
                "provenance",
                "entries",
            ),
        )

    if inventory_available:

        payload = read_json_file(
            "data_inventory.json"
        )

        inventory_records = extract_records(
            payload,
            (
                "records",
                "inventory",
                "datasets",
            ),
        )

    json_available = sum(
        item["available"]
        for item in json_status
    )

    csv_available = sum(
        item["available"]
        for item in csv_status
    )

    return {

        "module": (
            "INFRAWISE Data Quality and Provenance API"
        ),

        "status": "operational",

        "json_reports": {

            "registered": len(
                JSON_REPORTS
            ),

            "available": int(
                json_available
            ),

            "datasets": json_status,

        },

        "csv_reports": {

            "registered": len(
                CSV_REPORTS
            ),

            "available": int(
                csv_available
            ),

            "datasets": csv_status,

        },

        "provenance": {

            "available": provenance_available,

            "records": (
                len(provenance_records)
                if provenance_records is not None
                else None
            ),

        },

        "inventory": {

            "available": inventory_available,

            "records": (
                len(inventory_records)
                if inventory_records is not None
                else None
            ),

            "status": (

                "UNAVAILABLE"
                if not inventory_available

                else "EMPTY"
                if not inventory_records

                else "AVAILABLE"

            ),

        },

        "methodological_notes": [

            "Quality reports expose precomputed validation results.",

            "Provenance records expose source metadata and file hashes.",

            "An audit report does not automatically establish metric compatibility.",

            "Missing values are not assumed to be zero.",

            "Generation and demand metrics require compatible units and reporting periods.",

            "The inventory status reflects the registered inventory file, not other dataset catalogs.",

        ],

        "generated_at": utc_timestamp(),

    }


# ============================================================
# QUALITY REPORT CATALOG
# ============================================================

@router.get(
    "/catalog",
    summary="List registered quality reports",
)
def quality_catalog(
    principal=Depends(
        require_role(
            "viewer",
            "analyst",
            "admin",
        )
    ),
):
    """Return JSON and CSV quality report catalog."""

    json_reports = [

        report_availability(
            name,
            path,
            "json",
        )

        for name, path in JSON_REPORTS.items()

    ]

    csv_reports = [

        report_availability(
            name,
            path,
            "csv",
        )

        for name, path in CSV_REPORTS.items()

    ]

    return {

        "json_reports": json_reports,

        "csv_reports": csv_reports,

        "total_registered": (
            len(JSON_REPORTS)
            + len(CSV_REPORTS)
        ),

        "total_available": (

            sum(
                item["available"]
                for item in json_reports
            )

            +

            sum(
                item["available"]
                for item in csv_reports
            )

        ),

        "generated_at": utc_timestamp(),

    }


# ============================================================
# SOURCE PROVENANCE
# ============================================================

@router.get(
    "/provenance",
    summary="Retrieve source provenance records",
)
def get_provenance(
    principal=Depends(
        require_role(
            "analyst",
            "admin",
        )
    ),
):
    """Return source provenance records."""

    payload = read_json_file(
        "data_provenance.json"
    )

    records = extract_records(
        payload,
        (
            "records",
            "provenance",
            "entries",
        ),
    )

    if not isinstance(records, list):

        raise HTTPException(
            status_code=500,
            detail="Unexpected provenance data structure.",
        )

    return {

        "dataset": "INFRAWISE Source Provenance",

        "total_records": len(records),

        "records": records,

        "fields_exposed": [

            "file_name",

            "file_path",

            "source_id",

            "source_name",

            "source_url",

            "data_scope",

            "acquisition_method",

            "file_size_bytes",

            "sha256",

            "collection_date",

        ],

        "generated_at": utc_timestamp(),

    }


# ============================================================
# MASTER DATA INVENTORY
# ============================================================

@router.get(
    "/inventory",
    summary="Retrieve master data inventory",
)
def get_inventory(
    principal=Depends(
        require_role(
            "analyst",
            "admin",
        )
    ),
):
    """Return master inventory records."""

    payload = read_json_file(
        "data_inventory.json"
    )

    records = extract_records(
        payload,
        (
            "records",
            "inventory",
            "datasets",
        ),
    )

    return {

        "dataset": "INFRAWISE Data Inventory",

        "total_records": len(records),

        "status": (
            "EMPTY"
            if not records
            else "AVAILABLE"
        ),

        "records": records,

        "note": (
            "This endpoint exposes the master inventory file. "
            "It does not substitute other dataset catalogs."
        ),

        "generated_at": utc_timestamp(),

    }


# ============================================================
# INDIVIDUAL JSON QUALITY REPORTS
# ============================================================

@router.get(
    "/reports/{report_name}",
    summary="Retrieve an individual quality report",
)
def get_quality_report(
    report_name: str,

    principal=Depends(
        require_role(
            "viewer",
            "analyst",
            "admin",
        )
    ),
):
    """Return a registered JSON quality report."""

    if report_name not in JSON_REPORTS:

        raise HTTPException(
            status_code=404,
            detail=f"Unknown quality report: {report_name}",
        )

    report = read_json_file(
        JSON_REPORTS[report_name]
    )

    return {

        "report_name": report_name,

        "report": report,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# CSV QUALITY TABLES
# ============================================================

@router.get(
    "/tables/{dataset_name}",
    summary="Retrieve a quality audit table",
)
def get_quality_table(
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

    principal=Depends(
        require_role(
            "viewer",
            "analyst",
            "admin",
        )
    ),
):
    """Return paginated records from a registered CSV report."""

    if dataset_name not in CSV_REPORTS:

        raise HTTPException(
            status_code=404,
            detail=f"Unknown quality table: {dataset_name}",
        )

    dataframe = read_csv_file(
        CSV_REPORTS[dataset_name]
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

        "dataset_id": CSV_REPORTS[dataset_name],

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
# CSV TABLE METADATA
# ============================================================

@router.get(
    "/tables/{dataset_name}/metadata",
    summary="Retrieve quality table metadata",
)
def get_quality_table_metadata(
    dataset_name: str,

    principal=Depends(
        require_role(
            "viewer",
            "analyst",
            "admin",
        )
    ),
):
    """Return metadata for a registered CSV quality report."""

    if dataset_name not in CSV_REPORTS:

        raise HTTPException(
            status_code=404,
            detail=f"Unknown quality table: {dataset_name}",
        )

    dataframe = read_csv_file(
        CSV_REPORTS[dataset_name]
    )

    return {

        "dataset": dataset_name,

        "dataset_id": CSV_REPORTS[dataset_name],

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

        "column_metadata": get_dataframe_metadata(
            dataframe
        ),

        "generated_at": utc_timestamp(),

    }
