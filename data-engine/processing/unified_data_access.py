
"""
INFRAWISE — Unified Data Access Layer
=====================================

Centralized discovery and access for processed datasets.

Supported formats:
- CSV
- Parquet

Features:
- Recursive dataset discovery
- Domain-based cataloguing
- Secure path resolution
- Dataset search and filtering
- Pagination
- CSV and Parquet loading
- Schema and column inspection
- Dataset metadata
- File integrity checks
- Catalog exports
- Access reports

Security:
Dataset paths are restricted to the configured processed-data
directory. Symbolic links escaping that directory are rejected.
"""

from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone

import hashlib
import json
import os

import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

DATA_ROOT = (
    ROOT / "data" / "processed"
)

REPORT_DIR = (
    ROOT / "data" / "reports" / "data_access"
)

SUPPORTED_FORMATS = {
    ".csv",
    ".parquet",
}

MAX_DATASET_SIZE_BYTES = (
    5 * 1024 * 1024 * 1024
)

DEFAULT_PAGE_SIZE = 50

MAX_PAGE_SIZE = 500

REPORT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================
# CUSTOM EXCEPTIONS
# ============================================================

class DatasetNotFoundError(Exception):
    """Raised when a dataset cannot be found."""


class AmbiguousDatasetError(Exception):
    """Raised when a dataset identifier is not unique."""


class DatasetAccessError(Exception):
    """Raised when a dataset cannot safely be accessed."""


# ============================================================
# UTILITY FUNCTIONS
# ============================================================

def utc_timestamp() -> str:
    """Return a timezone-aware UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def calculate_file_hash(
    path: Path,
    chunk_size: int = 1024 * 1024,
) -> str:
    """Calculate SHA256 hash using streaming reads."""

    digest = hashlib.sha256()

    with path.open("rb") as file:

        while True:

            chunk = file.read(
                chunk_size
            )

            if not chunk:
                break

            digest.update(
                chunk
            )

    return digest.hexdigest()


def atomic_write_json(
    data: dict | list,
    output_path: Path,
) -> None:
    """Write JSON safely using a temporary file."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = output_path.with_name(
        output_path.name + ".tmp"
    )

    with temporary_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            default=str,
        )

    temporary_path.replace(
        output_path
    )


def validate_pagination(
    limit: int,
    offset: int,
) -> tuple[int, int]:
    """Validate pagination arguments."""

    if isinstance(limit, bool) or not isinstance(
        limit,
        int,
    ):
        raise ValueError(
            "Limit must be an integer."
        )

    if isinstance(offset, bool) or not isinstance(
        offset,
        int,
    ):
        raise ValueError(
            "Offset must be an integer."
        )

    if limit < 1 or limit > MAX_PAGE_SIZE:
        raise ValueError(
            f"Limit must be between 1 and {MAX_PAGE_SIZE}."
        )

    if offset < 0:
        raise ValueError(
            "Offset cannot be negative."
        )

    return limit, offset


# ============================================================
# UNIFIED DATA ACCESS
# ============================================================

class UnifiedDataAccess:
    """
    Centralized interface for processed datasets.

    Dataset identifiers are relative paths inside data/processed.

    Example:
        india/demand_supply/cleaned.csv
    """

    def __init__(
        self,
        data_root=DATA_ROOT,
    ):

        self.data_root = Path(
            data_root
        ).resolve()

        if not self.data_root.exists():
            raise FileNotFoundError(
                "Processed data directory not found: "
                f"{self.data_root}"
            )

        if not self.data_root.is_dir():
            raise NotADirectoryError(
                f"Not a directory: {self.data_root}"
            )

        self.catalog = self.discover_datasets()

    # ========================================================
    # PATH SECURITY
    # ========================================================

    def _is_safe_path(
        self,
        path: Path,
    ) -> bool:
        """Verify that a path resolves inside the data root."""

        try:

            resolved = path.resolve(
                strict=True
            )

            resolved.relative_to(
                self.data_root
            )

            return resolved.is_file()

        except (
            ValueError,
            OSError,
            RuntimeError,
        ):

            return False

    def _resolve_catalog_path(
        self,
        relative_path: str,
    ) -> Path:
        """Resolve a catalog path securely."""

        if not isinstance(
            relative_path,
            str,
        ) or not relative_path.strip():

            raise DatasetAccessError(
                "Dataset path must be a non-empty string."
            )

        candidate = (
            self.data_root / relative_path
        )

        try:

            resolved = candidate.resolve(
                strict=True
            )

            resolved.relative_to(
                self.data_root
            )

        except (
            ValueError,
            OSError,
            RuntimeError,
        ) as exc:

            raise DatasetAccessError(
                "Dataset path is outside the approved "
                "processed-data directory or unavailable."
            ) from exc

        if not resolved.is_file():
            raise DatasetAccessError(
                "Dataset path is not a regular file."
            )

        return resolved

    # ========================================================
    # DISCOVERY
    # ========================================================

    def discover_datasets(self) -> pd.DataFrame:
        """Discover supported datasets recursively."""

        records = []

        for path in sorted(
            self.data_root.rglob("*")
        ):

            if path.suffix.lower() not in SUPPORTED_FORMATS:
                continue

            if not path.is_file():
                continue

            if not self._is_safe_path(path):
                continue

            try:

                resolved = path.resolve(
                    strict=True
                )

                relative_path = (
                    resolved.relative_to(
                        self.data_root
                    )
                )

                stat = resolved.stat()

                if stat.st_size > MAX_DATASET_SIZE_BYTES:
                    continue

                parts = relative_path.parts

                domain = (
                    parts[0]
                    if len(parts) > 1
                    else "uncategorised"
                )

                dataset_id = (
                    relative_path.as_posix()
                )

                records.append({

                    "dataset_id": dataset_id,

                    "dataset_name": path.stem,

                    "domain": domain,

                    "format": (
                        path.suffix.lower().replace(
                            ".",
                            "",
                        )
                    ),

                    "relative_path": dataset_id,

                    "absolute_path": str(
                        resolved
                    ),

                    "file_size_bytes": int(
                        stat.st_size
                    ),

                    "last_modified": datetime.fromtimestamp(
                        stat.st_mtime,
                        timezone.utc,
                    ).isoformat(),

                })

            except (
                OSError,
                ValueError,
                RuntimeError,
            ):
                continue

        columns = [
            "dataset_id",
            "dataset_name",
            "domain",
            "format",
            "relative_path",
            "absolute_path",
            "file_size_bytes",
            "last_modified",
        ]

        catalog = pd.DataFrame(
            records,
            columns=columns,
        )

        if not catalog.empty:

            catalog = catalog.sort_values(
                [
                    "domain",
                    "dataset_name",
                    "format",
                    "dataset_id",
                ],
                kind="stable",
            ).reset_index(
                drop=True
            )

        return catalog

    # ========================================================
    # REFRESH
    # ========================================================

    def refresh(self) -> pd.DataFrame:
        """Refresh the dataset catalog."""

        self.catalog = (
            self.discover_datasets()
        )

        return self.catalog.copy()

    # ========================================================
    # LISTING
    # ========================================================

    def list_datasets(
        self,
        domain: str | None = None,
    ) -> pd.DataFrame:
        """List datasets, optionally filtered by domain."""

        catalog = self.catalog.copy()

        if domain is not None:

            domain = str(
                domain
            ).strip().casefold()

            catalog = catalog[
                catalog["domain"].str.casefold()
                == domain
            ]

        return catalog.reset_index(
            drop=True
        )

    def list_domains(self) -> list[str]:
        """Return unique available domains."""

        if self.catalog.empty:
            return []

        return sorted(
            self.catalog["domain"]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

    # ========================================================
    # SEARCH
    # ========================================================

    def search_datasets(
        self,
        keyword: str,
    ) -> pd.DataFrame:
        """Search by dataset ID, name, or domain."""

        keyword = str(
            keyword
        ).strip().casefold()

        if not keyword:
            raise ValueError(
                "Search keyword cannot be empty."
            )

        if self.catalog.empty:
            return self.catalog.copy()

        mask = (
            self.catalog["dataset_id"]
            .str.casefold()
            .str.contains(
                keyword,
                regex=False,
                na=False,
            )
            |
            self.catalog["dataset_name"]
            .str.casefold()
            .str.contains(
                keyword,
                regex=False,
                na=False,
            )
            |
            self.catalog["domain"]
            .str.casefold()
            .str.contains(
                keyword,
                regex=False,
                na=False,
            )
        )

        return self.catalog.loc[
            mask
        ].reset_index(
            drop=True
        )

    # ========================================================
    # PAGINATION
    # ========================================================

    def get_dataset_page(
        self,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
        domain: str | None = None,
    ) -> dict:
        """Return a paginated catalog response."""

        limit, offset = validate_pagination(
            limit,
            offset,
        )

        catalog = self.list_datasets(
            domain=domain
        )

        total = len(
            catalog
        )

        page = catalog.iloc[
            offset:offset + limit
        ]

        records = page.drop(
            columns=[
                "absolute_path",
            ],
            errors="ignore",
        ).to_dict(
            orient="records"
        )

        return {
            "total": int(total),
            "limit": limit,
            "offset": offset,
            "returned": int(len(page)),
            "has_more": (
                offset + len(page) < total
            ),
            "datasets": records,
        }

    # ========================================================
    # DATASET RESOLUTION
    # ========================================================

    def _resolve_dataset(
        self,
        dataset_id: str,
    ) -> pd.Series:
        """Resolve an exact dataset ID or unique filename."""

        if not isinstance(
            dataset_id,
            str,
        ) or not dataset_id.strip():

            raise ValueError(
                "Dataset ID must be a non-empty string."
            )

        dataset_id = dataset_id.strip()

        matches = self.catalog[
            self.catalog["dataset_id"]
            == dataset_id
        ]

        if matches.empty:

            matches = self.catalog[
                self.catalog["dataset_name"]
                == dataset_id
            ]

        if matches.empty:

            raise DatasetNotFoundError(
                f"Dataset not found: {dataset_id}"
            )

        if len(matches) > 1:

            choices = (
                matches["dataset_id"]
                .tolist()
            )

            raise AmbiguousDatasetError(
                f"Multiple datasets match '{dataset_id}'. "
                f"Use an exact dataset_id: {choices}"
            )

        return matches.iloc[0]

    # ========================================================
    # LOADING
    # ========================================================

    def load_dataset(
        self,
        dataset_id: str,
    ) -> pd.DataFrame:
        """Load a CSV or Parquet dataset."""

        record = self._resolve_dataset(
            dataset_id
        )

        path = self._resolve_catalog_path(
            record["relative_path"]
        )

        try:

            if record["format"] == "csv":

                dataframe = pd.read_csv(
                    path,
                    low_memory=False,
                )

            elif record["format"] == "parquet":

                dataframe = pd.read_parquet(
                    path
                )

            else:

                raise DatasetAccessError(
                    f"Unsupported format: {record['format']}"
                )

        except DatasetAccessError:
            raise

        except Exception as exc:

            raise DatasetAccessError(
                f"Could not load {dataset_id}: {exc}"
            ) from exc

        return dataframe.copy()

    # ========================================================
    # DESCRIPTION
    # ========================================================

    def describe_dataset(
        self,
        dataset_id: str,
    ) -> dict:
        """Return detailed dataset and column metadata."""

        record = self._resolve_dataset(
            dataset_id
        )

        dataframe = self.load_dataset(
            dataset_id
        )

        columns = []

        for column in dataframe.columns:

            series = dataframe[column]

            columns.append({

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

        return {

            "dataset_id": record["dataset_id"],

            "dataset_name": record["dataset_name"],

            "domain": record["domain"],

            "format": record["format"],

            "rows": int(
                len(dataframe)
            ),

            "columns": int(
                len(dataframe.columns)
            ),

            "file_size_bytes": int(
                record["file_size_bytes"]
            ),

            "last_modified": record["last_modified"],

            "column_metadata": columns,

            "described_at": utc_timestamp(),

        }

    # ========================================================
    # SCHEMA
    # ========================================================

    def get_dataset_schema(
        self,
        dataset_id: str,
    ) -> dict:
        """Return a compact schema description."""

        description = self.describe_dataset(
            dataset_id
        )

        return {

            "dataset_id": description["dataset_id"],

            "rows": description["rows"],

            "column_count": description["columns"],

            "columns": [
                {
                    "name": item["column"],
                    "dtype": item["dtype"],
                }
                for item in description["column_metadata"]
            ],

        }

    # ========================================================
    # INTEGRITY
    # ========================================================

    def verify_dataset(
        self,
        dataset_id: str,
    ) -> dict:
        """Verify file existence, containment, and SHA256 hash."""

        record = self._resolve_dataset(
            dataset_id
        )

        path = self._resolve_catalog_path(
            record["relative_path"]
        )

        try:

            stat = path.stat()

            file_hash = calculate_file_hash(
                path
            )

            return {

                "dataset_id": dataset_id,

                "status": "VERIFIED",

                "exists": True,

                "path_within_data_root": True,

                "file_size_bytes": int(
                    stat.st_size
                ),

                "sha256": file_hash,

                "verified_at": utc_timestamp(),

            }

        except Exception as exc:

            return {

                "dataset_id": dataset_id,

                "status": "FAILED",

                "exists": path.exists(),

                "path_within_data_root": False,

                "error": str(exc),

                "verified_at": utc_timestamp(),

            }

    # ========================================================
    # STATISTICS
    # ========================================================

    def get_catalog_statistics(self) -> dict:
        """Return dataset catalog statistics."""

        catalog = self.catalog

        if catalog.empty:

            return {

                "total_datasets": 0,

                "domains": {},

                "formats": {},

                "total_size_bytes": 0,

                "generated_at": utc_timestamp(),

            }

        return {

            "total_datasets": int(
                len(catalog)
            ),

            "domains": {
                str(key): int(value)
                for key, value in (
                    catalog["domain"]
                    .value_counts()
                    .to_dict()
                    .items()
                )
            },

            "formats": {
                str(key): int(value)
                for key, value in (
                    catalog["format"]
                    .value_counts()
                    .to_dict()
                    .items()
                )
            },

            "total_size_bytes": int(
                catalog["file_size_bytes"].sum()
            ),

            "generated_at": utc_timestamp(),

        }

    # ========================================================
    # CATALOG EXPORT
    # ========================================================

    def save_catalog(
        self,
        output_dir: Path = REPORT_DIR,
    ) -> tuple[Path, Path]:
        """Export catalog to CSV and JSON."""

        output_dir = Path(
            output_dir
        )

        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        csv_path = (
            output_dir
            / "unified_dataset_catalog.csv"
        )

        json_path = (
            output_dir
            / "unified_dataset_catalog.json"
        )

        export_catalog = self.catalog.drop(
            columns=[
                "absolute_path",
            ],
            errors="ignore",
        )

        temporary_csv = csv_path.with_name(
            csv_path.name + ".tmp"
        )

        export_catalog.to_csv(
            temporary_csv,
            index=False,
        )

        temporary_csv.replace(
            csv_path
        )

        records = export_catalog.to_dict(
            orient="records"
        )

        payload = {

            "catalog_version": "2.0",

            "generated_at": utc_timestamp(),

            "total_datasets": int(
                len(records)
            ),

            "datasets": records,

        }

        atomic_write_json(
            payload,
            json_path,
        )

        return csv_path, json_path

    # ========================================================
    # ACCESS REPORT
    # ========================================================

    def generate_access_report(self) -> dict:
        """Generate a summary of available processed datasets."""

        statistics = self.get_catalog_statistics()

        return {

            "report_name": (
                "INFRAWISE Unified Data Access Report"
            ),

            "generated_at": utc_timestamp(),

            "data_root": str(
                self.data_root
            ),

            "supported_formats": sorted(
                format_name.lstrip(".")
                for format_name in SUPPORTED_FORMATS
            ),

            "catalog_statistics": statistics,

            "domains": self.list_domains(),

            "security": {

                "path_containment_enabled": True,

                "symbolic_link_escape_rejected": True,

                "maximum_dataset_size_bytes": (
                    MAX_DATASET_SIZE_BYTES
                ),

            },

        }


# ============================================================
# MAIN
# ============================================================

def main():

    print(
        "\nINFRAWISE | UNIFIED DATA ACCESS LAYER"
    )

    print(
        "=" * 70
    )

    access = UnifiedDataAccess()

    catalog = access.list_datasets()

    print(
        f"Discovered datasets: {len(catalog)}"
    )

    if catalog.empty:

        raise RuntimeError(
            "No supported processed datasets were discovered."
        )

    print(
        "\nDATASETS BY DOMAIN:"
    )

    print(
        catalog.groupby("domain")
        .size()
        .to_string()
    )

    print(
        "\nFORMAT DISTRIBUTION:"
    )

    print(
        catalog.groupby("format")
        .size()
        .to_string()
    )

    print(
        "\nCATALOG STATISTICS:"
    )

    print(
        json.dumps(
            access.get_catalog_statistics(),
            indent=4,
        )
    )

    # --------------------------------------------------------
    # Save catalog
    # --------------------------------------------------------

    csv_path, json_path = (
        access.save_catalog()
    )

    # --------------------------------------------------------
    # Search
    # --------------------------------------------------------

    print(
        "\nSAMPLE DATASET SEARCH:"
    )

    results = access.search_datasets(
        "generation"
    )

    if results.empty:

        print(
            "No dataset matched 'generation'."
        )

    else:

        print(
            results[
                [
                    "dataset_id",
                    "format",
                    "file_size_bytes",
                ]
            ].head(10).to_string(
                index=False
            )
        )

        selected_id = results.iloc[0][
            "dataset_id"
        ]

        # ----------------------------------------------------
        # Load and describe
        # ----------------------------------------------------

        dataframe = access.load_dataset(
            selected_id
        )

        print(
            "\nSAMPLE DATASET LOAD:"
        )

        print(
            f"Dataset ID: {selected_id}"
        )

        print(
            f"Rows: {len(dataframe)}"
        )

        print(
            f"Columns: {len(dataframe.columns)}"
        )

        description = access.describe_dataset(
            selected_id
        )

        description_path = (
            REPORT_DIR
            / "sample_dataset_description.json"
        )

        atomic_write_json(
            description,
            description_path,
        )

        # ----------------------------------------------------
        # Integrity verification
        # ----------------------------------------------------

        integrity = access.verify_dataset(
            selected_id
        )

        integrity_path = (
            REPORT_DIR
            / "sample_dataset_integrity.json"
        )

        atomic_write_json(
            integrity,
            integrity_path,
        )

        print(
            f"Description: {description_path}"
        )

        print(
            f"Integrity: {integrity['status']}"
        )

    # --------------------------------------------------------
    # Access report
    # --------------------------------------------------------

    report = access.generate_access_report()

    report_path = (
        REPORT_DIR
        / "unified_data_access_report.json"
    )

    atomic_write_json(
        report,
        report_path,
    )

    print(
        "\nCATALOG FILES:"
    )

    print(
        csv_path
    )

    print(
        json_path
    )

    print(
        "\nACCESS REPORT:"
    )

    print(
        report_path
    )

    print(
        "\nSTATUS: SUCCESS"
    )


if __name__ == "__main__":
    main()
