
"""
INFRAWISE | GEOSPATIAL API VALIDATOR

Validates:
1. Regional overview
2. Complete dataset catalog
3. India domain filter
4. Global domain filter
5-12. Eight geospatial datasets
13. Dataset metadata
14. Pagination
15. Invalid dataset handling

Exports JSON and CSV validation reports.
"""

import csv
import json
import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path

import requests


# ============================================================
# CONFIGURATION
# ============================================================

BASE_URL = os.getenv(
    "INFRAWISE_API_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/") + "/api/geospatial"

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = (
    PROJECT_ROOT
    / "data"
    / "reports"
    / "geospatial_api_validation"
)

JSON_REPORT = (
    REPORT_DIR / "geospatial_api_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "geospatial_api_validation.csv"
)

TIMEOUT = 30

DATASETS = [
    "india_region_summary",
    "india_demand_summary",
    "india_monthly_demand_supply",
    "india_region_insights",
    "india_reliability_summary",
    "india_renewable_summary",
    "india_risk_ranking",
    "global_regional_generation",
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
# HTTP HELPERS
# ============================================================

def get_json(session, path, params=None):
    """Make an HTTP GET request and safely decode JSON."""

    try:
        response = session.get(
            f"{BASE_URL}{path}",
            params=params,
            timeout=TIMEOUT,
        )

        try:
            data = response.json()
        except ValueError:
            data = {}

        if not isinstance(data, dict):
            data = {}

        return response, data

    except requests.RequestException as error:
        return None, {
            "detail": str(error),
            "error_type": type(error).__name__,
        }


def response_status(response):
    return response.status_code if response is not None else 0


def safe_list(data, key):
    value = data.get(key, [])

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

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    results.clear()

    print("=" * 68)
    print("INFRAWISE GEOSPATIAL API VALIDATION")
    print("=" * 68)

    with requests.Session() as session:

        session.headers.update({
            "Accept": "application/json",
            "User-Agent": "INFRAWISE-Geospatial-Validator/1.0",
        })

        # ----------------------------------------------------
        # TEST 1: OVERVIEW
        # ----------------------------------------------------

        try:
            response, data = get_json(
                session,
                "/",
            )

            status = response_status(response)

            passed = (
                status == 200
                and data.get("dataset_count") == 8
                and data.get("available_count") == 8
            )

            record_test(
                "Regional overview",
                passed,
                (
                    f"HTTP {status}; "
                    f"available={data.get('available_count')}/8"
                ),
            )

        except Exception as error:
            record_test(
                "Regional overview",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # TEST 2: COMPLETE CATALOG
        # ----------------------------------------------------

        try:
            response, data = get_json(
                session,
                "/catalog",
            )

            status = response_status(response)

            passed = (
                status == 200
                and data.get("total_registered") == 8
                and len(safe_list(data, "datasets")) == 8
            )

            record_test(
                "Complete dataset catalog",
                passed,
                (
                    f"HTTP {status}; "
                    f"datasets={data.get('total_registered')}"
                ),
            )

        except Exception as error:
            record_test(
                "Complete dataset catalog",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # TEST 3: INDIA CATALOG
        # ----------------------------------------------------

        try:
            response, data = get_json(
                session,
                "/catalog",
                {"domain": "india"},
            )

            status = response_status(response)

            datasets = safe_list(
                data,
                "datasets",
            )

            valid_domains = all(
                isinstance(item, dict)
                and str(item.get("domain", "")).lower()
                == "india"
                for item in datasets
            )

            passed = (
                status == 200
                and data.get("total_registered") == 7
                and valid_domains
            )

            record_test(
                "India domain filter",
                passed,
                (
                    f"HTTP {status}; "
                    f"datasets={data.get('total_registered')}"
                ),
            )

        except Exception as error:
            record_test(
                "India domain filter",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # TEST 4: GLOBAL CATALOG
        # ----------------------------------------------------

        try:
            response, data = get_json(
                session,
                "/catalog",
                {"domain": "global"},
            )

            status = response_status(response)

            datasets = safe_list(
                data,
                "datasets",
            )

            valid_domains = all(
                isinstance(item, dict)
                and str(item.get("domain", "")).lower()
                == "global"
                for item in datasets
            )

            passed = (
                status == 200
                and data.get("total_registered") == 1
                and valid_domains
            )

            record_test(
                "Global domain filter",
                passed,
                (
                    f"HTTP {status}; "
                    f"datasets={data.get('total_registered')}"
                ),
            )

        except Exception as error:
            record_test(
                "Global domain filter",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # TESTS 5-12: EIGHT DATASETS
        # ----------------------------------------------------

        for dataset in DATASETS:

            try:
                response, data = get_json(
                    session,
                    f"/{dataset}",
                    {
                        "limit": 5,
                        "offset": 0,
                    },
                )

                status = response_status(response)

                records = safe_list(
                    data,
                    "records",
                )

                columns = safe_list(
                    data,
                    "columns",
                )

                passed = (
                    status == 200
                    and data.get("dataset") == dataset
                    and data.get("total_rows", 0) > 0
                    and data.get("returned_rows", 0) > 0
                    and len(records) > 0
                    and len(records) <= 5
                    and len(columns) > 0
                )

                record_test(
                    f"Dataset endpoint: {dataset}",
                    passed,
                    (
                        f"HTTP {status}; "
                        f"rows={data.get('total_rows')}; "
                        f"returned={data.get('returned_rows')}"
                    ),
                )

            except Exception as error:
                record_test(
                    f"Dataset endpoint: {dataset}",
                    False,
                    repr(error),
       
                )

        # ----------------------------------------------------
        # TEST 13: METADATA
        # ----------------------------------------------------

        try:
            response, data = get_json(
                session,
                "/india_risk_ranking/metadata",
            )

            status = response_status(response)

            columns = safe_list(
                data,
                "columns",
            )

            valid_columns = all(
                isinstance(column, dict)
                and bool(column.get("name"))
                and bool(column.get("dtype"))
                for column in columns
            )

            passed = (
                status == 200
                and data.get("dataset") == "india_risk_ranking"
                and data.get("rows", 0) > 0
                and data.get("column_count", 0) > 0
                and len(columns) == data.get("column_count", 0)
                and valid_columns
            )

            record_test(
                "Dataset metadata",
                passed,
                (
                    f"HTTP {status}; "
                    f"rows={data.get('rows')}; "
                    f"columns={data.get('column_count')}; "
                    f"validated_columns={len(columns)}"
                ),
            )

        except Exception as error:
            record_test(
                "Dataset metadata",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # TEST 14: PAGINATION
        # ----------------------------------------------------

        try:
            response, data = get_json(
                session,
                "/india_monthly_demand_supply",
                {
                    "limit": 5,
                    "offset": 10,
                },
            )

            status = response_status(response)

            records = safe_list(
                data,
                "records",
            )

            passed = (
                status == 200
                and data.get("limit") == 5
                and data.get("offset") == 10
                and data.get("returned_rows") == 5
                and len(records) == 5
            )

            record_test(
                "Pagination",
                passed,
                (
                    f"HTTP {status}; "
                    f"returned={data.get('returned_rows')}; "
                    f"offset={data.get('offset')}"
                ),
            )

        except Exception as error:
            record_test(
                "Pagination",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # TEST 15: INVALID DATASET
        # ----------------------------------------------------

        try:
            response, data = get_json(
                session,
                "/invalid_regional_dataset",
            )

            status = response_status(response)

            record_test(
                "Invalid dataset handling",
                status == 404,
                (
                    f"HTTP {status}; "
                    f"response={str(data)[:200]}"
                ),
            )

        except Exception as error:
            record_test(
                "Invalid dataset handling",
                False,
                repr(error),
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
        "module": "Geospatial API",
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
    print("GEOSPATIAL API VALIDATION SUMMARY")
    print("=" * 68)

    print(f"Total tests: {total}")
    print(f"Passed:      {passed_count}")
    print(f"Failed:      {failed_count}")
    print(f"Status:      {report['status']}")

    print("\nREPORTS")
    print(JSON_REPORT)
    print(CSV_REPORT)

    if failed_count:
        raise SystemExit(
            "GEOSPATIAL API VALIDATION FAILED"
        )

    print("\nGEOSPATIAL API VALIDATOR READY")


if __name__ == "__main__":
    main()
