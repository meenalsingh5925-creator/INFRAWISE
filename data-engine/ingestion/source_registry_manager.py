
"""
INFRAWISE — Master Source Registry Manager

Central registry management for India and global
electricity and energy data sources.

Features:
- Legacy and versioned registry compatibility.
- Registry loading and validation.
- India/global source integration.
- Duplicate source detection.
- Source lookup and filtering.
- Atomic registry persistence.
- Registry statistics.
"""

import json
import logging
import os
import uuid

from pathlib import Path
from threading import RLock
from typing import Any

from config.settings import (
    INDIA_SOURCE_REGISTRY,
    GLOBAL_SOURCE_REGISTRY,
    DATA_DIR,
)


logger = logging.getLogger("infrawise.source_registry")

MASTER_REGISTRY_PATH = DATA_DIR / "master_source_registry.json"

_REGISTRY_LOCK = RLock()


def _validate_source(source: Any, index: int) -> dict:
    """Validate an individual source registry entry."""

    if not isinstance(source, dict):
        raise ValueError(
            f"Source entry {index} must be a dictionary."
        )

    source_id = source.get("source_id")

    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError(
            f"Source entry {index} is missing a valid source_id."
        )

    return source


def validate_registry(sources: list) -> list:
    """Validate registry structure and unique source identifiers."""

    if not isinstance(sources, list):
        raise ValueError("Registry must contain a list.")

    source_ids = []

    for index, source in enumerate(sources, start=1):
        validated = _validate_source(source, index)
        source_ids.append(validated["source_id"].strip())

    if len(source_ids) != len(set(source_ids)):
        duplicates = sorted({
            source_id
            for source_id in source_ids
            if source_ids.count(source_id) > 1
        })

        raise ValueError(
            f"Duplicate source IDs found: {duplicates}"
        )

    return sources


def _extract_registry_records(data: Any, path: Path) -> list:
    """
    Support both legacy list exports and versioned
    dictionary exports.
    """

    if isinstance(data, list):
        records = data

    elif isinstance(data, dict):
        records = data.get("sources")

        if records is None:
            raise ValueError(
                f"Registry object in {path.name} "
                "does not contain a 'sources' list."
            )

        if not isinstance(records, list):
            raise ValueError(
                f"'sources' in {path.name} must be a list."
            )

    else:
        raise ValueError(
            f"Unsupported registry structure in {path.name}."
        )

    return records


def load_registry(path: Path) -> list:
    """Load and validate a legacy or versioned registry."""

    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(
            f"Registry not found: {path}\n"
            "Run the corresponding source registry module first."
        )

    if not path.is_file():
        raise ValueError(
            f"Registry path is not a file: {path}"
        )

    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in registry: {path.name}"
        ) from exc

    records = _extract_registry_records(data, path)

    return validate_registry(records)


def build_master_registry() -> list:
    """Combine India and global source registries."""

    india_sources = load_registry(INDIA_SOURCE_REGISTRY)
    global_sources = load_registry(GLOBAL_SOURCE_REGISTRY)

    combined = india_sources + global_sources

    validate_registry(combined)

    logger.info(
        "Master registry assembled: %s India sources, "
        "%s global sources",
        len(india_sources),
        len(global_sources),
    )

    return combined


def save_master_registry(sources: list) -> Path:
    """Atomically save the combined master registry."""

    validate_registry(sources)

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    payload = {
        "registry_version": "1.0",
        "scope": "MASTER",
        "total_sources": len(sources),
        "sources": sources,
    }

    temporary_path = MASTER_REGISTRY_PATH.with_name(
        f"{MASTER_REGISTRY_PATH.name}.{uuid.uuid4().hex}.tmp"
    )

    with _REGISTRY_LOCK:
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

            temporary_path.replace(MASTER_REGISTRY_PATH)

        finally:
            if temporary_path.exists():
                temporary_path.unlink()

    logger.info(
        "Master source registry saved with %s entries.",
        len(sources),
    )

    return MASTER_REGISTRY_PATH


def get_master_registry() -> list:
    """Load the previously saved master registry."""

    return load_registry(MASTER_REGISTRY_PATH)


def find_source(
    source_id: str,
    sources: list | None = None,
) -> dict | None:
    """Find a source by its unique source ID."""

    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError("A valid source ID is required.")

    registry = (
        sources
        if sources is not None
        else get_master_registry()
    )

    validate_registry(registry)

    target = source_id.strip()

    for source in registry:
        if source["source_id"].strip() == target:
            return source.copy()

    return None


def filter_sources(
    scope: str | None = None,
    category: str | None = None,
    sources: list | None = None,
) -> list:
    """Filter registry entries by scope or category."""

    registry = (
        sources
        if sources is not None
        else get_master_registry()
    )

    validate_registry(registry)

    results = registry

    if scope:
        normalized_scope = scope.strip().upper()

        if normalized_scope not in {"INDIA", "GLOBAL"}:
            raise ValueError(
                "Scope must be INDIA or GLOBAL."
            )

        results = [
            source
            for source in results
            if str(
                source.get(
                    "scope",
                    source.get("coverage", source.get("data_scope", "")),
                )
            ).strip().upper() == normalized_scope
        ]

    if category:
        normalized_category = category.strip().lower()

        results = [
            source
            for source in results
            if normalized_category in (
                [
                    str(item).lower()
                    for item in source.get("categories", [])
                ]
                if isinstance(source.get("categories"), list)
                else [str(source.get("category", "")).lower()]
            )
        ]

    return [source.copy() for source in results]


def get_registry_statistics(
    sources: list | None = None,
) -> dict:
    """Generate summary statistics for registered sources."""

    registry = (
        sources
        if sources is not None
        else get_master_registry()
    )

    validate_registry(registry)

    india_count = 0
    global_count = 0
    categories = {}
    statuses = {}

    for source in registry:
        scope = str(
            source.get(
                "scope",
                source.get("coverage", source.get("data_scope", "")),
            )
        ).strip().upper()

        if scope in {"INDIA", "NATIONAL"}:
            india_count += 1

        elif scope == "GLOBAL":
            global_count += 1

        source_categories = source.get("categories", [])

        if not isinstance(source_categories, list):
            source_categories = [
                source.get("category", "Unclassified")
            ]

        for category in source_categories:
            category = str(category)
            categories[category] = categories.get(category, 0) + 1

        status = str(source.get("status", "UNKNOWN"))
        statuses[status] = statuses.get(status, 0) + 1

    return {
        "total_sources": len(registry),
        "india_sources": india_count,
        "global_sources": global_count,
        "categories": categories,
        "statuses": statuses,
        "registry_path": str(MASTER_REGISTRY_PATH),
    }


if __name__ == "__main__":
    registry = build_master_registry()
    output = save_master_registry(registry)

    statistics = get_registry_statistics(registry)

    print("\nINFRAWISE MASTER SOURCE REGISTRY")
    print("=" * 50)

    for source in registry:
        print(
            source.get("source_id"),
            "|",
            source.get("name", "Unnamed source"),
        )

    print("\nREGISTRY STATISTICS")
    print("-" * 40)
    print("Total sources:", statistics["total_sources"])
    print("India sources:", statistics["india_sources"])
    print("Global sources:", statistics["global_sources"])

    print("\nSaved to:", output)
    print("\nMASTER SOURCE REGISTRY READY")
