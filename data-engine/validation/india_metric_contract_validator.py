
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import pandas as pd


# ============================================================
# INFRAWISE | INDIA METRIC CONTRACT VALIDATOR V2
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

REGISTRY_DIR = (
    ROOT
    / "data"
    / "processed"
    / "india"
    / "metric_contracts"
)

REGISTRY_FILE = (
    REGISTRY_DIR
    / "india_metric_contract_registry.csv"
)

RESTRICTIONS_FILE = (
    REGISTRY_DIR
    / "india_metric_integration_restrictions.csv"
)

JSON_FILE = (
    REGISTRY_DIR
    / "india_metric_contract_registry.json"
)

REPORT_DIR = (
    ROOT
    / "data"
    / "reports"
    / "india_contract_validation"
)

MODULE_VERSION = "2.0.0"

REQUIRED_METRIC_COLUMNS = [
    "metric_id",
    "definition",
    "source_dataset",
    "source_file",
    "source_column",
    "unit",
    "unit_status",
    "frequency",
    "time_coverage",
    "geographic_level",
    "dimensions",
    "data_type",
    "aggregation_semantics",
    "quality_status",
    "numeric_integration_status",
    "limitations",
]

REQUIRED_RESTRICTION_COLUMNS = [
    "metric_a",
    "metric_b",
    "numeric_integration_allowed",
]

EXPECTED_RESTRICTIONS = {
    ("actual_generation", "energy_requirement"),
    ("actual_generation", "energy_supplied"),
    ("installed_capacity", "peak_demand"),
}

ALLOWED_UNIT_STATUSES = {
    "VERIFIED",
    "UNVERIFIED",
    "PARTIALLY_VERIFIED",
    "PENDING",
}

ALLOWED_INTEGRATION_STATUSES = {
    "APPROVED",
    "BLOCKED",
    "RESTRICTED",
    "PENDING",
}


# ============================================================
# ATOMIC EXPORTS
# ============================================================

def atomic_save_json(data, path):

    temporary = path.with_name(
        path.stem + ".tmp" + path.suffix
    )

    with open(
        temporary,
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

    os.replace(
        temporary,
        path,
    )


def atomic_save_csv(dataframe, path):

    temporary = path.with_name(
        path.stem + ".tmp" + path.suffix
    )

    dataframe.to_csv(
        temporary,
        index=False,
    )

    os.replace(
        temporary,
        path,
    )


# ============================================================
# NORMALIZATION UTILITIES
# ============================================================

def normalize_text(series):

    return (
        series
        .astype("string")
        .str.strip()
    )


def normalize_pair(value_a, value_b):

    return (
        str(value_a).strip(),
        str(value_b).strip(),
    )


def is_boolean_false(value):

    if isinstance(value, bool):
        return value is False

    if isinstance(value, (int, float)):
        return value == 0

    return str(value).strip().lower() in {
        "false",
        "0",
        "no",
    }


# ============================================================
# VALIDATION PIPELINE
# ============================================================

def main():

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    checks = []

    def record(name, passed, details, severity="ERROR"):

        item = {

            "check": name,

            "status": (
                "PASS" if passed else "FAIL"
            ),

            "severity": severity,

            "details": str(details),

        }

        checks.append(item)

        print(
            f"[{item['status']}] "
            f"{name} | {details}"
        )

    print(
        "\nINFRAWISE | INDIA METRIC CONTRACT VALIDATOR V2"
    )

    print("=" * 72)

    # ========================================================
    # 1. FILE EXISTENCE
    # ========================================================

    required_files = [
        REGISTRY_FILE,
        RESTRICTIONS_FILE,
        JSON_FILE,
    ]

    missing_files = [
        str(path)
        for path in required_files
        if not path.exists()
    ]

    files_exist = len(missing_files) == 0

    record(
        "Required registry files exist",
        files_exist,
        (
            "All three registry files are available."
            if files_exist
            else f"Missing files: {missing_files}"
        ),
    )

    if not files_exist:

        raise FileNotFoundError(
            "Metric contract registry files are missing: "
            + ", ".join(missing_files)
        )

    # ========================================================
    # 2. LOAD FILES
    # ========================================================

    metrics = pd.read_csv(
        REGISTRY_FILE,
        dtype="string",
    )

    restrictions = pd.read_csv(
        RESTRICTIONS_FILE,
        dtype="string",
    )

    with open(
        JSON_FILE,
        "r",
        encoding="utf-8",
    ) as file:

        json_data = json.load(file)

    if not isinstance(json_data, dict):

        raise ValueError(
            "Metric contract JSON root must be an object."
        )

    record(
        "Registry files loaded",
        True,
        (
            f"Metrics: {len(metrics)}, "
            f"restrictions: {len(restrictions)}"
        ),
    )

    # ========================================================
    # 3. REQUIRED SCHEMA
    # ========================================================

    missing_metric_columns = [
        column
        for column in REQUIRED_METRIC_COLUMNS
        if column not in metrics.columns
    ]

    missing_restriction_columns = [
        column
        for column in REQUIRED_RESTRICTION_COLUMNS
        if column not in restrictions.columns
    ]

    record(
        "Metric registry schema",
        not missing_metric_columns,
        f"Missing columns: {missing_metric_columns}",
    )

    record(
        "Restriction registry schema",
        not missing_restriction_columns,
        f"Missing columns: {missing_restriction_columns}",
    )

    if (
        missing_metric_columns
        or missing_restriction_columns
    ):

        raise ValueError(
            "Registry schema validation failed."
        )

    # ========================================================
    # 4. METRIC IDENTIFIERS
    # ========================================================

    metrics["metric_id"] = normalize_text(
        metrics["metric_id"]
    )

    missing_ids = int(
        metrics["metric_id"].isna().sum()
    )

    duplicate_ids = int(
        metrics["metric_id"].duplicated(
            keep=False
        ).sum()
    )

    unique_ids = (
        missing_ids == 0
        and duplicate_ids == 0
        and len(metrics) > 0
    )

    record(
        "Metric IDs are present and unique",
        unique_ids,
        (
            f"Records: {len(metrics)}, "
            f"missing IDs: {missing_ids}, "
            f"duplicate rows: {duplicate_ids}"
        ),
    )

    # ========================================================
    # 5. REQUIRED METADATA VALUES
    # ========================================================

    required_values = [
        column
        for column in REQUIRED_METRIC_COLUMNS
        if column not in {
            "metric_id",
            "dimensions",
        }
    ]

    missing_values = {}

    for column in required_values:

        normalized = normalize_text(
            metrics[column]
        )

        invalid = (
            normalized.isna()
            | normalized.eq("")
        )

        if invalid.any():

            missing_values[column] = int(
                invalid.sum()
            )

    record(
        "Required metadata values populated",
        not missing_values,
        f"Missing or blank values: {missing_values}",
    )

    # ========================================================
    # 6. UNIT STATUS VALIDATION
    # ========================================================

    metrics["unit_status"] = (
        normalize_text(metrics["unit_status"])
        .str.upper()
    )

    invalid_unit_status = ~metrics[
        "unit_status"
    ].isin(ALLOWED_UNIT_STATUSES)

    record(
        "Unit status values are recognized",
        not invalid_unit_status.any(),
        (
            f"Invalid rows: "
            f"{int(invalid_unit_status.sum())}"
        ),
    )

    unknown_unit_rows = metrics[
        metrics["unit"]
        .astype("string")
        .str.strip()
        .str.lower()
        .isin({"unknown", "not known", "unspecified"})
    ]

    unknown_units_consistent = (
        unknown_unit_rows["unit_status"]
        .eq("UNVERIFIED")
        .all()
    )

    record(
        "Unknown units remain unverified",
        unknown_units_consistent,
        (
            f"Unknown-unit records: "
            f"{len(unknown_unit_rows)}"
        ),
    )

    # ========================================================
    # 7. NUMERIC INTEGRATION STATUS
    # ========================================================

    metrics["numeric_integration_status"] = (
        normalize_text(
            metrics["numeric_integration_status"]
        )
        .str.upper()
    )

    invalid_integration_status = ~metrics[
        "numeric_integration_status"
    ].isin(ALLOWED_INTEGRATION_STATUSES)

    record(
        "Integration status values are recognized",
        not invalid_integration_status.any(),
        (
            f"Invalid rows: "
            f"{int(invalid_integration_status.sum())}"
        ),
    )

    unverified_approved = metrics[
        (
            metrics["unit_status"] != "VERIFIED"
        )
        & (
            metrics["numeric_integration_status"]
            == "APPROVED"
        )
    ]

    record(
        "Unverified metrics are not approved",
        unverified_approved.empty,
        (
            f"Invalid approvals: "
            f"{len(unverified_approved)}"
        ),
    )

    # ========================================================
    # 8. RESTRICTION SCHEMA AND NORMALIZATION
    # ========================================================

    restrictions["metric_a"] = normalize_text(
        restrictions["metric_a"]
    )

    restrictions["metric_b"] = normalize_text(
        restrictions["metric_b"]
    )

    restriction_pairs = {
        normalize_pair(a, b)
        for a, b in zip(
            restrictions["metric_a"],
            restrictions["metric_b"],
        )
    }

    reverse_pairs = {
        (b, a)
        for a, b in restriction_pairs
    }

    all_expected_present = (
        EXPECTED_RESTRICTIONS.issubset(
            restriction_pairs | reverse_pairs
        )
    )

    record(
        "Expected comparison restrictions exist",
        all_expected_present,
        (
            f"Expected: {len(EXPECTED_RESTRICTIONS)}, "
            f"found: {len(restriction_pairs)}"
        ),
    )

    # ========================================================
    # 9. RESTRICTION VALUES MUST BE FALSE
    # ========================================================

    blocked_values = restrictions[
        "numeric_integration_allowed"
    ].map(is_boolean_false)

    all_comparisons_blocked = (
        len(restrictions) == len(EXPECTED_RESTRICTIONS)
        and bool(blocked_values.all())
        and len(restriction_pairs) == len(restrictions)
    )

    record(
        "All registered cross-source comparisons blocked",
        all_comparisons_blocked,
        (
            f"Blocked: {int(blocked_values.sum())}/"
            f"{len(restrictions)}"
        ),
    )

    # ========================================================
    # 10. RESTRICTION REFERENCES
    # ========================================================

    registered_ids = set(
        metrics["metric_id"].dropna().tolist()
    )

    restriction_references = (
        set(restrictions["metric_a"].dropna())
        | set(restrictions["metric_b"].dropna())
    )

    unknown_references = (
        restriction_references - registered_ids
    )

    record(
        "Restriction references exist in metric registry",
        not unknown_references,
        f"Unknown metric references: {sorted(unknown_references)}",
    )

    # ========================================================
    # 11. JSON REGISTRY CONSISTENCY
    # ========================================================

    json_metrics = json_data.get(
        "metrics",
        [],
    )

    if not isinstance(json_metrics, list):
        json_metrics = []

    json_metric_ids = {

        str(item.get("metric_id")).strip()

        for item in json_metrics

        if isinstance(item, dict)
        and item.get("metric_id") is not None

    }

    csv_metric_ids = set(
        metrics["metric_id"].dropna().tolist()
    )

    json_consistent = (
        json_metric_ids == csv_metric_ids
        and json_data.get("metric_count") == len(metrics)
        and json_data.get(
            "numeric_cross_source_integrations_approved"
        ) == 0
    )

    record(
        "JSON and CSV registry consistency",
        json_consistent,
        (
            f"CSV IDs: {len(csv_metric_ids)}, "
            f"JSON IDs: {len(json_metric_ids)}, "
            f"JSON count: {json_data.get('metric_count')}"
        ),
    )

    # ========================================================
    # 12. JSON RESTRICTION CONSISTENCY
    # ========================================================

    json_restrictions = json_data.get(
        "integration_restrictions",
        [],
    )

    if not isinstance(json_restrictions, list):
        json_restrictions = []

    json_pairs = set()

    for item in json_restrictions:

        if not isinstance(item, dict):
            continue

        if (
            item.get("metric_a") is not None
            and item.get("metric_b") is not None
        ):

            json_pairs.add(
                normalize_pair(
                    item["metric_a"],
                    item["metric_b"],
                )
            )

    csv_json_restrictions_match = (
        json_pairs == restriction_pairs
        and len(json_restrictions) == len(restrictions)
    )

    record(
        "JSON and CSV restriction consistency",
        csv_json_restrictions_match,
        (
            f"CSV restrictions: {len(restrictions)}, "
            f"JSON restrictions: {len(json_restrictions)}"
        ),
    )

    # ========================================================
    # 13. CONTRACT VERSION
    # ========================================================

    registry_version = json_data.get(
        "registry_version"
    )

    contract_versions_present = (
        "contract_version" in metrics.columns
    )

    if contract_versions_present:

        missing_contract_versions = int(
            (
                normalize_text(
                    metrics["contract_version"]
                ).isna()
                |
                normalize_text(
                    metrics["contract_version"]
                ).eq("")
            ).sum()
        )

    else:

        missing_contract_versions = len(metrics)

    version_valid = (
        registry_version is not None
        and missing_contract_versions == 0
    )

    record(
        "Registry and contract versions populated",
        version_valid,
        (
            f"Registry version: {registry_version}, "
            f"missing contract versions: "
            f"{missing_contract_versions}"
        ),
    )

    # ========================================================
    # 14. FINAL REPORT
    # ========================================================

    passed = sum(
        item["status"] == "PASS"
        for item in checks
    )

    failed = len(checks) - passed

    report = {

        "project": "INFRAWISE",

        "module": "India Metric Contract Validator",

        "module_version": MODULE_VERSION,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "total_checks": len(checks),

        "passed": passed,

        "failed": failed,

        "metric_count": int(len(metrics)),

        "restriction_count": int(len(restrictions)),

        "numeric_cross_source_integrations_approved": 0,

        "registry_file": REGISTRY_FILE.name,

        "restriction_file": RESTRICTIONS_FILE.name,

        "json_registry_file": JSON_FILE.name,

        "status": (
            "PASS" if failed == 0 else "FAIL"
        ),

        "checks": checks,

        "limitations": [

            "Validation checks registry metadata, not the correctness of source measurements.",

            "Unit verification requires independent source documentation.",

            "A passing registry does not establish numerical comparability.",

            "Blocked comparisons must remain blocked until their contracts are formally reviewed.",

        ],

    }

    json_report = (
        REPORT_DIR
        / "india_metric_contract_validation.json"
    )

    csv_report = (
        REPORT_DIR
        / "india_metric_contract_validation.csv"
    )

    atomic_save_json(
        report,
        json_report,
    )

    atomic_save_csv(
        pd.DataFrame(checks),
        csv_report,
    )

    # ========================================================
    # TERMINAL SUMMARY
    # ========================================================

    print("\n" + "=" * 72)

    print(
        "INDIA METRIC CONTRACT VALIDATION SUMMARY"
    )

    print("=" * 72)

    print(
        f"Total checks: {len(checks)}"
    )

    print(
        f"Passed: {passed}"
    )

    print(
        f"Failed: {failed}"
    )

    print(
        f"Metrics: {len(metrics)}"
    )

    print(
        f"Restrictions: {len(restrictions)}"
    )

    print(
        "Approved numeric cross-source integrations: 0"
    )

    print(
        f"Status: {report['status']}"
    )

    print(
        f"JSON report: {json_report}"
    )

    print(
        f"CSV report: {csv_report}"
    )

    if failed:

        raise SystemExit(
            "METRIC CONTRACT VALIDATION FAILED"
        )

    print(
        "\nMETRIC CONTRACT VALIDATION SUCCESSFUL"
    )


if __name__ == "__main__":
    main()
