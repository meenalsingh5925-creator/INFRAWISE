
"""
INFRAWISE — India Official Data Source Registry

Maintains the registry of official Indian electricity
data providers and their supported data categories.
"""

import json
import logging
import os
import uuid

from dataclasses import dataclass, asdict, field
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse


logger = logging.getLogger("infrawise.india_sources")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

REGISTRY_PATH = DATA_DIR / "source_registry_india.json"

REGISTRY_VERSION = "1.0"

VALID_STATUSES = {
    "REGISTERED",
    "ACTIVE",
    "INACTIVE",
    "UNDER_REVIEW",
    "DEPRECATED",
}

VALID_SCOPES = {
    "National",
    "Regional",
    "State",
    "International",
}


@dataclass
class DataSource:
    source_id: str
    name: str
    organisation: str
    scope: str
    categories: list[str]
    source_url: str
    access_method: str
    status: str
    description: str = ""
    update_frequency: str = "Not specified"
    formats: list[str] = field(default_factory=list)
    notes: str = ""


INDIA_SOURCES = [
    DataSource(
        source_id="IND_CEA",
        name="Central Electricity Authority",
        organisation="Government of India",
        scope="National",
        categories=[
            "generation",
            "installed_capacity",
            "transmission",
            "power_supply",
            "electricity_statistics",
        ],
        source_url="https://cea.nic.in/",
        access_method="Official reports and publications",
        status="REGISTERED",
        description=(
            "National electricity planning, generation, "
            "capacity and statistical publications."
        ),
        update_frequency="Varies by publication",
        formats=["PDF", "XLSX", "CSV"],
    ),
    DataSource(
        source_id="IND_NPP",
        name="National Power Portal",
        organisation="Government of India",
        scope="National",
        categories=[
            "power_generation",
            "power_stations",
            "outage_reports",
            "power_supply",
        ],
        source_url="https://npp.gov.in/",
        access_method="Portal reports and available downloads",
        status="REGISTERED",
        description=(
            "National power sector information and "
            "power station reporting."
        ),
        update_frequency="Varies by dataset",
        formats=["PDF", "XLSX", "CSV"],
    ),
    DataSource(
        source_id="IND_GRID_INDIA",
        name="Grid India",
        organisation="Grid Controller of India Limited",
        scope="National",
        categories=[
            "grid_operations",
            "frequency",
            "demand",
            "load_dispatch",
            "grid_reliability",
        ],
        source_url="https://grid-india.in/",
        access_method="Official reports and publications",
        status="REGISTERED",
        description=(
            "Power system operation, grid frequency, "
            "load dispatch and reliability information."
        ),
        update_frequency="Varies by publication",
        formats=["PDF", "XLSX", "CSV"],
    ),
]


def utc_now() -> str:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def validate_source(source: DataSource) -> None:
    """Validate an individual source definition."""

    if not isinstance(source, DataSource):
        raise TypeError("Registry entries must be DataSource objects.")

    required_strings = {
        "source_id": source.source_id,
        "name": source.name,
        "organisation": source.organisation,
        "access_method": source.access_method,
    }

    for field_name, value in required_strings.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Source {field_name} cannot be empty."
            )

    if source.scope not in VALID_SCOPES:
        raise ValueError(
            f"{source.source_id}: unsupported scope."
        )

    if source.status not in VALID_STATUSES:
        raise ValueError(
            f"{source.source_id}: unsupported status."
        )

    parsed_url = urlparse(source.source_url)

    if (
        parsed_url.scheme != "https"
        or not parsed_url.hostname
    ):
        raise ValueError(
            f"{source.source_id}: source URL must use HTTPS."
        )

    if not isinstance(source.categories, list) or not source.categories:
        raise ValueError(
            f"{source.source_id}: categories must be a non-empty list."
        )

    if not all(
        isinstance(category, str) and category.strip()
        for category in source.categories
    ):
        raise ValueError(
            f"{source.source_id}: invalid category."
        )

    if not isinstance(source.formats, list):
        raise ValueError(
            f"{source.source_id}: formats must be a list."
        )


def validate_registry(sources: list | None = None) -> list:
    """Validate the complete India source registry."""

    sources = INDIA_SOURCES if sources is None else sources

    if not isinstance(sources, list):
        raise ValueError("India source registry must be a list.")

    source_ids = []

    for source in sources:
        validate_source(source)
        source_ids.append(source.source_id.strip())

    if len(source_ids) != len(set(source_ids)):
        raise ValueError("Duplicate India source IDs detected.")

    return sources


def get_sources() -> list[dict]:
    """Return all registered India sources as dictionaries."""

    validate_registry()

    return [
        asdict(source)
        for source in INDIA_SOURCES
    ]


def get_source(source_id: str) -> dict | None:
    """Retrieve one source by its source ID."""

    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError("A valid source ID is required.")

    target = source_id.strip()

    for source in INDIA_SOURCES:
        if source.source_id == target:
            return asdict(source)

    return None


def filter_sources(
    category: str | None = None,
    status: str | None = None,
    scope: str | None = None,
) -> list[dict]:
    """Filter sources by category, status or geographic scope."""

    results = get_sources()

    if category:
        category = category.strip().lower()

        results = [
            source
            for source in results
            if category in [
                item.lower()
                for item in source["categories"]
            ]
        ]

    if status:
        status = status.strip().upper()

        if status not in VALID_STATUSES:
            raise ValueError("Unsupported source status.")

        results = [
            source
            for source in results
            if source["status"] == status
        ]

    if scope:
        scope = scope.strip().lower()

        results = [
            source
            for source in results
            if source["scope"].lower() == scope
        ]

    return results


def update_source_status(
    source_id: str,
    status: str,
    notes: str | None = None,
) -> dict:
    """Update a registered source's operational status."""

    if status not in VALID_STATUSES:
        raise ValueError("Unsupported source status.")

    for source in INDIA_SOURCES:
        if source.source_id == source_id:
            source.status = status

            if notes is not None:
                source.notes = notes

            return asdict(source)

    raise KeyError(
        f"India source not found: {source_id}"
    )


def get_registry_statistics() -> dict:
    """Return source registry summary statistics."""

    sources = get_sources()

    category_counts = {}
    status_counts = {}

    for source in sources:
        for category in source["categories"]:
            category_counts[category] = (
                category_counts.get(category, 0) + 1
            )

        status = source["status"]

        status_counts[status] = (
            status_counts.get(status, 0) + 1
        )

    return {
        "registry_version": REGISTRY_VERSION,
        "total_sources": len(sources),
        "national_sources": sum(
            1 for source in sources
            if source["scope"] == "National"
        ),
        "category_distribution": category_counts,
        "status_distribution": status_counts,
    }


def export_registry() -> Path:
    """Atomically export the India source registry."""

    validate_registry()

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    records = get_sources()

    payload = {
        "registry_version": REGISTRY_VERSION,
        "scope": "INDIA",
        "generated_at": utc_now(),
        "statistics": get_registry_statistics(),
        "sources": records,
    }

    temporary_path = REGISTRY_PATH.with_name(
        f"{REGISTRY_PATH.name}.{uuid.uuid4().hex}.tmp"
    )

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

        temporary_path.replace(REGISTRY_PATH)

    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    logger.info(
        "Exported %s India data sources.",
        len(records),
    )

    print(
        f"Exported {len(records)} sources to {REGISTRY_PATH}"
    )

    return REGISTRY_PATH


if __name__ == "__main__":
    validate_registry()

    output = export_registry()
    statistics = get_registry_statistics()

    print("\nINFRAWISE INDIA SOURCE REGISTRY")
    print("=" * 45)

    for source in INDIA_SOURCES:
        print(
            f"{source.source_id} | "
            f"{source.name} | "
            f"{source.status}"
        )

    print("\nTotal sources:", statistics["total_sources"])
    print("Categories:", statistics["category_distribution"])
    print("Saved to:", output)
