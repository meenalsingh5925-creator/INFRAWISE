
"""
INFRAWISE — India Official Data Catalog

Central catalog of Indian electricity datasets targeted
for acquisition from official data providers.

Tracks:
- Dataset identity and ownership.
- Source URLs and acquisition targets.
- Reporting frequency and priority.
- Expected variables.
- Acquisition status.
- Catalog validation and export.
"""

import json
import logging
import os
import uuid

from copy import deepcopy
from pathlib import Path
from threading import RLock
from datetime import datetime, timezone


logger = logging.getLogger("infrawise.india_catalog")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

CATALOG_PATH = DATA_DIR / "india_data_catalog.json"

CATALOG_VERSION = "1.0"

_VALID_FREQUENCIES = {
    "DAILY",
    "WEEKLY",
    "MONTHLY",
    "QUARTERLY",
    "ANNUAL",
    "IRREGULAR",
}

_VALID_PRIORITIES = {
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "LOW",
}

_VALID_STATUSES = {
    "PENDING_DOWNLOAD",
    "AVAILABLE",
    "DOWNLOADED",
    "PROCESSING",
    "PROCESSED",
    "FAILED",
    "ARCHIVED",
}

_CATALOG_LOCK = RLock()


CATALOG = [
    {
        "dataset_id": "IND_CEA_GENERATION",
        "dataset_name": "Station-wise Power Generation",
        "organisation": "Central Electricity Authority",
        "source_id": "IND_CEA",
        "source_url": "https://data.gov.in/catalog/power-generation",
        "scope": "INDIA",
        "frequency": "MONTHLY",
        "priority": "HIGH",
        "target_file": "india_station_wise_power_generation.csv",
        "status": "PENDING_DOWNLOAD",
        "target_variables": [
            "station",
            "state",
            "fuel",
            "installed_capacity",
            "programmed_generation",
            "actual_generation",
        ],
    },
    {
        "dataset_id": "IND_CEA_DAILY_GENERATION",
        "dataset_name": "Daily Generation Reports",
        "organisation": "Central Electricity Authority",
        "source_id": "IND_CEA",
        "source_url": "https://cea.nic.in/reports/external/daily-generation",
        "scope": "INDIA",
        "frequency": "DAILY",
        "priority": "HIGH",
        "target_file": "india_daily_generation.xlsx",
        "status": "PENDING_DOWNLOAD",
        "target_variables": [
            "region",
            "state",
            "station",
            "generation",
            "fuel_type",
        ],
    },
    {
        "dataset_id": "IND_CEA_ANNUAL_STATISTICS",
        "dataset_name": "All India Electricity Statistics",
        "organisation": "Central Electricity Authority",
        "source_id": "IND_CEA",
        "source_url": (
            "https://cea.nic.in/reports/dashboardView"
            "?headingId=107&lang=en&subHeadingId=1001"
            "&subSubHeadingId=10084&title=General+Review"
        ),
        "scope": "INDIA",
        "frequency": "ANNUAL",
        "priority": "HIGH",
        "target_file": "india_annual_electricity_statistics.xlsx",
        "status": "PENDING_DOWNLOAD",
        "target_variables": [
            "generation",
            "consumption",
            "installed_capacity",
            "electricity_sales",
        ],
    },
]


def _utc_now() -> str:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def validate_catalog(catalog: list) -> list:
    """Validate catalog structure and dataset definitions."""

    if not isinstance(catalog, list):
        raise ValueError("India catalog must be a list.")

    dataset_ids = []

    for index, dataset in enumerate(catalog, start=1):
        if not isinstance(dataset, dict):
            raise ValueError(
                f"Catalog entry {index} must be a dictionary."
            )

        required_fields = [
            "dataset_id",
            "dataset_name",
            "organisation",
            "source_id",
            "source_url",
            "scope",
            "frequency",
            "priority",
            "target_file",
            "status",
            "target_variables",
        ]

        missing = [
            field
            for field in required_fields
            if field not in dataset
        ]

        if missing:
            raise ValueError(
                f"Dataset entry {index} is missing fields: {missing}"
            )

        dataset_id = dataset["dataset_id"]

        if not isinstance(dataset_id, str) or not dataset_id.strip():
            raise ValueError(
                f"Invalid dataset ID at entry {index}."
            )

        dataset_ids.append(dataset_id.strip())

        if dataset["scope"] != "INDIA":
            raise ValueError(
                f"{dataset_id}: scope must be INDIA."
            )

        if dataset["frequency"] not in _VALID_FREQUENCIES:
            raise ValueError(
                f"{dataset_id}: unsupported frequency."
            )

        if dataset["priority"] not in _VALID_PRIORITIES:
            raise ValueError(
                f"{dataset_id}: unsupported priority."
            )

        if dataset["status"] not in _VALID_STATUSES:
            raise ValueError(
                f"{dataset_id}: unsupported status."
            )

        if not isinstance(dataset["target_variables"], list):
            raise ValueError(
                f"{dataset_id}: target_variables must be a list."
            )

        if not dataset["target_variables"]:
            raise ValueError(
                f"{dataset_id}: target_variables cannot be empty."
            )

        if not isinstance(dataset["source_url"], str):
            raise ValueError(
                f"{dataset_id}: source URL must be a string."
            )

        if not dataset["source_url"].startswith("https://"):
            raise ValueError(
                f"{dataset_id}: source URL must use HTTPS."
            )

        target_file = dataset["target_file"]

        if (
            not isinstance(target_file, str)
            or not target_file
            or Path(target_file).name != target_file
            or target_file in {".", ".."}
        ):
            raise ValueError(
                f"{dataset_id}: invalid target filename."
            )

    if len(dataset_ids) != len(set(dataset_ids)):
        raise ValueError("Duplicate dataset IDs detected.")

    return catalog


def get_catalog() -> list:
    """Return a defensive copy of the catalog."""

    validate_catalog(CATALOG)

    return deepcopy(CATALOG)


def get_dataset(dataset_id: str) -> dict | None:
    """Find a dataset by its unique identifier."""

    if not isinstance(dataset_id, str) or not dataset_id.strip():
        raise ValueError("A valid dataset ID is required.")

    target = dataset_id.strip()

    for dataset in CATALOG:
        if dataset["dataset_id"] == target:
            return deepcopy(dataset)

    return None


def filter_catalog(
    frequency: str | None = None,
    priority: str | None = None,
    status: str | None = None,
) -> list:
    """Filter datasets by frequency, priority or status."""

    results = get_catalog()

    if frequency:
        frequency = frequency.strip().upper()

        if frequency not in _VALID_FREQUENCIES:
            raise ValueError("Unsupported reporting frequency.")

        results = [
            item for item in results
            if item["frequency"] == frequency
        ]

    if priority:
        priority = priority.strip().upper()

        if priority not in _VALID_PRIORITIES:
            raise ValueError("Unsupported priority.")

        results = [
            item for item in results
            if item["priority"] == priority
        ]

    if status:
        status = status.strip().upper()

        if status not in _VALID_STATUSES:
            raise ValueError("Unsupported acquisition status.")

        results = [
            item for item in results
            if item["status"] == status
        ]

    return results


def update_dataset_status(
    dataset_id: str,
    status: str,
    file_path: str | None = None,
) -> dict:
    """Update acquisition status for a catalog dataset."""

    if status not in _VALID_STATUSES:
        raise ValueError("Unsupported acquisition status.")

    for dataset in CATALOG:
        if dataset["dataset_id"] == dataset_id:
            dataset["status"] = status

            if file_path is not None:
                dataset["acquired_file"] = str(
                    Path(file_path).expanduser().resolve()
                )

            dataset["last_updated"] = _utc_now()

            return deepcopy(dataset)

    raise KeyError(
        f"Dataset not found in India catalog: {dataset_id}"
    )


def get_catalog_statistics() -> dict:
    """Generate summary statistics for the India catalog."""

    catalog = get_catalog()

    frequency_counts = {}
    priority_counts = {}
    status_counts = {}

    for dataset in catalog:
        frequency = dataset["frequency"]
        priority = dataset["priority"]
        status = dataset["status"]

        frequency_counts[frequency] = (
            frequency_counts.get(frequency, 0) + 1
        )

        priority_counts[priority] = (
            priority_counts.get(priority, 0) + 1
        )

        status_counts[status] = (
            status_counts.get(status, 0) + 1
        )

    return {
        "catalog_version": CATALOG_VERSION,
        "total_datasets": len(catalog),
        "frequency_distribution": frequency_counts,
        "priority_distribution": priority_counts,
        "status_distribution": status_counts,
        "pending_downloads": status_counts.get(
            "PENDING_DOWNLOAD", 0
        ),
    }


def export_catalog() -> Path:
    """Atomically export the India dataset catalog."""

    validate_catalog(CATALOG)

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    payload = {
        "catalog_version": CATALOG_VERSION,
        "scope": "INDIA",
        "generated_at": _utc_now(),
        "statistics": get_catalog_statistics(),
        "datasets": get_catalog(),
    }

    temporary_path = CATALOG_PATH.with_name(
        f"{CATALOG_PATH.name}.{uuid.uuid4().hex}.tmp"
    )

    with _CATALOG_LOCK:
        try:
            with temporary_path.open(
                "w",
                encoding="utf-8",
            ) as file:
                json.dump(
                    payload,
                    file,
                    indent=4,
                    ensure_ascii=False,
                )

                file.write("\n")
                file.flush()
                os.fsync(file.fileno())

            temporary_path.replace(CATALOG_PATH)

        finally:
            if temporary_path.exists():
                temporary_path.unlink()

    logger.info(
        "India catalog exported with %s datasets.",
        len(CATALOG),
    )

    print(f"Catalog saved: {CATALOG_PATH}")
    print(f"Registered datasets: {len(CATALOG)}")

    for dataset in CATALOG:
        print(
            f"{dataset['dataset_id']} | "
            f"{dataset['frequency']} | "
            f"{dataset['priority']} | "
            f"{dataset['status']}"
        )

    return CATALOG_PATH


if __name__ == "__main__":
    validate_catalog(CATALOG)

    output = export_catalog()
    statistics = get_catalog_statistics()

    print("\nINDIA CATALOG STATISTICS")
    print("-" * 40)
    print("Total datasets:", statistics["total_datasets"])
    print("Pending downloads:", statistics["pending_downloads"])
    print("Frequency distribution:", statistics["frequency_distribution"])
    print("Priority distribution:", statistics["priority_distribution"])

    print("\nINDIA DATA CATALOG READY")
    print("Output:", output)
