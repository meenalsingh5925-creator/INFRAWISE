
"""
INFRAWISE | ANALYTICS API VALIDATOR

Validates analytics API endpoints for:
- API overview
- Dataset catalog
- India demand analytics
- India regional risk analytics
- Global electricity indicators
- Dataset metadata
- Pagination
- Invalid domain handling

Produces JSON and CSV validation reports.
"""

import json
import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path

import httpx
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

BASE_URL = os.getenv(
    "INFRAWISE_API_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

TIMEOUT = 60

OUTPUT_DIR = (
    ROOT / "data" / "reports"
    / "analytics_api_validation"
)

JSON_REPORT = (
    OUTPUT_DIR / "analytics_api_validation.json"
)

CSV_REPORT = (
    OUTPUT_DIR / "analytics_api_validation.csv"
)


# ============================================================
# VALIDATION RESULT MANAGEMENT
# ============================================================

def record(results, name, passed, details):
    """Store and display one validation result."""

    results.append({
        "test": name,
        "status": "PASS" if passed else "FAIL",
        "details": str(details),
    })

    print(
        f"[{'PASS' if passed else 'FAIL'}] "
        f"{name} | {details}"
    )


def get_json(client, path, params=None):
    """Perform GET request and safely decode JSON."""

    response = client.get(
        f"{BASE_URL}{path}",
        params=params,
    )

    try:
        data = response.json()

    except ValueError:
        data = {}

    if not isinstance(data, dict):
        data = {}

    return response, data


def validate_records(data):
    """Validate the standard analytics response structure."""

    return (
        isinstance(data.get("records"), list)
        and isinstance(data.get("columns"), list)
        and isinstance(data.get("returned_rows"), int)
    )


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

    print("\nINFRAWISE | ANALYTICS API VALIDATOR")
    print("=" * 68)

    results = []

    try:
        with httpx.Client(
            timeout=TIMEOUT,
            follow_redirects=True,
        ) as client:

            # ------------------------------------------------
            # 1. API overview
            # ------------------------------------------------

            try:
                response, data = get_json(
                    client,
                    "/api/analytics/",
                )

                passed = (
                    response.status_code == 200
                    and data.get("application") == "INFRAWISE"
                    and data.get(
                        "total_registered_datasets",
                        0,
                    ) > 0
                )

                record(
                    results,
                    "Analytics API overview",
                    passed,
                    (
                        f"HTTP {response.status_code}; "
                        f"registered="
                        f"{data.get('total_registered_datasets')}"
                    ),
                )

            except Exception as error:
                record(
                    results,
                    "Analytics API overview",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 2. Complete analytics catalog
            # ------------------------------------------------

            try:
                response, data = get_json(
                    client,
                    "/api/analytics/catalog",
                )

                datasets = data.get("datasets", [])

                if not isinstance(datasets, list):
                    datasets = []

                domains = {
                    item.get("domain")
                    for item in datasets
                    if isinstance(item, dict)
                }

                passed = (
                    response.status_code == 200
                    and data.get("total") == len(datasets)
                    and {"india", "global"}.issubset(domains)
                )

                record(
                    results,
                    "Analytics catalog",
                    passed,
                    (
                        f"HTTP {response.status_code}; "
                        f"datasets={len(datasets)}; "
                        f"domains={sorted(str(x) for x in domains)}"
                    ),
                )

            except Exception as error:
                record(
                    results,
                    "Analytics catalog",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 3. India demand analytics
            # ------------------------------------------------

            try:
                response, data = get_json(
                    client,
                    "/api/analytics/india/demand/annual",
                    {"limit": 5},
                )

                passed = (
                    response.status_code == 200
                    and validate_records(data)
                    and data.get("domain") == "india"
                    and data.get("dataset") == "annual"
                    and data.get("returned_rows", 0) > 0
                    and "year" in data.get("columns", [])
                    and len(data.get("records", [])) <= 5
                )

                record(
                    results,
                    "India annual demand analytics",
                    passed,
                    (
                        f"HTTP {response.status_code}; "
                        f"rows={data.get('returned_rows')}; "
                        f"columns={len(data.get('columns', []))}"
                    ),
                )

            except Exception as error:
                record(
                    results,
                    "India annual demand analytics",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 4. India regional risk analytics
            # ------------------------------------------------

            try:
                response, data = get_json(
                    client,
                    "/api/analytics/india/risk/regional",
                )

                columns = data.get("columns", [])

                passed = (
                    response.status_code == 200
                    and validate_records(data)
                    and data.get("returned_rows", 0) > 0
                    and "risk_class" in columns
                    and "risk_score" in columns
                )

                record(
                    results,
                    "India regional risk analytics",
                    passed,
                    (
                        f"HTTP {response.status_code}; "
                        f"regions={data.get('returned_rows')}"
                    ),
                )

            except Exception as error:
                record(
                    results,
                    "India regional risk analytics",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 5. Global electricity indicators
            # ------------------------------------------------

            try:
                response, data = get_json(
                    client,
                    "/api/analytics/global/electricity/indicators",
                    {"limit": 5},
                )

                columns = data.get("columns", [])

                passed = (
                    response.status_code == 200
                    and validate_records(data)
                    and data.get("returned_rows", 0) > 0
                    and "area" in columns
                    and "generation_twh" in columns
                    and len(data.get("records", [])) <= 5
                )

                record(
                    results,
                    "Global electricity indicators",
                    passed,
                    (
                        f"HTTP {response.status_code}; "
                        f"rows={data.get('returned_rows')}"
                    ),
                )

            except Exception as error:
                record(
                    results,
                    "Global electricity indicators",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 6. Analytics metadata
            # ------------------------------------------------

            try:
                response, data = get_json(
                    client,
                    "/api/analytics/india/demand/annual/metadata",
                )

                metadata = data.get(
                    "column_metadata",
                    [],
                )

                passed = (
                    response.status_code == 200
                    and data.get("rows", 0) > 0
                    and data.get("columns", 0) > 0
                    and isinstance(metadata, list)
                    and len(metadata) == data.get("columns")
                )

                record(
                    results,
                    "Analytics metadata",
                    passed,
                    (
                        f"HTTP {response.status_code}; "
                        f"rows={data.get('rows')}; "
                        f"columns={data.get('columns')}"
                    ),
                )

            except Exception as error:
                record(
                    results,
                    "Analytics metadata",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 7. Pagination
            # ------------------------------------------------

            try:
                response, data = get_json(
                    client,
                    "/api/analytics/india/demand/annual",
                    {
                        "limit": 3,
                        "offset": 2,
                    },
                )

                records = data.get("records", [])

                passed = (
                    response.status_code == 200
                    and validate_records(data)
                    and data.get("limit") == 3
                    and data.get("offset") == 2
                    and data.get("returned_rows", 0) <= 3
                    and len(records) == data.get("returned_rows")
                )

                record(
                    results,
                    "Analytics pagination",
                    passed,
                    (
                        f"HTTP {response.status_code}; "
                        f"returned={data.get('returned_rows')}"
                    ),
                )

            except Exception as error:
                record(
                    results,
                    "Analytics pagination",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 8. Invalid analytics domain
            # ------------------------------------------------

            try:
                response, data = get_json(
                    client,
                    "/api/analytics/unknown/demand/annual",
                )

                passed = response.status_code == 404

                record(
                    results,
                    "Invalid analytics domain handling",
                    passed,
                    f"HTTP {response.status_code}",
                )

            except Exception as error:
                record(
                    results,
                    "Invalid analytics domain handling",
                    False,
                    repr(error),
                )

    except httpx.ConnectError as error:
        record(
            results,
            "Analytics API server connectivity",
            False,
            f"Cannot connect to {BASE_URL}: {error}",
        )

    except Exception as error:
        record(
            results,
            "Analytics API validation execution",
            False,
            f"{type(error).__name__}: {error}",
        )

    # ========================================================
    # SUMMARY
    # ========================================================

    passed_count = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed_count = len(results) - passed_count

    summary = {
        "application": "INFRAWISE",
        "module": "Analytics API",
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "base_url": BASE_URL,
        "total_tests": len(results),
        "passed": passed_count,
        "failed": failed_count,
        "status": (
            "PASS"
            if failed_count == 0
            else "FAIL"
        ),
        "results": results,
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    atomic_write_json(
        summary,
        JSON_REPORT,
    )

    atomic_write_csv(
        pd.DataFrame(results),
        CSV_REPORT,
    )

    print("\n" + "=" * 68)
    print("ANALYTICS API VALIDATION SUMMARY")
    print("=" * 68)

    print(f"Total tests: {len(results)}")
    print(f"Passed: {passed_count}")
    print(f"Failed: {failed_count}")
    print(f"Status: {summary['status']}")

    print("\nREPORTS")
    print(JSON_REPORT)
    print(CSV_REPORT)

    if failed_count:
        raise SystemExit(
            "ANALYTICS API VALIDATION FAILED"
        )

    print("\nANALYTICS API VALIDATOR READY")


if __name__ == "__main__":
    main()
