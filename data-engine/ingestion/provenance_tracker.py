
import hashlib
import json
import os
import threading
import uuid

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config.settings import DATA_DIR


PROVENANCE_FILE = DATA_DIR / "data_provenance.json"
PROVENANCE_VERSION = "1.0"

_FILE_LOCK = threading.RLock()


def utc_timestamp() -> str:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def calculate_sha256(file_path: Path) -> str:
    """Calculate the SHA-256 checksum of a file."""

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")

    sha256 = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def load_provenance() -> list:
    """Load and validate existing provenance records."""

    if not PROVENANCE_FILE.exists():
        return []

    try:
        with PROVENANCE_FILE.open("r", encoding="utf-8") as file:
            records = json.load(file)

    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Provenance file contains invalid JSON: {PROVENANCE_FILE}"
        ) from exc

    if not isinstance(records, list):
        raise ValueError(
            "Invalid provenance file structure. Expected a list."
        )

    return records


def save_provenance(records: list) -> None:
    """Atomically save provenance records."""

    if not isinstance(records, list):
        raise TypeError("Provenance records must be a list.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    temporary_file = PROVENANCE_FILE.with_name(
        f"{PROVENANCE_FILE.name}.{uuid.uuid4().hex}.tmp"
    )

    try:
        with temporary_file.open("w", encoding="utf-8") as file:
            json.dump(
                records,
                file,
                indent=4,
                ensure_ascii=False,
            )

            file.write("\n")
            file.flush()
            os.fsync(file.fileno())

        temporary_file.replace(PROVENANCE_FILE)

    finally:
        if temporary_file.exists():
            temporary_file.unlink()


def register_dataset(
    file_path: str,
    source_id: str,
    source_name: str,
    source_url: str,
    scope: str,
    acquisition_method: str = "direct_download",
) -> dict:
    """
    Register a dataset with source metadata and integrity information.

    Existing function arguments and return structure are preserved.
    """

    if not isinstance(file_path, (str, Path)):
        raise TypeError("File path must be a string or Path.")

    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError("A valid source ID is required.")

    if not isinstance(source_name, str) or not source_name.strip():
        raise ValueError("A valid source name is required.")

    if not isinstance(source_url, str):
        raise ValueError("A valid HTTPS source URL is required.")

    if not source_url.strip().lower().startswith("https://"):
        raise ValueError("Source URL must use HTTPS.")

    if not isinstance(scope, str):
        raise ValueError("Scope must be INDIA or GLOBAL.")

    if not isinstance(acquisition_method, str):
        raise ValueError("Acquisition method must be a string.")

    if not acquisition_method.strip():
        raise ValueError("Acquisition method cannot be empty.")

    path = Path(file_path).expanduser().resolve()

    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")

    normalized_scope = scope.strip().upper()

    if normalized_scope not in {"INDIA", "GLOBAL"}:
        raise ValueError("Scope must be INDIA or GLOBAL.")

    source_id = source_id.strip()
    source_name = source_name.strip()
    source_url = source_url.strip()
    acquisition_method = acquisition_method.strip()

    checksum = calculate_sha256(path)
    file_stats = path.stat()

    record = {
        "record_id": str(uuid.uuid4()),
        "schema_version": PROVENANCE_VERSION,
        "file_name": path.name,
        "file_path": str(path),
        "file_extension": path.suffix.lower(),
        "source_id": source_id,
        "source_name": source_name,
        "source_url": source_url,
        "data_scope": normalized_scope,
        "acquisition_method": acquisition_method,
        "file_size_bytes": file_stats.st_size,
        "sha256": checksum,
        "file_modified_at": datetime.fromtimestamp(
            file_stats.st_mtime,
            timezone.utc,
        ).isoformat(),
        "collection_date": utc_timestamp(),
    }

    with _FILE_LOCK:
        records = load_provenance()
        records.append(record)
        save_provenance(records)

    return record


def find_provenance(
    source_id: str | None = None,
    file_name: str | None = None,
    sha256: str | None = None,
) -> list:
    """Find provenance records using optional search criteria."""

    records = load_provenance()
    matches = []

    for record in records:
        if source_id and record.get("source_id") != source_id:
            continue

        if file_name and record.get("file_name") != file_name:
            continue

        if sha256 and record.get("sha256") != sha256:
            continue

        matches.append(record)

    return matches


def verify_dataset(file_path: str) -> dict:
    """Verify a dataset against its most recent registered checksum."""

    path = Path(file_path).expanduser().resolve()

    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")

    records = find_provenance(file_name=path.name)

    matching_records = [
        record
        for record in records
        if record.get("file_path") == str(path)
    ]

    if not matching_records:
        return {
            "verified": False,
            "status": "NOT_REGISTERED",
            "file_name": path.name,
            "message": "No provenance record found for this file.",
        }

    latest_record = matching_records[-1]
    current_checksum = calculate_sha256(path)
    registered_checksum = latest_record.get("sha256")

    verified = current_checksum == registered_checksum

    return {
        "verified": verified,
        "status": "VERIFIED" if verified else "CHECKSUM_MISMATCH",
        "file_name": path.name,
        "registered_sha256": registered_checksum,
        "current_sha256": current_checksum,
        "record_id": latest_record.get("record_id"),
        "message": (
            "Dataset integrity verified."
            if verified
            else "Dataset has changed since its registered version."
        ),
    }


def get_provenance_summary() -> dict:
    """Return a summary of registered dataset provenance."""

    records = load_provenance()

    india_count = sum(
        record.get("data_scope") == "INDIA"
        for record in records
    )

    global_count = sum(
        record.get("data_scope") == "GLOBAL"
        for record in records
    )

    total_size = sum(
        record.get("file_size_bytes", 0)
        for record in records
        if isinstance(record.get("file_size_bytes"), (int, float))
    )

    unique_sources = {
        record.get("source_id")
        for record in records
        if record.get("source_id")
    }

    return {
        "total_records": len(records),
        "india_records": india_count,
        "global_records": global_count,
        "unique_sources": len(unique_sources),
        "total_file_size_bytes": total_size,
        "last_updated": (
            records[-1].get("collection_date")
            if records
            else None
        ),
    }


def display_provenance() -> None:
    """Display registered dataset provenance."""

    records = load_provenance()
    summary = get_provenance_summary()

    print("\nINFRAWISE DATA PROVENANCE")
    print("=" * 55)

    if not records:
        print("No datasets registered yet.")
        return

    print("Total records:", summary["total_records"])
    print("India records:", summary["india_records"])
    print("Global records:", summary["global_records"])
    print("Unique sources:", summary["unique_sources"])
    print(
        "Total registered size:",
        summary["total_file_size_bytes"],
        "bytes",
    )

    for index, record in enumerate(records, start=1):
        print(f"\nDataset {index}")
        print("-" * 40)
        print("File:", record.get("file_name", "Unknown"))
        print("Source:", record.get("source_name", "Unknown"))
        print("Source ID:", record.get("source_id", "Unknown"))
        print("Scope:", record.get("data_scope", "Unknown"))
        print("Size:", record.get("file_size_bytes", 0), "bytes")
        print("SHA-256:", record.get("sha256", "Unavailable"))
        print("Collected:", record.get("collection_date", "Unknown"))


if __name__ == "__main__":
    display_provenance()
    print("\nINFRAWISE PROVENANCE TRACKER READY")
