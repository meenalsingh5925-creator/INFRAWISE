
"""
INFRAWISE | DATA QUALITY API VALIDATOR

Validates:
- API overview
- Report catalog
- Dataset provenance
- Data inventory
- Seven JSON reports
- Three CSV tables
- CSV metadata
- Pagination
- Invalid report handling
- Invalid table handling

Produces JSON and CSV validation reports.
"""

import json
import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path

import requests
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

BASE_URL = os.getenv(
    "INFRAWISE_API_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

TIMEOUT = 30

REPORT_DIR = (
    ROOT / "data" / "reports"
    / "data_quality_api_validation"
)

JSON_REPORT = (
    REPORT_DIR / "data_quality_api_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "data_quality_api_validation.csv"
)

EXPECTED_JSON_REPORTS = [
    "global_carbon_quality",
    "global_ember_quality",
    "india_demand_supply_quality",
    "india_demand_supply_audit",
    "india_supply_anomaly_audit",
    "india_generation_quality",
    "india_integration_audit",
]

EXPECTED_CSV_TABLES = [
    "india_data_quality_anomalies",
    "india_risk_data_quality",
    "india_metric_compatibility",
]


# ============================================================
# RESULT MANAGEMENT
# ============================================================

def check(results, name, condition, details=""):
    """Record one validation result."""

    status = "PASS" if condition else "FAIL"

    results.append({
        "test": name,
        "status": status,
        "details": str(details),
    })

    print(
        f"[{status}] {name} | {details}"
    )


# ============================================================
# HTTP HELPERS
# ============================================================

def get_response(session, path, params=None):
    """Perform a GET request safely."""

    return session.get(
        f"{BASE_URL}{path}",
        params=params,
        timeout=TIMEOUT,
    )


def parse_json(response):
    """Safely decode a JSON response."""

    try:
        data = response.json()

        return (
            data
            if isinstance(data, dict)
            else {}
        )

    except (ValueError, TypeError):
        return {}


# ============================================================
# ATOMIC REPORT EXPORT
# ============================================================

def atomic_write_json(data, output_path):
    """Write JSON report atomically."""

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
    """Write CSV report atomically."""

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
# MAIN VALIDATION
# ============================================================

def main():

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    results = []

    print("=" * 68)
    print("INFRAWISE DATA QUALITY API VALIDATION")
    print("=" * 68)

    try:
        with requests.Session() as session:

            # ------------------------------------------------
            # 1. API overview
            # ------------------------------------------------

            try:
                response = get_response(
                    session,
                    "/api/data-quality/",
                )

                data = parse_json(response)

                json_available = (
                    data.get("json_reports", {})
                    .get("available")
                )

                csv_available = (
                    data.get("csv_reports", {})
                    .get("available")
                )

                check(
                    results,
                    "API overview",
                    (
                        response.status_code == 200
                        and json_available == 7
                        and csv_available == 3
                    ),
                    (
                        f"HTTP {response.status_code}; "
                        f"JSON={json_available}; "
                        f"CSV={csv_available}"
                    ),
                )

            except Exception as error:
                check(
                    results,
                    "API overview",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 2. Report catalog
            # ------------------------------------------------

            try:
                response = get_response(
                    session,
                    "/api/data-quality/catalog",
                )

                data = parse_json(response)

                check(
                    results,
                    "Report catalog",
                    (
                        response.status_code == 200
                        and data.get("total_registered") == 10
                    ),
                    (
                        f"HTTP {response.status_code}; "
                        f"registered={data.get('total_registered')}"
                    ),
                )

            except Exception as error:
                check(
                    results,
                    "Report catalog",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 3. Provenance
            # ------------------------------------------------

            try:
                response = get_response(
                    session,
                    "/api/data-quality/provenance",
                )

                data = parse_json(response)

                records = data.get(
                    "records",
                    [],
                )

                if not isinstance(records, list):
                    records = []

                valid_hashes = all(
                    isinstance(item, dict)
                    and item.get("sha256")
                    and item.get("source_id")
                    for item in records
                )

                check(
                    results,
                    "Provenance records",
                    (
                        response.status_code == 200
                        and data.get("total_records", 0) > 0
                        and valid_hashes
                    ),
                    (
                        f"HTTP {response.status_code}; "
                        f"records={len(records)}; "
                        "hashes checked"
                    ),
                )

            except Exception as error:
                check(
                    results,
                    "Provenance records",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 4. Inventory
            # ------------------------------------------------

            try:
                response = get_response(
                    session,
                    "/api/data-quality/inventory",
                )

                data = parse_json(response)

                inventory_records = data.get(
                    "records",
                    [],
                )

                check(
                    results,
                    "Inventory response",
                    (
                        response.status_code == 200
                        and isinstance(inventory_records, list)
                        and data.get("status") in {
                            "EMPTY",
                            "AVAILABLE",
                        }
                    ),
                    (
                        f"HTTP {response.status_code}; "
                        f"status={data.get('status')}; "
                        f"records={len(inventory_records) if isinstance(inventory_records, list) else 'invalid'}"
                    ),
                )

            except Exception as error:
                check(
                    results,
                    "Inventory response",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 5-11. Seven JSON reports
            # ------------------------------------------------

            for report_name in EXPECTED_JSON_REPORTS:

                try:
                    response = get_response(
                        session,
                        (
                            "/api/data-quality/reports/"
                            f"{report_name}"
                        ),
                    )

                    data = parse_json(response)

                    check(
                        results,
                        f"JSON report: {report_name}",
                        (
                            response.status_code == 200
                            and isinstance(data, dict)
                            and len(data) > 0
                        ),
                        (
                            f"HTTP {response.status_code}; "
                            f"fields={len(data)}"
                        ),
                    )

                except Exception as error:
                    check(
                        results,
                        f"JSON report: {report_name}",
                        False,
                        repr(error),
                    )

            # ------------------------------------------------
            # 12-14. Three CSV tables
            # ------------------------------------------------

            for dataset_name in EXPECTED_CSV_TABLES:

                try:
                    response = get_response(
                        session,
                        (
                            "/api/data-quality/tables/"
                            f"{dataset_name}"
                        ),
                        {
                            "limit": 5,
                        },
                    )

                    data = parse_json(response)

                    records = data.get(
                        "records",
                        [],
                    )

                    columns = data.get(
                        "columns",
                        [],
                    )

                    if not isinstance(records, list):
                        records = []

                    if not isinstance(columns, list):
                        columns = []

                    check(
                        results,
                        f"CSV table: {dataset_name}",
                        (
                            response.status_code == 200
                            and len(columns) > 0
                            and len(records) <= 5
                            and "columns" in data
                            and "records" in data
                        ),
                        (
                            f"HTTP {response.status_code}; "
                            f"returned={len(records)}; "
                            f"columns={len(columns)}"
                        ),
                    )

                except Exception as error:
                    check(
                        results,
                        f"CSV table: {dataset_name}",
                        False,
                        repr(error),
                    )

            # ------------------------------------------------
            # 15. CSV metadata
            # ------------------------------------------------

            try:
                response = get_response(
                    session,
                    (
                        "/api/data-quality/tables/"
                        "india_metric_compatibility/metadata"
                    ),
                )

                data = parse_json(response)

                check(
                    results,
                    "CSV metadata",
                    (
                        response.status_code == 200
                        and data.get("column_count", 0) > 0
                    ),
                    (
                        f"HTTP {response.status_code}; "
                        f"columns={data.get('column_count')}"
                    ),
                )

            except Exception as error:
                check(
                    results,
                    "CSV metadata",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 16. Pagination
            # ------------------------------------------------

            try:
                response = get_response(
                    session,
                    (
                        "/api/data-quality/tables/"
                        "india_metric_compatibility"
                    ),
                    {
                        "limit": 2,
                        "offset": 1,
                    },
                )

                data = parse_json(response)

                records = data.get(
                    "records",
                    [],
                )

                if not isinstance(records, list):
                    records = []

                check(
                    results,
                    "CSV pagination",
                    (
                        response.status_code == 200
                        and len(records) <= 2
                        and data.get("limit") == 2
                        and data.get("offset") == 1
                    ),
                    (
                        f"HTTP {response.status_code}; "
                        f"returned={len(records)}"
                    ),
                )

            except Exception as error:
                check(
                    results,
                    "CSV pagination",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 17. Invalid report
            # ------------------------------------------------

            try:
                response = get_response(
                    session,
                    "/api/data-quality/reports/invalid_report",
                )

                check(
                    results,
                    "Invalid report handling",
                    response.status_code == 404,
                    f"HTTP {response.status_code}",
                )

            except Exception as error:
                check(
                    results,
                    "Invalid report handling",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 18. Invalid table
            # ------------------------------------------------

            try:
                response = get_response(
                    session,
                    "/api/data-quality/tables/invalid_dataset",
                )

                check(
                    results,
                    "Invalid table handling",
                    response.status_code == 404,
                    f"HTTP {response.status_code}",
                )

            except Exception as error:
                check(
                    results,
                    "Invalid table handling",
                    False,
                    repr(error),
                )

    except Exception as error:
        check(
            results,
            "Data quality API validation execution",
            False,
            f"{type(error).__name__}: {error}",
        )

    # ========================================================
    # FINAL REPORT
    # ========================================================

    total = len(results)

    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed = total - passed

    summary = {
        "application": "INFRAWISE",
        "module": "INFRAWISE Data Quality API",
        "base_url": BASE_URL,
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_tests": total,
        "passed": passed,
        "failed": failed,
        "status": (
            "PASS"
            if failed == 0
            else "FAIL"
        ),
        "results": results,
    }

    atomic_write_json(
        summary,
        JSON_REPORT,
    )

    atomic_write_csv(
        pd.DataFrame(results),
        CSV_REPORT,
    )

    print("\n" + "=" * 68)
    print("DATA QUALITY API VALIDATION SUMMARY")
    print("=" * 68)

    print(f"Total tests: {total}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Status: {summary['status']}")

    print("\nREPORTS")
    print(JSON_REPORT)
    print(CSV_REPORT)

    if failed:
        raise SystemExit(
            "DATA QUALITY API VALIDATION FAILED"
        )

    print("\nDATA QUALITY API VALIDATOR READY")


if __name__ == "__main__":
    main()
