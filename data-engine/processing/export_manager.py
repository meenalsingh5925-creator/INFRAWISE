
"""
INFRAWISE — Data Export and Reporting Manager
==============================================

Exports processed analytical datasets into:
- CSV
- JSON
- Parquet
- Excel

Features:
- Safe dataset filenames
- Atomic file writes
- Unique timestamp-based exports
- SHA-256 file checksums
- Export manifests
- File-size metadata
- Export history discovery

All exports are stored in:
data/processed/exports/

Exports are analytical artifacts and do not modify source datasets.
"""

from __future__ import annotations

import hashlib
import json
import os
import re

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

EXPORT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "exports"
)

SUPPORTED_FORMATS = {
    "csv",
    "json",
    "parquet",
    "excel",
}

FORMAT_EXTENSIONS = {
    "csv": "csv",
    "json": "json",
    "parquet": "parquet",
    "excel": "xlsx",
}


# ============================================================
# DIRECTORY MANAGEMENT
# ============================================================

def create_export_directory() -> None:
    """Create the export directory if it does not exist."""

    EXPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )


# ============================================================
# FILE HELPERS
# ============================================================

def calculate_sha256(
    file_path: Path,
) -> str:
    """Calculate SHA-256 checksum for a file."""

    digest = hashlib.sha256()

    with file_path.open("rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def atomic_replace(
    temporary_path: Path,
    final_path: Path,
) -> None:
    """Atomically move a completed temporary file."""

    os.replace(
        temporary_path,
        final_path,
    )


def get_safe_dataset_name(
    dataset_name: str,
) -> str:
    """Convert dataset names into safe filesystem names."""

    if not isinstance(dataset_name, str):
        raise TypeError(
            "Dataset name must be a string."
        )

    name = dataset_name.strip()

    if not name:
        raise ValueError(
            "Dataset name cannot be empty."
        )

    safe_name = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        name,
    ).strip("_")

    if not safe_name:
        raise ValueError(
            "Dataset name contains no valid characters."
        )

    if safe_name in {".", ".."}:
        raise ValueError(
            "Invalid dataset name."
        )

    return safe_name[:120]


# ============================================================
# EXPORT VALIDATION
# ============================================================

def validate_export_request(
    df: pd.DataFrame,
    dataset_name: str,
    export_format: str,
) -> str:
    """Validate dataset and export configuration."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Input must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Cannot export an empty dataset."
        )

    safe_name = get_safe_dataset_name(
        dataset_name
    )

    if not isinstance(export_format, str):
        raise TypeError(
            "Export format must be a string."
        )

    export_format = export_format.lower().strip()

    if export_format not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported format: {export_format}. "
            f"Choose from {sorted(SUPPORTED_FORMATS)}."
        )

    if not df.columns.is_unique:
        raise ValueError(
            "Dataset contains duplicate column names."
        )

    if any(
        not isinstance(column, str)
        for column in df.columns
    ):
        raise ValueError(
            "All column names must be strings."
        )

    return safe_name


# ============================================================
# SERIALIZATION
# ============================================================

def _export_to_file(
    df: pd.DataFrame,
    output_path: Path,
    export_format: str,
) -> None:
    """Write DataFrame using the selected format."""

    if export_format == "csv":

        df.to_csv(
            output_path,
            index=False,
            encoding="utf-8",
        )

    elif export_format == "json":

        df.to_json(
            output_path,
            orient="records",
            indent=2,
            date_format="iso",
            date_unit="ms",
            force_ascii=False,
        )

    elif export_format == "parquet":

        df.to_parquet(
            output_path,
            index=False,
            engine="pyarrow",
        )

    elif export_format == "excel":

        df.to_excel(
            output_path,
            index=False,
            engine="openpyxl",
        )

    else:

        raise ValueError(
            f"Unsupported export format: {export_format}"
        )


# ============================================================
# DATASET EXPORT
# ============================================================

def export_dataset(
    df: pd.DataFrame,
    dataset_name: str,
    export_format: str = "csv",
) -> Path:
    """
    Export a DataFrame and return the saved file path.

    A temporary file is written first and only moved to
    its final destination after successful serialization.
    """

    export_format = (
        export_format.lower().strip()
        if isinstance(export_format, str)
        else export_format
    )

    safe_name = validate_export_request(
        df,
        dataset_name,
        export_format,
    )

    create_export_directory()

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    extension = FORMAT_EXTENSIONS[
        export_format
    ]

    filename = (
        f"{safe_name}_{timestamp}.{extension}"
    )

    output_path = EXPORT_DIR / filename

    temporary_path = output_path.with_name(
        output_path.name + ".tmp"
    )

    try:

        _export_to_file(
            df,
            temporary_path,
            export_format,
        )

        if (
            not temporary_path.exists()
            or temporary_path.stat().st_size == 0
        ):
            raise IOError(
                "Export produced an empty or missing file."
            )

        atomic_replace(
            temporary_path,
            output_path,
        )

    except Exception:

        if temporary_path.exists():
            temporary_path.unlink()

        raise

    return output_path


# ============================================================
# EXPORT METADATA
# ============================================================

def get_export_metadata(
    file_path: Path,
) -> dict:
    """Return metadata for an existing export."""

    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(
            f"Export file not found: {path}"
        )

    return {
        "filename": path.name,
        "format": path.suffix.lstrip(".").lower(),
        "size_bytes": path.stat().st_size,
        "sha256": calculate_sha256(path),
        "modified_at_utc": datetime.fromtimestamp(
            path.stat().st_mtime,
            tz=timezone.utc,
        ).isoformat(),
    }


# ============================================================
# EXPORT MANIFEST
# ============================================================

def create_export_manifest(
    exported_files: list[Path],
    dataset_name: str,
    row_count: int,
) -> Path:
    """Create a JSON record of exported files."""

    if not isinstance(row_count, int) or row_count < 0:
        raise ValueError(
            "Row count must be a non-negative integer."
        )

    safe_name = get_safe_dataset_name(
        dataset_name
    )

    create_export_directory()

    file_metadata = []

    for file_path in exported_files:

        metadata = get_export_metadata(
            Path(file_path)
        )

        file_metadata.append(
            metadata
        )

    manifest = {
        "project": "INFRAWISE",
        "manifest_version": "2.0",
        "dataset_name": safe_name,
        "row_count": row_count,
        "file_count": len(file_metadata),

        "exported_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "files": file_metadata,
    }

    manifest_path = (
        EXPORT_DIR
        / f"{safe_name}_export_manifest.json"
    )

    temporary_path = manifest_path.with_name(
        manifest_path.name + ".tmp"
    )

    try:

        temporary_path.write_text(
            json.dumps(
                manifest,
                indent=4,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        atomic_replace(
            temporary_path,
            manifest_path,
        )

    except Exception:

        if temporary_path.exists():
            temporary_path.unlink()

        raise

    return manifest_path


# ============================================================
# EXPORT HISTORY
# ============================================================

def list_exports(
    dataset_name: str | None = None,
) -> pd.DataFrame:
    """List previously exported files."""

    create_export_directory()

    safe_name = (
        get_safe_dataset_name(dataset_name)
        if dataset_name
        else None
    )

    records = []

    for path in sorted(
        EXPORT_DIR.iterdir()
    ):

        if not path.is_file():
            continue

        if path.suffix.lower() not in {
            ".csv",
            ".json",
            ".parquet",
            ".xlsx",
        }:
            continue

        if safe_name and not path.name.startswith(
            safe_name + "_"
        ):
            continue

        records.append({
            "filename": path.name,
            "format": path.suffix.lstrip(".").lower(),
            "size_bytes": path.stat().st_size,
            "modified_at_utc": datetime.fromtimestamp(
                path.stat().st_mtime,
                tz=timezone.utc,
            ).isoformat(),
        })

    return pd.DataFrame(
        records,
        columns=[
            "filename",
            "format",
            "size_bytes",
            "modified_at_utc",
        ],
    )


# ============================================================
# DEMONSTRATION
# ============================================================

def run_demo() -> None:
    """Demonstrate exporting a synthetic analytical dataset."""

    sample = pd.DataFrame({
        "country": [
            "India",
            "India",
            "India",
        ],

        "region": [
            "North",
            "South",
            "West",
        ],

        "year": [
            2024,
            2024,
            2024,
        ],

        "peak_demand_mw": [
            52000,
            36000,
            41000,
        ],

        "data_scope": [
            "INDIA",
            "INDIA",
            "INDIA",
        ],
    })

    exported_files = []

    for file_format in sorted(
        SUPPORTED_FORMATS
    ):

        path = export_dataset(
            sample,
            "demand_analysis_demo",
            file_format,
        )

        exported_files.append(path)

        print(
            f"Exported: {path.name}"
        )

    manifest = create_export_manifest(
        exported_files,
        "demand_analysis_demo",
        len(sample),
    )

    print(
        f"\nManifest: {manifest}"
    )

    print(
        f"Rows exported: {len(sample)}"
    )

    print(
        f"Files exported: {len(exported_files)}"
    )

    print(
        "\nSynthetic export demonstration completed."
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    run_demo()
