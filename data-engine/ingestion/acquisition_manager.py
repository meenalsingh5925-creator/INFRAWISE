
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ingestion.source_downloader import download_source_file
from ingestion.provenance_tracker import (
    register_dataset,
    verify_dataset,
)


logger = logging.getLogger("infrawise.acquisition")


def utc_timestamp() -> str:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def acquire_dataset(
    url: str,
    filename: str,
    scope: str,
    source_id: str,
    source_name: str,
) -> dict:
    """
    Download a dataset and register its provenance.

    Workflow:
        1. Validate acquisition inputs.
        2. Download the source file.
        3. Verify the downloaded file.
        4. Register source provenance.
        5. Return acquisition metadata.

    Existing function signature and dictionary return
    are preserved.
    """

    if not isinstance(url, str) or not url.strip():
        raise ValueError("A valid source URL is required.")

    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("A valid filename is required.")

    if not isinstance(scope, str):
        raise ValueError("A valid data scope is required.")

    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError("A valid source ID is required.")

    if not isinstance(source_name, str) or not source_name.strip():
        raise ValueError("A valid source name is required.")

    normalized_scope = scope.strip().upper()

    if normalized_scope not in {"INDIA", "GLOBAL"}:
        raise ValueError("Scope must be INDIA or GLOBAL.")

    started_at = utc_timestamp()

    print("\nINFRAWISE DATA ACQUISITION")
    print("=" * 55)

    print("Source:", source_name)
    print("Source ID:", source_id)
    print("Scope:", normalized_scope)
    print("Filename:", filename)
    print("Started:", started_at)

    downloaded_path = None

    try:
        # Stage 1: Download source dataset.
        print("\n[1/3] Downloading source dataset...")

        downloaded_path = download_source_file(
            url=url,
            scope=normalized_scope,
            filename=filename,
        )

        if not isinstance(downloaded_path, Path):
            downloaded_path = Path(downloaded_path)

        if not downloaded_path.is_file():
            raise FileNotFoundError(
                "Downloader did not produce a valid dataset file."
            )

        # Stage 2: Register provenance.
        print("\n[2/3] Registering dataset provenance...")

        metadata = register_dataset(
            file_path=str(downloaded_path),
            source_id=source_id,
            source_name=source_name,
            source_url=url,
            scope=normalized_scope,
            acquisition_method="direct_download",
        )

        # Stage 3: Verify registered dataset integrity.
        print("\n[3/3] Verifying dataset integrity...")

        verification = verify_dataset(str(downloaded_path))

        if not verification.get("verified", False):
            raise RuntimeError(
                "Dataset integrity verification failed: "
                + verification.get("message", "Unknown error")
            )

        completed_at = utc_timestamp()

        result = {
            **metadata,
            "acquisition_status": "SUCCESS",
            "acquisition_started_at": started_at,
            "acquisition_completed_at": completed_at,
            "integrity_verified": True,
            "verification_status": verification["status"],
        }

        print("\nACQUISITION SUMMARY")
        print("=" * 55)
        print("Status: SUCCESS")
        print("File:", result["file_name"])
        print("Scope:", result["data_scope"])
        print("Size:", result["file_size_bytes"], "bytes")
        print("SHA-256:", result["sha256"])
        print("Integrity:", verification["status"])
        print("Completed:", completed_at)

        logger.info(
            "Dataset acquired successfully: %s",
            result["file_name"],
        )

        return result

    except Exception:
        logger.exception(
            "Dataset acquisition failed for source %s",
            source_id,
        )

        print("\nACQUISITION FAILED")
        print("Source:", source_name)
        print("Scope:", normalized_scope)

        raise


def acquire_multiple_datasets(
    datasets: list[dict],
) -> dict:
    """
    Acquire multiple datasets independently.

    Each dataset must contain:
        url, filename, scope, source_id, source_name.

    A failure in one acquisition does not prevent
    subsequent datasets from being processed.
    """

    if not isinstance(datasets, list):
        raise TypeError("Datasets must be supplied as a list.")

    results = {
        "total": len(datasets),
        "successful": 0,
        "failed": 0,
        "started_at": utc_timestamp(),
        "completed_at": None,
        "successes": [],
        "failures": [],
    }

    print("\nINFRAWISE BATCH ACQUISITION")
    print("=" * 55)
    print("Datasets:", len(datasets))

    for index, dataset in enumerate(datasets, start=1):
        print(f"\nDATASET {index}/{len(datasets)}")
        print("-" * 40)

        if not isinstance(dataset, dict):
            results["failed"] += 1
            results["failures"].append({
                "index": index,
                "error": "Dataset configuration must be a dictionary.",
            })
            continue

        try:
            metadata = acquire_dataset(
                url=dataset["url"],
                filename=dataset["filename"],
                scope=dataset["scope"],
                source_id=dataset["source_id"],
                source_name=dataset["source_name"],
            )

            results["successful"] += 1
            results["successes"].append(metadata)

        except Exception as exc:
            results["failed"] += 1

            results["failures"].append({
                "index": index,
                "filename": dataset.get("filename"),
                "source_id": dataset.get("source_id"),
                "error": str(exc),
            })

            logger.exception(
                "Batch acquisition failed at dataset %s",
                index,
            )

    results["completed_at"] = utc_timestamp()

    print("\nBATCH ACQUISITION SUMMARY")
    print("=" * 55)
    print("Total:", results["total"])
    print("Successful:", results["successful"])
    print("Failed:", results["failed"])

    return results


if __name__ == "__main__":
    print("INFRAWISE INTEGRATED ACQUISITION MANAGER")
    print("=" * 55)

    print("Downloader integration: configured")
    print("Provenance integration: configured")
    print("Integrity verification: configured")
    print("Batch acquisition: configured")

    print(
        "\nNo download was attempted. "
        "Verified direct data-file URLs are required."
    )
