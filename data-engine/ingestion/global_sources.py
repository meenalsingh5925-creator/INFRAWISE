
"""
INFRAWISE — Global Electricity Data Source Registry

Maintains the registry of international electricity and
energy data providers.
"""

import json
import logging
import os
import uuid

from dataclasses import dataclass, asdict, field
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse


logger = logging.getLogger("infrawise.global_sources")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

REGISTRY_PATH = DATA_DIR / "source_registry_global.json"

REGISTRY_VERSION = "1.0"

VALID_STATUSES = {
    "REGISTERED",
    "ACTIVE",
    "INACTIVE",
    "UNDER_REVIEW",
    "DEPRECATED",
}


@dataclass
class GlobalDataSource:
    source_id: str
    name: str
    organisation: str
    coverage: str
    categories: list[str]
    source_url: str
    access_method: str
    status: str
    description: str = ""
    update_frequency: str = "Not specified"
    formats: list[str] = field(default_factory=list)
    notes: str = ""


GLOBAL_SOURCES = [
    GlobalDataSource(
        source_id="GLOBAL_EMBER",
        name="Ember Global Electricity Data",
        organisation="Ember",
        coverage="Global",
        categories=[
            "electricity_generation",
            "electricity_demand",
            "installed_capacity",
            "renewable_energy",
            "electricity_emissions",
        ],
        source_url="https://ember-energy.org/data/",
        access_method="Downloadable datasets",
        status="REGISTERED",
        description=(
            "Global electricity generation, demand, capacity "
            "and emissions datasets."
        ),
        update_frequency="Varies by dataset",
        formats=["CSV", "XLSX"],
    ),
    GlobalDataSource(
        source_id="GLOBAL_IEA",
        name="International Energy Agency",
        organisation="IEA",
        coverage="Global",
        categories=[
            "energy_statistics",
            "electricity_generation",
            "electricity_consumption",
            "energy_balances",
        ],
        source_url="https://www.iea.org/data-and-statistics",
        access_method="Data portal and publications",
        status="REGISTERED",
        description=(
            "International energy statistics, electricity "
            "balances and analytical publications."
        ),
        update_frequency="Varies by product",
        formats=["CSV", "XLSX", "PDF"],
        notes="Access conditions may vary by dataset.",
    ),
    GlobalDataSource(
        source_id="GLOBAL_WB",
        name="World Bank Open Data",
        organisation="World Bank",
        coverage="Global",
        categories=[
            "electricity_access",
            "electricity_consumption",
            "renewable_energy",
            "energy_indicators",
        ],
        source_url="https://data.worldbank.org/",
        access_method="Open data and API",
        status="REGISTERED",
        description=(
            "Country-level development and energy indicators, "
            "including electricity access and renewable energy."
        ),
        update_frequency="Varies by indicator",
        formats=["JSON", "CSV", "XML"],
    ),
]


def utc_now() -> str:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def validate_source(source: GlobalDataSource) -> None:
    """Validate an individual global source."""

    if not isinstance(source, GlobalDataSource):
        raise TypeError(
            "Registry entries must be GlobalDataSource objects."
        )

    required_fields = {
        "source_id": source.source_id,
        "name": source.name,
        "organisation": source.organisation,
        "coverage": source.coverage,
        "access_method": source.access_method,
    }

    for field_name, value in required_fields.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Source {field_name} cannot be empty."
            )

    parsed_url = urlparse(source.source_url)

    if (
        parsed_url.scheme != "https"
        or not parsed_url.hostname
    ):
        raise ValueError(
            f"{source.source_id}: source URL must use HTTPS."
        )

    if source.coverage.strip().lower() != "global":
        raise ValueError(
            f"{source.source_id}: coverage must be Global."
        )

    if source.status not in VALID_STATUSES:
        raise ValueError(
            f"{source.source_id}: unsupported status."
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


def validate_registry(
    sources: list | None = None,
) -> list:
    """Validate the complete global source registry."""

    sources = GLOBAL_SOURCES if sources is None else sources

    if not isinstance(sources, list):
        raise ValueError("Global source registry must be a list.")

    source_ids = []

    for source in sources:
        validate_source(source)
        source_ids.append(source.source_id.strip())

    if len(source_ids) != len(set(source_ids)):
        raise ValueError("Duplicate global source IDs detected.")

    return sources


def get_sources() -> list[dict]:
    """Return all global sources as dictionaries."""

    validate_registry()

    return [
        asdict(source)
        for source in GLOBAL_SOURCES
    ]


def get_source(source_id: str) -> dict | None:
    """Retrieve one global source by source ID."""

    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError("A valid source ID is required.")

    target = source_id.strip()

    for source in GLOBAL_SOURCES:
        if source.source_id == target:
            return asdict(source)

    return None


def filter_sources(
    category: str | None = None,
    status: str | None = None,
) -> list[dict]:
    """Filter global sources by category or status."""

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

    return results


def update_source_status(
    source_id: str,
    status: str,
    notes: str | None = None,
) -> dict:
    """Update a global source's operational status."""

    if status not in VALID_STATUSES:
        raise ValueError("Unsupported source status.")

    for source in GLOBAL_SOURCES:
        if source.source_id == source_id:
            source.status = status

            if notes is not None:
                source.notes = notes

            return asdict(source)

    raise KeyError(
        f"Global source not found: {source_id}"
    )


def get_registry_statistics() -> dict:
    """Return summary statistics for the global registry."""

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
        "global_sources": len(sources),
        "category_distribution": category_counts,
        "status_distribution": status_counts,
    }


def export_registry() -> Path:
    """Atomically export the global source registry."""

    validate_registry()

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    records = get_sources()

    payload = {
        "registry_version": REGISTRY_VERSION,
        "scope": "GLOBAL",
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
        "Exported %s global data sources.",
        len(records),
    )

    print(
        f"Exported {len(records)} global sources to {REGISTRY_PATH}"
    )

    return REGISTRY_PATH


if __name__ == "__main__":
    validate_registry()

    output = export_registry()
    statistics = get_registry_statistics()

    print("\nINFRAWISE GLOBAL SOURCE REGISTRY")
    print("=" * 45)

    for source in GLOBAL_SOURCES:
        print(
            f"{source.source_id} | "
            f"{source.name} | "
            f"{source.status}"
        )

    print("\nTotal global sources:", statistics["total_sources"])
    print("Categories:", statistics["category_distribution"])
    print("Saved to:", output)
