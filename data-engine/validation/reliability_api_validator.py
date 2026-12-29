
"""
INFRAWISE | RELIABILITY API VALIDATOR

Validates:
1. Reliability API overview
2. Complete reliability catalog
3-9. Seven reliability datasets
10. State reliability metadata
11. Pagination
12. Invalid dataset handling

Exports JSON and CSV validation reports.
"""

import csv
import json
import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


# ============================================================
# CONFIGURATION
# ============================================================

BASE_URL = os.getenv(
    "INFRAWISE_API_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/") + "/api/reliability"

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = (
    PROJECT_ROOT
    / "data"
    / "reports"
    / "reliability_api_validation"
)

JSON_REPORT = (
    REPORT_DIR / "reliability_api_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "reliability_api_validation.csv"
)

TIMEOUT = 30

DATASETS = [
    "annual_summary",
    "monthly_trends",
    "national_monthly",
    "regional_summary",
    "anomaly_register",
    "seasonal_summary",
    "state_summary",
]

results = []


# ============================================================
# RESULT MANAGEMENT
# ============================================================

def record_test(name, passed, details=""):
    status = "PASS" if passed else "FAIL"

    results.append({
        "test": name,
        "status": status,
        "details": str(details),
    })

    print(
        f"[{status}] {name}"
        + (f" | {details}" if details else "")
    )


# ============================================================
# HTTP REQUEST HANDLER
# ============================================================

def request(endpoint):
    """Perform a safe GET request and decode JSON."""

    url = f"{BASE_URL}{endpoint}"

    req = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "INFRAWISE-Reliability-Validator/1.0",
        },
        method="GET",
    )

    try:
        with urlopen(req, timeout=TIMEOUT) as response:
            status = response.status
            raw = response.read().decode("utf-8")

            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = {
                    "error": "Response was not valid JSON",
                    "response_preview": raw[:300],
                }

            if not isinstance(body, dict):
                body = {
                    "response": body,
                }

            return status, body

    except HTTPError as exc:
        try:
            raw = exc.read().decode("utf-8")
            body = json.loads(raw)
            if not isinstance(body, dict):
                body = {"response": body}
        except Exception:
            body = {"error": str(exc)}

        return exc.code, body

    except (URLError, TimeoutError, OSError) as exc:
        return 0, {
            "error": str(exc),
            "error_type": type(exc).__name__,
        }

    except Exception as exc:
        return 0, {
            "error": str(exc),
            "error_type": type(exc).__name__,
        }


def safe_list(body, key):
    value = body.get(key, [])
    return value if isinstance(value, list) else []


# ============================================================
# ATOMIC REPORT EXPORT
# ============================================================

def atomic_write_json(data, output_path):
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


def atomic_write_csv(records, output_path):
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

            writer = csv.DictWriter(
                temporary_file,
                fieldnames=[
                    "test",
                    "status",
                    "details",
                ],
            )

            writer.writeheader()
            writer.writerows(records)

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

    results.clear()

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("=" * 68)
    print("INFRAWISE RELIABILITY API VALIDATION")
    print("=" * 68)

    # --------------------------------------------------------
    # TEST 1: OVERVIEW
    # --------------------------------------------------------

    status, body = request("/")

    passed = (
        status == 200
        and body.get("dataset_count") == 7
        and body.get("available_count") == 7
        and body.get("status") == "operational"
    )

    record_test(
        "Reliability API overview",
        passed,
        (
            f"HTTP {status}; "
            f"registered={body.get('dataset_count')}; "
            f"available={body.get('available_count')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 2: COMPLETE CATALOG
    # --------------------------------------------------------

    status, body = request("/catalog")

    datasets_in_catalog = safe_list(
        body,
        "datasets",
    )

    passed = (
        status == 200
        and body.get("total_registered") == 7
        and len(datasets_in_catalog) == 7
    )

    record_test(
        "Complete reliability catalog",
        passed,
        (
            f"HTTP {status}; "
            f"datasets={body.get('total_registered')}"
        ),
    )

    # --------------------------------------------------------
    # TESTS 3-9: ALL SEVEN DATASETS
    # --------------------------------------------------------

    for dataset in DATASETS:

        status, body = request(
            f"/{dataset}?limit=5&offset=0"
        )

        columns = safe_list(
            body,
            "columns",
        )

        records = safe_list(
            body,
            "records",
        )

        passed = (
            status == 200
            and body.get("dataset") == dataset
            and body.get("total_rows", 0) > 0
            and body.get("returned_rows", 0) > 0
            and body.get("returned_rows", 0) <= 5
            and len(columns) > 0
            and len(records) > 0
        )

        record_test(
            f"Dataset access: {dataset}",
            passed,
            (
                f"HTTP {status}; "
                f"total_rows={body.get('total_rows')}; "
                f"returned={body.get('returned_rows')}"
            ),
        )

    # --------------------------------------------------------
    # TEST 10: STATE RELIABILITY METADATA
    # --------------------------------------------------------

    status, body = request(
        "/state_summary/metadata"
    )

    columns = safe_list(
        body,
        "columns",
    )

    missing_values = body.get(
        "missing_values",
        {},
    )

    valid_columns = all(
        isinstance(column, dict)
        and bool(column.get("name"))
        and bool(column.get("dtype"))
        and isinstance(column.get("null_count"), int)
        and isinstance(column.get("non_null_count"), int)
        and isinstance(column.get("unique_count"), int)
        for column in columns
    )

    passed = (
        status == 200
        and body.get("dataset") == "state_summary"
        and body.get("domain") == "india"
        and body.get("rows", 0) > 0
        and body.get("column_count", 0) > 0
        and len(columns) == body.get("column_count", 0)
        and valid_columns
        and isinstance(missing_values, dict)
        and len(missing_values) == len(columns)
    )

    record_test(
        "State reliability metadata",
        passed,
        (
            f"HTTP {status}; "
            f"rows={body.get('rows')}; "
            f"columns={body.get('column_count')}; "
            f"validated_columns={len(columns)}"
        ),
    )

    # --------------------------------------------------------
    # TEST 11: PAGINATION
    # --------------------------------------------------------

    status, body = request(
        "/state_summary?limit=3&offset=2"
    )

    records = safe_list(
        body,
        "records",
    )

    returned = body.get(
        "returned_rows",
        0,
    )

    passed = (
        status == 200
        and body.get("limit") == 3
        and body.get("offset") == 2
        and isinstance(returned, int)
        and 0 <= returned <= 3
        and len(records) == returned
    )

    record_test(
        "Pagination",
        passed,
        (
            f"HTTP {status}; "
            f"returned={returned}; "
            f"offset={body.get('offset')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 12: INVALID DATASET
    # --------------------------------------------------------

    status, body = request(
        "/invalid_dataset"
    )

    record_test(
        "Invalid dataset handling",
        status == 404,
        (
            f"HTTP {status}; "
            f"expected HTTP 404"
        ),
    )

    # ========================================================
    # FINAL REPORT
    # ========================================================

    total = len(results)

    passed_count = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed_count = total - passed_count

    report = {
        "application": "INFRAWISE",
        "module": "Reliability API",
        "base_url": BASE_URL,
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_tests": total,
        "passed": passed_count,
        "failed": failed_count,
        "status": (
            "PASS"
            if failed_count == 0
            else "FAIL"
        ),
        "results": results,
    }

    atomic_write_json(
        report,
        JSON_REPORT,
    )

    atomic_write_csv(
        results,
        CSV_REPORT,
    )

    print("\n" + "=" * 68)
    print("RELIABILITY API VALIDATION SUMMARY")
    print("=" * 68)

    print(f"Total tests: {total}")
    print(f"Passed:      {passed_count}")
    print(f"Failed:      {failed_count}")
    print(f"Status:      {report['status']}")

    print("\nREPORTS")
    print(JSON_REPORT)
    print(CSV_REPORT)

    print("=" * 68)

    if failed_count:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
