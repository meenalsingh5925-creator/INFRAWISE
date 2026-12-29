
"""
INFRAWISE | UNIFIED DATA ACCESS VALIDATOR

Validates the unified dataset access layer.

Checks:
- Dataset catalog discovery
- Catalog schema
- India and global domain filtering
- Exact dataset loading
- CSV and Parquet support
- Dataset keyword search
- Ambiguous dataset protection
- Missing dataset protection
- Dataset metadata description
- Catalog refresh

This validator reads datasets but does not modify them.
"""

import json
import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from processing.unified_data_access import (
    UnifiedDataAccess,
    DatasetNotFoundError,
    AmbiguousDatasetError,
)


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = (
    ROOT / "data" / "reports" / "data_access"
)

JSON_REPORT = (
    REPORT_DIR / "unified_data_access_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "unified_data_access_validation.csv"
)

REQUIRED_CATALOG_COLUMNS = {
    "dataset_id",
    "domain",
}


# ============================================================
# REPORT EXPORT
# ============================================================

def atomic_write_json(data, output_path):
    """Write JSON output atomically."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".tmp",
            dir=output_path.parent,
            delete=False,
        ) as temporary_file:

            temporary_path = Path(
                temporary_file.name
            )

            json.dump(
                data,
                temporary_file,
                indent=4,
                ensure_ascii=False,
                allow_nan=False,
            )

        os.replace(
            temporary_path,
            output_path,
        )

    finally:
        if (
            temporary_path
            and temporary_path.exists()
        ):
            temporary_path.unlink()


def atomic_write_csv(dataframe, output_path):
    """Write CSV output atomically."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".tmp",
            dir=output_path.parent,
            delete=False,
        ) as temporary_file:

            temporary_path = Path(
                temporary_file.name
            )

            dataframe.to_csv(
                temporary_file,
                index=False,
            )

        os.replace(
            temporary_path,
            output_path,
        )

    finally:
        if (
            temporary_path
            and temporary_path.exists()
        ):
            temporary_path.unlink()


# ============================================================
# VALIDATION HELPERS
# ============================================================

def add_check(results, name, passed, details):
    """Add a structured validation result."""

    results.append({
        "check": name,
        "status": "PASS" if passed else "FAIL",
        "details": str(details),
    })


def safe_dataset_check(
    access,
    dataset_id,
    check_name,
    results,
    validator,
):
    """Load a dataset and validate its contents safely."""

    try:
        dataframe = access.load_dataset(dataset_id)

        passed, details = validator(dataframe)

        add_check(
            results,
            check_name,
            passed,
            details,
        )

        return dataframe

    except Exception as error:
        add_check(
            results,
            check_name,
            False,
            f"{type(error).__name__}: {error}",
        )

        return None


def validate_dataframe(dataframe):
    """Check basic dataset usability."""

    return (
        isinstance(dataframe, pd.DataFrame)
        and not dataframe.empty
        and len(dataframe.columns) > 0
    )


# ============================================================
# MAIN VALIDATION
# ============================================================

def main():
    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE | UNIFIED DATA ACCESS VALIDATION"
    )
    print("=" * 68)

    results = []

    try:
        access = UnifiedDataAccess()

    except Exception as error:
        add_check(
            results,
            "Unified data access initialization",
            False,
            f"{type(error).__name__}: {error}",
        )

        report = build_report(results)
        save_report(report)
        display_summary(report)

        raise SystemExit(
            "Unified data access initialization failed."
        )

    # --------------------------------------------------------
    # 1. Catalog discovery
    # --------------------------------------------------------

    catalog = access.catalog

    catalog_count = len(catalog)

    add_check(
        results,
        "Dataset catalog discovery",
        catalog_count > 0,
        f"{catalog_count} datasets discovered",
    )

    # --------------------------------------------------------
    # 2. Catalog schema
    # --------------------------------------------------------

    catalog_columns = set(catalog.columns)

    missing_columns = sorted(
        REQUIRED_CATALOG_COLUMNS - catalog_columns
    )

    add_check(
        results,
        "Catalog schema validation",
        not missing_columns,
        f"Missing columns={missing_columns}",
    )

    if missing_columns:
        report = build_report(results)
        save_report(report)
        display_summary(report)

        raise SystemExit(
            "Catalog schema is incompatible with this validator."
        )

    # --------------------------------------------------------
    # 3. India filtering
    # --------------------------------------------------------

    india = access.list_datasets("india")

    india_ok = (
        isinstance(india, pd.DataFrame)
        and not india.empty
        and india["domain"]
        .astype("string")
        .str.lower()
        .eq("india")
        .all()
    )

    add_check(
        results,
        "India domain filtering",
        india_ok,
        f"{len(india)} India datasets",
    )

    # --------------------------------------------------------
    # 4. Global filtering
    # --------------------------------------------------------

    global_data = access.list_datasets("global")

    global_ok = (
        isinstance(global_data, pd.DataFrame)
        and not global_data.empty
        and global_data["domain"]
        .astype("string")
        .str.lower()
        .eq("global")
        .all()
    )

    add_check(
        results,
        "Global domain filtering",
        global_ok,
        f"{len(global_data)} global datasets",
    )

    # --------------------------------------------------------
    # 5. India CSV loading
    # --------------------------------------------------------

    india_id = (
        "india/india_generation_cleaned.csv"
    )

    def india_validator(dataframe):
        valid = (
            validate_dataframe(dataframe)
            and "actual_generation" in dataframe.columns
        )

        return (
            valid,
            (
                f"{len(dataframe)} rows, "
                f"{len(dataframe.columns)} columns"
            ),
        )

    safe_dataset_check(
        access,
        india_id,
        "India CSV loading",
        results,
        india_validator,
    )

    # --------------------------------------------------------
    # 6. Global CSV loading
    # --------------------------------------------------------

    global_id = (
        "global/ember_analytics/"
        "ember_country_total_generation.csv"
    )

    def global_validator(dataframe):
        valid = validate_dataframe(dataframe)

        return (
            valid,
            (
                f"{len(dataframe)} rows, "
                f"{len(dataframe.columns)} columns"
            ),
        )

    safe_dataset_check(
        access,
        global_id,
        "Global CSV loading",
        results,
        global_validator,
    )

    # --------------------------------------------------------
    # 7. Parquet loading
    # --------------------------------------------------------

    parquet_id = (
        "global/ember_analytics/"
        "ember_global_cleaned.parquet"
    )

    def parquet_validator(dataframe):
        valid = validate_dataframe(dataframe)

        return (
            valid,
            (
                f"{len(dataframe)} rows, "
                f"{len(dataframe.columns)} columns"
            ),
        )

    safe_dataset_check(
        access,
        parquet_id,
        "Parquet loading",
        results,
        parquet_validator,
    )

    # --------------------------------------------------------
    # 8. Keyword search
    # --------------------------------------------------------

    try:
        search_results = access.search_datasets(
            "generation"
        )

        search_ok = (
            isinstance(search_results, pd.DataFrame)
            and not search_results.empty
        )

        add_check(
            results,
            "Dataset keyword search",
            search_ok,
            f"{len(search_results)} matching datasets",
        )

    except Exception as error:
        add_check(
            results,
            "Dataset keyword search",
            False,
            repr(error),
        )

    # --------------------------------------------------------
    # 9. Ambiguous filename protection
    # --------------------------------------------------------

    try:
        access.load_dataset(
            "ember_global_cleaned"
        )

        add_check(
            results,
            "Ambiguous filename rejection",
            False,
            "Ambiguous filename was unexpectedly accepted.",
        )

    except AmbiguousDatasetError:
        add_check(
            results,
            "Ambiguous filename rejection",
            True,
            "Ambiguous filename correctly rejected.",
        )

    except Exception as error:
        add_check(
            results,
            "Ambiguous filename rejection",
            False,
            repr(error),
        )

    # --------------------------------------------------------
    # 10. Missing dataset protection
    # --------------------------------------------------------

    try:
        access.load_dataset(
            "this_dataset_does_not_exist"
        )

        add_check(
            results,
            "Missing dataset rejection",
            False,
            "Nonexistent dataset was unexpectedly accepted.",
        )

    except DatasetNotFoundError:
        add_check(
            results,
            "Missing dataset rejection",
            True,
            "Missing dataset correctly rejected.",
        )

    except Exception as error:
        add_check(
            results,
            "Missing dataset rejection",
            False,
            repr(error),
        )

    # --------------------------------------------------------
    # 11. Dataset description
    # --------------------------------------------------------

    try:
        description = access.describe_dataset(
            india_id
        )

        description_ok = (
            description.get("rows", 0) > 0
            and description.get("columns", 0) > 0
            and len(
                description.get(
                    "column_metadata",
                    [],
                )
            ) > 0
        )

        add_check(
            results,
            "Dataset metadata description",
            description_ok,
            (
                f"{description.get('rows', 0)} rows; "
                f"{description.get('columns', 0)} columns"
            ),
        )

    except Exception as error:
        add_check(
            results,
            "Dataset metadata description",
            False,
            repr(error),
        )

    # --------------------------------------------------------
    # 12. Catalog refresh
    # --------------------------------------------------------

    try:
        refreshed = access.refresh()

        add_check(
            results,
            "Catalog refresh",
            len(refreshed) > 0,
            f"{len(refreshed)} datasets after refresh",
        )

    except Exception as error:
        add_check(
            results,
            "Catalog refresh",
            False,
            repr(error),
        )

    # --------------------------------------------------------
    # Final report
    # --------------------------------------------------------

    report = build_report(results)

    save_report(report)

    display_summary(report)

    if report["failed"] > 0:
        raise SystemExit(
            "UNIFIED DATA ACCESS VALIDATION FAILED"
        )

    print("\nUNIFIED DATA ACCESS VALIDATOR READY")


# ============================================================
# REPORT BUILDING
# ============================================================

def build_report(results):
    """Build the machine-readable audit summary."""

    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed = len(results) - passed

    return {
        "project": "INFRAWISE",
        "module": "Unified Data Access Validator",
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_checks": len(results),
        "passed": passed,
        "failed": failed,
        "status": (
            "PASS"
            if failed == 0
            else "FAIL"
        ),
        "checks": results,
    }


def save_report(report):
    """Save JSON and CSV validation reports."""

    atomic_write_json(
        report,
        JSON_REPORT,
    )

    atomic_write_csv(
        pd.DataFrame(report["checks"]),
        CSV_REPORT,
    )


def display_summary(report):
    """Display the final validation summary."""

    print("\n" + "=" * 68)
    print("VALIDATION SUMMARY")
    print("=" * 68)

    print("Total checks:", report["total_checks"])
    print("Passed:", report["passed"])
    print("Failed:", report["failed"])
    print("Status:", report["status"])

    print("\nREPORTS")
    print(JSON_REPORT)
    print(CSV_REPORT)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
