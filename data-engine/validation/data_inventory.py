
"""
INFRAWISE | DATA INVENTORY ENGINE

Builds a checksum-backed inventory of supported datasets.

Features:
- Recursive directory scanning
- SHA-256 checksums
- File metadata and timestamps
- Duplicate-content detection
- File-level error reporting
- Inventory statistics
- Atomic JSON export

The module does not modify source datasets.
"""

import hashlib
import json
import os
import tempfile

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from config.settings import (
    INDIA_RAW_DIR,
    GLOBAL_RAW_DIR,
    PROCESSED_DATA_DIR,
    SUPPORTED_FILE_FORMATS,
    DATA_DIR,
)


# ============================================================
# CONFIGURATION
# ============================================================

INVENTORY_FILE = DATA_DIR / "data_inventory.json"

INVENTORY_VERSION = "2.0.0"

SCAN_DIRECTORIES = [
    (INDIA_RAW_DIR, "INDIA"),
    (GLOBAL_RAW_DIR, "GLOBAL"),
    (PROCESSED_DATA_DIR, "PROCESSED"),
]

SUPPORTED_EXTENSIONS = {
    str(extension).lower()
    if str(extension).startswith(".")
    else f".{str(extension).lower()}"
    for extension in SUPPORTED_FILE_FORMATS
}


# ============================================================
# CHECKSUM
# ============================================================

def calculate_checksum(path: Path) -> str:
    """Calculate a SHA-256 checksum for a dataset."""

    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


# ============================================================
# FILE SCANNING
# ============================================================

def scan_directory(
    directory: Path,
    scope: str,
) -> list:
    """Scan a directory and collect dataset metadata."""

    inventory = []

    directory = Path(directory)

    if not directory.exists() or not directory.is_dir():
        return inventory

    for path in sorted(directory.rglob("*")):

        if not path.is_file():
            continue

        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        try:
            stat = path.stat()
            checksum = calculate_checksum(path)

            inventory.append({
                "file_name": path.name,
                "file_path": str(path.resolve()),
                "relative_path": str(
                    path.relative_to(directory)
                ),
                "file_format": path.suffix.lower(),
                "data_scope": scope,
                "file_size_bytes": int(stat.st_size),
                "last_modified_utc": datetime.fromtimestamp(
                    stat.st_mtime,
                    tz=timezone.utc,
                ).isoformat(),
                "sha256": checksum,
                "scan_status": "SUCCESS",
                "error": None,
            })

        except (OSError, PermissionError) as error:
            inventory.append({
                "file_name": path.name,
                "file_path": str(path),
                "relative_path": str(
                    path.relative_to(directory)
                ),
                "file_format": path.suffix.lower(),
                "data_scope": scope,
                "file_size_bytes": None,
                "last_modified_utc": None,
                "sha256": None,
                "scan_status": "FAILED",
                "error": str(error),
            })

    return inventory


# ============================================================
# INVENTORY BUILD
# ============================================================

def build_inventory() -> list:
    """Build the complete INFRAWISE dataset inventory."""

    records = []

    for directory, scope in SCAN_DIRECTORIES:
        records.extend(
            scan_directory(directory, scope)
        )

    # Detect identical file content across the inventory.
    checksum_groups = defaultdict(list)

    for record in records:
        checksum = record.get("sha256")

        if checksum:
            checksum_groups[checksum].append(
                record["file_path"]
            )

    for record in records:
        checksum = record.get("sha256")

        duplicate_paths = (
            checksum_groups.get(checksum, [])
            if checksum
            else []
        )

        record["duplicate_content"] = (
            len(duplicate_paths) > 1
        )

        record["duplicate_file_count"] = (
            len(duplicate_paths)
        )

    return records


# ============================================================
# INVENTORY STATISTICS
# ============================================================

def build_inventory_summary(records: list) -> dict:
    """Generate inventory-level statistics."""

    successful = [
        record
        for record in records
        if record.get("scan_status") == "SUCCESS"
    ]

    failed = [
        record
        for record in records
        if record.get("scan_status") == "FAILED"
    ]

    total_bytes = sum(
        record.get("file_size_bytes") or 0
        for record in successful
    )

    scope_counts = Counter(
        record["data_scope"]
        for record in successful
    )

    format_counts = Counter(
        record["file_format"]
        for record in successful
    )

    unique_checksums = {
        record["sha256"]
        for record in successful
        if record.get("sha256")
    }

    duplicate_files = [
        record
        for record in successful
        if record.get("duplicate_content")
    ]

    return {
        "total_files_discovered": len(records),
        "successful_scans": len(successful),
        "failed_scans": len(failed),
        "total_size_bytes": int(total_bytes),
        "total_size_gb": round(
            total_bytes / (1024 ** 3),
            6,
        ),
        "unique_file_contents": len(unique_checksums),
        "duplicate_content_files": len(duplicate_files),
        "files_by_scope": dict(scope_counts),
        "files_by_format": dict(format_counts),
    }


# ============================================================
# ATOMIC EXPORT
# ============================================================

def save_inventory(records: list) -> Path:
    """Save inventory metadata to JSON atomically."""

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    payload = {
        "project": "INFRAWISE",
        "inventory_version": INVENTORY_VERSION,
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "summary": build_inventory_summary(records),
        "supported_formats": sorted(
            SUPPORTED_EXTENSIONS
        ),
        "records": records,
    }

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".tmp",
            dir=DATA_DIR,
            delete=False,
        ) as temporary_file:

            temporary_path = Path(
                temporary_file.name
            )

            json.dump(
                payload,
                temporary_file,
                indent=4,
                ensure_ascii=False,
                allow_nan=False,
            )

        os.replace(
            temporary_path,
            INVENTORY_FILE,
        )

    finally:
        if (
            temporary_path
            and temporary_path.exists()
        ):
            temporary_path.unlink()

    return INVENTORY_FILE


# ============================================================
# DISPLAY
# ============================================================

def display_inventory(records: list):
    """Display the inventory summary."""

    print("\nINFRAWISE | DATA INVENTORY")
    print("=" * 75)

    if not records:
        print("No supported dataset files found.")
        return

    for record in records:

        status = record.get(
            "scan_status",
            "UNKNOWN",
        )

        size = record.get("file_size_bytes")

        size_display = (
            f"{size:,} bytes"
            if size is not None
            else "Unavailable"
        )

        duplicate = (
            " | DUPLICATE CONTENT"
            if record.get("duplicate_content")
            else ""
        )

        print(
            f"{record['data_scope']:<10} | "
            f"{record['file_name']:<35} | "
            f"{size_display:<18} | "
            f"{status}{duplicate}"
        )

    summary = build_inventory_summary(records)

    print("\nINVENTORY SUMMARY")
    print("-" * 75)

    print(
        "Files discovered:",
        summary["total_files_discovered"],
    )

    print(
        "Successful scans:",
        summary["successful_scans"],
    )

    print(
        "Failed scans:",
        summary["failed_scans"],
    )

    print(
        "Unique file contents:",
        summary["unique_file_contents"],
    )

    print(
        "Duplicate-content files:",
        summary["duplicate_content_files"],
    )

    print(
        "Total size (GB):",
        summary["total_size_gb"],
    )


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    inventory = build_inventory()

    output = save_inventory(inventory)

    display_inventory(inventory)

    print("\nInventory saved:", output)
    print("\nDATA INVENTORY ENGINE READY")
