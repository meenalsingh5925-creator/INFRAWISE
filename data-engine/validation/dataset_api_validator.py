
"""
INFRAWISE | DATASET API VALIDATOR

Validates:
1. Dataset listing
2. Domain filtering
3. Keyword search
4. Dataset preview
5. Dataset metadata
6. Invalid dataset handling
7. Pagination
8. Response structure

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

BASE_URL = os.getenv(
    "INFRAWISE_API_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = (
    PROJECT_ROOT
    / "data"
    / "reports"
    / "dataset_api_validation"
)

JSON_REPORT = (
    REPORT_DIR / "dataset_api_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "dataset_api_validation.csv"
)

TIMEOUT = 60.0

PREVIEW_DATASET_ID = (
    "exports/demand_analysis_demo_20261228_211310.csv"
)


# ============================================================
# REPORT HELPERS
# ============================================================

def atomic_write_json(data, output_path):
    """Write JSON atomically."""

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
    """Write CSV atomically."""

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
# RESPONSE HELPERS
# ============================================================

def parse_json(response):
    """Safely decode an HTTP JSON response."""

    try:
        data = response.json()

        return (
            data
            if isinstance(data, dict)
            else {}
        )

    except (ValueError, TypeError):
        return {}


def safe_list(data, key):
    """Return a response field only when it is a list."""

    value = data.get(key, [])

    return value if isinstance(value, list) else []


# ============================================================
# VALIDATION
# ============================================================

def main():

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    results = []

    print("\nINFRAWISE | DATASET API VALIDATOR")
    print("=" * 68)

    def record(name, passed, details):
        status = "PASS" if passed else "FAIL"

        results.append({
            "test": name,
            "status": status,
            "details": str(details),
        })

        print(
            f"[{status}] {name} | {details}"
        )

    try:

        with httpx.Client(
            base_url=BASE_URL,
            timeout=TIMEOUT,
            follow_redirects=False,
        ) as client:

            # ------------------------------------------------
            # 1. Dataset listing
            # ------------------------------------------------

            try:
                response = client.get(
                    "/api/datasets/",
                    params={
                        "limit": 10,
                        "offset": 0,
                    },
                )

                data = parse_json(response)

                datasets = safe_list(
                    data,
                    "datasets",
                )

                valid = (
                    response.status_code == 200
                    and "datasets" in data
                    and data.get("count") == len(datasets)
                    and len(datasets) <= 10
                )

                record(
                    "Dataset listing",
                    valid,
                    (
                        f"HTTP {response.status_code}; "
                        f"total={data.get('total')}; "
                        f"returned={data.get('count')}"
                    ),
                )

            except Exception as error:
                record(
                    "Dataset listing",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 2. Domain filtering
            # ------------------------------------------------

            try:
                response = client.get(
                    "/api/datasets/",
                    params={
                        "domain": "india",
                        "limit": 10,
                    },
                )

                data = parse_json(response)

                datasets = safe_list(
                    data,
                    "datasets",
                )

                valid_domains = all(
                    isinstance(item, dict)
                    and str(
                        item.get("domain", "")
                    ).lower() == "india"
                    for item in datasets
                )

                record(
                    "India domain filtering",
                    (
                        response.status_code == 200
                        and valid_domains
                    ),
                    (
                        f"HTTP {response.status_code}; "
                        f"returned={data.get('count')}"
                    ),
                )

            except Exception as error:
                record(
                    "India domain filtering",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 3. Keyword search
            # ------------------------------------------------

            try:
                response = client.get(
                    "/api/datasets/search",
                    params={
                        "keyword": "generation",
                    },
                )

                data = parse_json(response)

                datasets = safe_list(
                    data,
                    "datasets",
                )

                search_valid = all(
                    isinstance(item, dict)
                    and "generation" in (
                        str(item.get("dataset_id", ""))
                        + str(item.get("dataset_name", ""))
                    ).lower()
                    for item in datasets
                )

                record(
                    "Keyword search",
                    (
                        response.status_code == 200
                        and "datasets" in data
                        and search_valid
                    ),
                    (
                        f"HTTP {response.status_code}; "
                        f"matches={data.get('total_matches')}"
                    ),
                )

            except Exception as error:
                record(
                    "Keyword search",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 4. Dataset preview
            # ------------------------------------------------

            try:
                response = client.get(
                    "/api/datasets/preview",
                    params={
                        "dataset_id": PREVIEW_DATASET_ID,
                        "rows": 10,
                    },
                )

                data = parse_json(response)

                records = safe_list(
                    data,
                    "records",
                )

                columns = safe_list(
                    data,
                    "columns",
                )

                preview_valid = (
                    response.status_code == 200
                    and data.get("dataset_id")
                    == PREVIEW_DATASET_ID
                    and len(records) <= 10
                    and "columns" in data
                    and isinstance(
                        data.get("columns"),
                        list,
                    )
                )

                record(
                    "Dataset preview",
                    preview_valid,
                    (
                        f"HTTP {response.status_code}; "
                        f"rows={data.get('returned_rows')}; "
                        f"columns={len(columns)}"
                    ),
                )

            except Exception as error:
                record(
                    "Dataset preview",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 5. Dataset metadata
            # ------------------------------------------------

            try:
                response = client.get(
                    f"/api/datasets/{PREVIEW_DATASET_ID}"
                )

                data = parse_json(response)

                metadata_valid = (
                    response.status_code == 200
                    and data.get("dataset_id")
                    == PREVIEW_DATASET_ID
                    and isinstance(data.get("rows"), int)
                    and isinstance(data.get("columns"), int)
                    and data.get("rows") == 3
                    and data.get("columns") == 5
                )

                record(
                    "Dataset metadata",
                    metadata_valid,
                    (
                        f"HTTP {response.status_code}; "
                        f"rows={data.get('rows')}; "
                        f"columns={data.get('columns')}"
                    ),
                )

            except Exception as error:
                record(
                    "Dataset metadata",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 6. Invalid dataset handling
            # ------------------------------------------------

            try:
                response = client.get(
                    "/api/datasets/nonexistent_dataset.csv"
                )

                record(
                    "Invalid dataset handling",
                    response.status_code == 404,
                    f"HTTP {response.status_code}",
                )

            except Exception as error:
                record(
                    "Invalid dataset handling",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 7. Pagination
            # ------------------------------------------------

            try:
                response = client.get(
                    "/api/datasets/",
                    params={
                        "limit": 5,
                        "offset": 5,
                    },
                )

                data = parse_json(response)

                datasets = safe_list(
                    data,
                    "datasets",
                )

                pagination_valid = (
                    response.status_code == 200
                    and data.get("limit") == 5
                    and data.get("offset") == 5
                    and data.get("count") == len(datasets)
                    and len(datasets) <= 5
                )

                record(
                    "Pagination",
                    pagination_valid,
                    (
                        f"HTTP {response.status_code}; "
                        f"returned={data.get('count')}"
                    ),
                )

            except Exception as error:
                record(
                    "Pagination",
                    False,
                    repr(error),
                )

            # ------------------------------------------------
            # 8. Response structure
            # ------------------------------------------------

            try:
                response = client.get(
                    "/api/datasets/"
                )

                data = parse_json(response)

                required_fields = [
                    "total",
                    "limit",
                    "offset",
                    "count",
                    "datasets",
                ]

                structure_valid = all(
                    key in data
                    for key in required_fields
                )

                record(
                    "Response structure",
                    (
                        response.status_code == 200
                        and structure_valid
                    ),
                    (
                        "Required response fields checked: "
                        + ", ".join(required_fields)
                    ),
                )

            except Exception as error:
                record(
                    "Response structure",
                    False,
                    repr(error),
                )

    except Exception as error:
        record(
            "Dataset API validation execution",
            False,
            f"{type(error).__name__}: {error}",
        )

    # ========================================================
    # SUMMARY
    # ========================================================

    total = len(results)

    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed = total - passed

    summary = {
        "application": "INFRAWISE",
        "module": "Dataset API",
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
    print("DATASET API VALIDATION SUMMARY")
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
            "DATASET API VALIDATION FAILED"
        )

    print("\nDATASET API VALIDATOR READY")


if __name__ == "__main__":
    main()
