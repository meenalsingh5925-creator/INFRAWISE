
"""
INFRAWISE | ANOMALY API VALIDATOR

Validates:
- Anomaly API overview
- Complete anomaly catalog
- All seven registered anomaly datasets
- Dataset metadata
- Pagination
- Invalid dataset handling

Produces JSON and CSV validation reports.
"""

import json
import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

BASE_URL = os.getenv(
    "INFRAWISE_API_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/") + "/api/anomalies"

TIMEOUT = 30

REPORT_DIR = (
    ROOT / "data" / "reports"
    / "anomaly_api_validation"
)

JSON_REPORT = (
    REPORT_DIR / "anomaly_api_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "anomaly_api_validation.csv"
)

EXPECTED_DATASETS = [
    "detection_summary",
    "data_quality_anomalies",
    "national_time_series",
    "peak_demand",
    "state_statistical",
    "supply_anomaly_register",
    "reliability_anomaly_register",
]


# ============================================================
# HTTP REQUEST
# ============================================================

def request(endpoint, params=None):
    """Perform a GET request and safely parse its response."""

    url = BASE_URL + endpoint

    if params:
        url += "?" + urlencode(params)

    try:
        with urlopen(
            url,
            timeout=TIMEOUT,
        ) as response:

            raw = response.read().decode("utf-8")

            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = {}

            if not isinstance(body, dict):
                body = {}

            return response.status, body

    except HTTPError as error:
        try:
            raw = error.read().decode("utf-8")
            body = json.loads(raw)
            if not isinstance(body, dict):
                body = {}
        except Exception:
            body = {}

        return error.code, body

    except (URLError, TimeoutError, OSError) as error:
        return 0, {
            "error": str(error),
        }

    except Exception as error:
        return 0, {
            "error": (
                f"{type(error).__name__}: {error}"
            ),
        }


# ============================================================
# RESULT MANAGEMENT
# ============================================================

def record_test(results, name, passed, details):
    """Record one validation result."""

    results.append({
        "test": name,
        "status": "PASS" if passed else "FAIL",
        "details": str(details),
    })

    print(
        f"[{'PASS' if passed else 'FAIL'}] "
        f"{name} | {details}"
    )


def validate_dataset_response(body, dataset):
    """Validate the standard anomaly dataset response."""

    records = body.get("records", [])
    columns = body.get("columns", [])

    return (
        body.get("dataset") == dataset
        and body.get("returned_rows", 0) > 0
        and isinstance(records, list)
        and isinstance(columns, list)
        and len(columns) > 0
        and len(records) == body.get("returned_rows")
    )


# ============================================================
# ATOMIC REPORT EXPORT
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
# VALIDATION
# ============================================================

def main():

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    results = []

    print("=" * 68)
    print("INFRAWISE ANOMALY API VALIDATION")
    print("=" * 68)

    # --------------------------------------------------------
    # 1. API overview
    # --------------------------------------------------------

    status, body = request("/")

    record_test(
        results,
        "Anomaly API overview",
        (
            status == 200
            and body.get("dataset_count") == 7
            and body.get("available_count") == 7
            and body.get("status") == "operational"
        ),
        (
            f"HTTP {status}; "
            f"registered={body.get('dataset_count')}; "
            f"available={body.get('available_count')}"
        ),
    )

    # --------------------------------------------------------
    # 2. Complete catalog
    # --------------------------------------------------------

    status, body = request("/catalog")

    datasets = body.get("datasets", [])

    if not isinstance(datasets, list):
        datasets = []

    catalog_names = {
        item.get("name")
        for item in datasets
        if isinstance(item, dict)
    }

    expected_names = set(EXPECTED_DATASETS)

    missing_names = expected_names - catalog_names

    record_test(
        results,
        "Complete anomaly catalog",
        (
            status == 200
            and body.get("total_registered") == 7
            and len(datasets) == 7
            and not missing_names
        ),
        (
            f"HTTP {status}; "
            f"registered={body.get('total_registered')}; "
            f"catalog_entries={len(datasets)}; "
            f"missing={sorted(missing_names)}"
        ),
    )
    
    # --------------------------------------------------------
    # 3. All seven datasets
    # --------------------------------------------------------

    for dataset in EXPECTED_DATASETS:

        status, body = request(
            f"/{dataset}",
            params={
                "limit": 5,
            },
        )

        passed = (
            status == 200
            and validate_dataset_response(
                body,
                dataset,
            )
        )

        record_test(
            results,
            f"Dataset access: {dataset}",
            passed,
            (
                f"HTTP {status}; "
                f"total_rows={body.get('total_rows')}; "
                f"returned={body.get('returned_rows')}"
            ),
        )

    # --------------------------------------------------------
    # 4. Dataset metadata
    # --------------------------------------------------------

    status, body = request(
        "/detection_summary/metadata"
    )

    dtypes = body.get("dtypes")
    missing_values = body.get("missing_values")

    metadata_ok = (
        status == 200
        and body.get("rows", 0) > 0
        and body.get("column_count", 0) > 0
        and isinstance(dtypes, dict)
        and isinstance(missing_values, dict)
    )

    record_test(
        results,
        "Anomaly dataset metadata",
        metadata_ok,
        (
            f"HTTP {status}; "
            f"rows={body.get('rows')}; "
            f"columns={body.get('column_count')}"
        ),
    )

    # --------------------------------------------------------
    # 5. Pagination
    # --------------------------------------------------------

    status, body = request(
        "/detection_summary",
        params={
            "limit": 3,
            "offset": 2,
        },
    )

    records = body.get("records", [])

    pagination_ok = (
        status == 200
        and body.get("limit") == 3
        and body.get("offset") == 2
        and body.get("returned_rows", 0) <= 3
        and isinstance(records, list)
        and len(records) == body.get("returned_rows")
    )

    record_test(
        results,
        "Pagination",
        pagination_ok,
        (
            f"HTTP {status}; "
            f"returned={body.get('returned_rows')}; "
            f"offset={body.get('offset')}"
        ),
    )

    # --------------------------------------------------------
    # 6. Invalid dataset handling
    # --------------------------------------------------------

    status, body = request(
        "/invalid_dataset"
    )

    record_test(
        results,
        "Invalid dataset handling",
        status == 404,
        (
            f"HTTP {status}; "
            "expected HTTP 404"
        ),
    )

    # --------------------------------------------------------
    # 7. Invalid pagination protection
    # --------------------------------------------------------

    status, body = request(
        "/detection_summary",
        params={
            "limit": -1,
        },
    )

    record_test(
        results,
        "Invalid pagination handling",
        status in (400, 422),
        (
            f"HTTP {status}; "
            "expected HTTP 400 or 422"
        ),
    )

    # ========================================================
    # SUMMARY
    # ========================================================

    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed = len(results) - passed

    report = {
        "application": "INFRAWISE",
        "module": (
            "INFRAWISE Anomaly Detection and Alerts API"
        ),
        "base_url": BASE_URL,
        "validation_timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_tests": len(results),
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
        report,
        JSON_REPORT,
    )

    atomic_write_csv(
        pd.DataFrame(results),
        CSV_REPORT,
    )

    print("\n" + "=" * 68)
    print("ANOMALY API VALIDATION SUMMARY")
    print("=" * 68)

    print(f"Total tests: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Status: {report['status']}")

    print("\nREPORTS")
    print(JSON_REPORT)
    print(CSV_REPORT)

    print("=" * 68)

    if failed:
        raise SystemExit(
            "ANOMALY API VALIDATION FAILED"
        )

    print("\nANOMALY API VALIDATOR READY")


if __name__ == "__main__":
    main()
