
"""
INFRAWISE | DATASET CLASSIFICATION VALIDATOR

Validates the output of the dataset classification engine.

Checks:
- Input artifact availability
- Required columns
- Catalog/classification record counts
- Dataset ID uniqueness
- Exact dataset ID reconciliation
- Classification completeness
- Relative path completeness
- Classification method consistency
- Metric contract classification
- Classification category coverage

Exports CSV and JSON audit reports.
"""

from pathlib import Path
from datetime import datetime, timezone
import json
import os
import tempfile

import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

CATALOG = (
    ROOT
    / "data/reports/data_access/unified_dataset_catalog.csv"
)

CLASSIFICATION = (
    ROOT
    / "data/reports/dataset_classification/dataset_classification.csv"
)

REPORT_DIR = (
    ROOT
    / "data/reports/dataset_classification_validation"
)

CSV_REPORT = (
    REPORT_DIR
    / "dataset_classification_validation.csv"
)

JSON_REPORT = (
    REPORT_DIR
    / "dataset_classification_validation.json"
)

CLASSIFICATION_METHOD = "PATH_RULE_BASED_PROVISIONAL"

REQUIRED_CATALOG_COLUMNS = {
    "dataset_id",
}

REQUIRED_CLASSIFICATION_COLUMNS = {
    "dataset_id",
    "dataset_class",
    "relative_path",
    "classification_method",
}

EXPECTED_METRIC_CONTRACT_IDS = {
    "india/metric_contracts/india_metric_contract_registry.csv",
    "india/metric_contracts/india_metric_integration_restrictions.csv",
}


# ============================================================
# EXPORT HELPERS
# ============================================================

def atomic_write_csv(dataframe, output_path):
    """Write a CSV report atomically."""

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


def atomic_write_json(data, output_path):
    """Write a JSON report atomically."""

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


# ============================================================
# CHECK HELPERS
# ============================================================

def add_check(checks, name, passed, details):
    """Append a structured validation check."""

    checks.append({
        "check": name,
        "status": "PASS" if passed else "FAIL",
        "details": str(details),
    })


def check_required_columns(dataframe, required):
    """Return missing required columns."""

    return sorted(
        required - set(dataframe.columns)
    )


def normalized_ids(series):
    """Return normalized dataset IDs."""

    return (
        series.astype("string")
        .str.strip()
    )


# ============================================================
# VALIDATION
# ============================================================

def validate_classification(
    catalog: pd.DataFrame,
    classified: pd.DataFrame,
) -> list:
    """Run all dataset classification validation checks."""

    checks = []

    # --------------------------------------------------------
    # 1. Schema validation
    # --------------------------------------------------------

    missing_catalog_columns = check_required_columns(
        catalog,
        REQUIRED_CATALOG_COLUMNS,
    )

    missing_classification_columns = check_required_columns(
        classified,
        REQUIRED_CLASSIFICATION_COLUMNS,
    )

    add_check(
        checks,
        "Catalog schema available",
        not missing_catalog_columns,
        f"Missing={missing_catalog_columns}",
    )

    add_check(
        checks,
        "Classification schema available",
        not missing_classification_columns,
        f"Missing={missing_classification_columns}",
    )

    # Stop dependent checks if required columns are missing.
    if (
        missing_catalog_columns
        or missing_classification_columns
    ):
        return checks

    # --------------------------------------------------------
    # 2. Dataset count
    # --------------------------------------------------------

    add_check(
        checks,
        "Catalog dataset count preserved",
        len(catalog) == len(classified),
        (
            f"Catalog={len(catalog)}, "
            f"Classified={len(classified)}"
        ),
    )

    # --------------------------------------------------------
    # 3. ID normalization
    # --------------------------------------------------------

    catalog_ids = normalized_ids(
        catalog["dataset_id"]
    )

    classified_ids = normalized_ids(
        classified["dataset_id"]
    )

    catalog_missing_ids = int(
        catalog_ids.isna().sum()
        + catalog_ids.eq("").sum()
    )

    classified_missing_ids = int(
        classified_ids.isna().sum()
        + classified_ids.eq("").sum()
    )

    add_check(
        checks,
        "Catalog dataset IDs present",
        catalog_missing_ids == 0,
        f"Missing or blank={catalog_missing_ids}",
    )

    add_check(
        checks,
        "Classification dataset IDs present",
        classified_missing_ids == 0,
        f"Missing or blank={classified_missing_ids}",
    )

    # --------------------------------------------------------
    # 4. Duplicate IDs
    # --------------------------------------------------------

    duplicate_ids = int(
        classified_ids.duplicated().sum()
    )

    add_check(
        checks,
        "Dataset IDs unique",
        duplicate_ids == 0,
        (
            f"Unique IDs={classified_ids.nunique()}, "
            f"Duplicates={duplicate_ids}"
        ),
    )

    # --------------------------------------------------------
    # 5. Exact ID reconciliation
    # --------------------------------------------------------

    expected_ids = set(
        catalog_ids.dropna()
    )

    actual_ids = set(
        classified_ids.dropna()
    )

    missing_ids = sorted(
        expected_ids - actual_ids
    )

    extra_ids = sorted(
        actual_ids - expected_ids
    )

    add_check(
        checks,
        "Catalog and classification IDs match",
        not missing_ids and not extra_ids,
        (
            f"Missing={len(missing_ids)}, "
            f"Extra={len(extra_ids)}"
        ),
    )

    # --------------------------------------------------------
    # 6. Classification completeness
    # --------------------------------------------------------

    classes = (
        classified["dataset_class"]
        .astype("string")
        .str.strip()
    )

    missing_classes = int(
        (
            classes.isna()
            | classes.eq("")
        ).sum()
    )

    add_check(
        checks,
        "No missing classifications",
        missing_classes == 0,
        f"Missing={missing_classes}",
    )

    # --------------------------------------------------------
    # 7. Relative paths
    # --------------------------------------------------------

    paths = (
        classified["relative_path"]
        .astype("string")
        .str.strip()
    )

    missing_paths = int(
        (
            paths.isna()
            | paths.eq("")
        ).sum()
    )

    add_check(
        checks,
        "No missing dataset paths",
        missing_paths == 0,
        f"Missing={missing_paths}",
    )

    # --------------------------------------------------------
    # 8. Classification method
    # --------------------------------------------------------

    methods = (
        classified["classification_method"]
        .astype("string")
        .str.strip()
    )

    method_consistent = bool(
        methods.notna().all()
        and methods.eq(CLASSIFICATION_METHOD).all()
    )

    add_check(
        checks,
        "Classification method documented",
        method_consistent,
        (
            "All records must identify "
            f"{CLASSIFICATION_METHOD}."
        ),
    )

    # --------------------------------------------------------
    # 9. Classification category coverage
    # --------------------------------------------------------

    category_count = int(
        classes.dropna().nunique()
    )

    add_check(
        checks,
        "At least one classification category",
        category_count >= 1,
        f"Categories={category_count}",
    )

    # --------------------------------------------------------
    # 10. Metric contract datasets
    # --------------------------------------------------------

    contract_mask = (
        classes.str.upper()
        == "METRIC_CONTRACTS"
    )

    actual_contracts = set(
        classified.loc[
            contract_mask.fillna(False),
            "dataset_id",
        ]
        .astype("string")
        .str.strip()
        .dropna()
    )

    missing_contracts = sorted(
        EXPECTED_METRIC_CONTRACT_IDS
        - actual_contracts
    )

    add_check(
        checks,
        "Both metric contract datasets classified",
        not missing_contracts,
        (
            f"Found={sorted(actual_contracts & EXPECTED_METRIC_CONTRACT_IDS)}, "
            f"Missing={missing_contracts}"
        ),
    )

    # --------------------------------------------------------
    # 11. Classification distribution
    # --------------------------------------------------------

    distribution = classes.value_counts(
        dropna=True
    )

    add_check(
        checks,
        "Classification distribution available",
        not distribution.empty,
        f"Categories={len(distribution)}",
    )

    return checks


# ============================================================
# REPORT
# ============================================================

def build_summary(checks):
    """Build the final validation report."""

    result = pd.DataFrame(checks)

    total = len(result)

    passed = int(
        (result["status"] == "PASS").sum()
    )

    failed = total - passed

    return {
        "project": "INFRAWISE",
        "module": "DATASET_CLASSIFICATION_VALIDATOR",
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_checks": total,
        "passed": passed,
        "failed": failed,
        "status": (
            "PASS"
            if failed == 0
            else "FAIL"
        ),
        "checks": checks,
    }


# ============================================================
# MAIN
# ============================================================

def main():
    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE | DATASET CLASSIFICATION VALIDATION"
    )
    print("=" * 65)

    missing_files = [
        str(path)
        for path in [CATALOG, CLASSIFICATION]
        if not path.is_file()
    ]

    if missing_files:
        for path in missing_files:
            print("MISSING INPUT:", path)

        raise FileNotFoundError(
            "Required classification input files are missing."
        )

    catalog = pd.read_csv(CATALOG)
    classified = pd.read_csv(CLASSIFICATION)

    checks = validate_classification(
        catalog,
        classified,
    )

    result = pd.DataFrame(checks)
    summary = build_summary(checks)

    atomic_write_csv(
        result,
        CSV_REPORT,
    )

    atomic_write_json(
        summary,
        JSON_REPORT,
    )

    print(result.to_string(index=False))

    print("\nVALIDATION SUMMARY")
    print("-" * 65)

    print("Total checks:", summary["total_checks"])
    print("Passed:", summary["passed"])
    print("Failed:", summary["failed"])
    print("Status:", summary["status"])

    print("\nREPORTS")
    print(CSV_REPORT)
    print(JSON_REPORT)

    if summary["failed"]:
        raise SystemExit(
            "Dataset classification validation failed."
        )

    print("\nDATASET CLASSIFICATION VALIDATOR READY")


if __name__ == "__main__":
    main()
