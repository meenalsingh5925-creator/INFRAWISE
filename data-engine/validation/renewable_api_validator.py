
"""
INFRAWISE | RENEWABLE ENERGY API VALIDATOR

Validates:
1. API overview
2. Complete catalog
3. India catalog filter
4. Global catalog filter
5. India state renewable summary
6. India capacity and generation
7. Global renewable share ranking
8. Global renewable transition trends
9. Dataset metadata
10. Pagination
11. Invalid dataset handling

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
).rstrip("/") + "/api/renewable"

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = (
    PROJECT_ROOT
    / "data"
    / "reports"
    / "renewable_api_validation"
)

JSON_REPORT = (
    REPORT_DIR / "renewable_api_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "renewable_api_validation.csv"
)

TIMEOUT = 30

results = []


# ============================================================
# HTTP REQUEST HANDLER
# ============================================================

def request(endpoint):
    """Perform a GET request and safely decode JSON."""

    url = f"{BASE_URL}{endpoint}"

    req = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "INFRAWISE-Renewable-Validator/1.0",
        },
        method="GET",
    )

    try:
        with urlopen(req, timeout=TIMEOUT) as response:

            raw = response.read().decode("utf-8")

            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = {
                    "error": "Response was not valid JSON",
                    "response_preview": raw[:300],
                }

            if not isinstance(body, dict):
                body = {"response": body}

            return response.status, body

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
    print("INFRAWISE RENEWABLE ENERGY API VALIDATION")
    print("=" * 68)

    # --------------------------------------------------------
    # TEST 1: API OVERVIEW
    # --------------------------------------------------------

    status, body = request("/")

    overview_ok = (
        status == 200
        and body.get("dataset_count") == 19
        and body.get("available_count") == 19
        and body.get("status") == "operational"
    )

    record_test(
        "Renewable API overview",
        overview_ok,
        (
            f"HTTP {status}; "
            f"registered={body.get('dataset_count')}; "
            f"available={body.get('available_count')}; "
            f"status={body.get('status')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 2: COMPLETE CATALOG
    # --------------------------------------------------------

    status, body = request("/catalog")

    catalog_datasets = safe_list(
        body,
        "datasets",
    )

    catalog_ok = (
        status == 200
        and body.get("total_registered") == 19
        and len(catalog_datasets) == 19
    )

    record_test(
        "Complete dataset catalog",
        catalog_ok,
        (
            f"HTTP {status}; "
            f"datasets={body.get('total_registered')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 3: INDIA CATALOG FILTER
    # --------------------------------------------------------

    status, body = request(
        "/catalog?domain=india"
    )

    india_datasets = safe_list(
        body,
        "datasets",
    )

    india_domains_valid = all(
        isinstance(item, dict)
        and str(item.get("domain", "")).lower() == "india"
        for item in india_datasets
    )

    india_ok = (
        status == 200
        and body.get("total_registered") == 6
        and india_domains_valid
    )

    record_test(
        "India dataset filter",
        india_ok,
        (
            f"HTTP {status}; "
            f"datasets={body.get('total_registered')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 4: GLOBAL CATALOG FILTER
    # --------------------------------------------------------

    status, body = request(
        "/catalog?domain=global"
    )

    global_datasets = safe_list(
        body,
        "datasets",
    )

    global_domains_valid = all(
        isinstance(item, dict)
        and str(item.get("domain", "")).lower() == "global"
        for item in global_datasets
    )

    global_ok = (
        status == 200
        and body.get("total_registered") == 13
        and global_domains_valid
    )

    record_test(
        "Global transition dataset filter",
        global_ok,
        (
            f"HTTP {status}; "
            f"datasets={body.get('total_registered')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 5: INDIA STATE RENEWABLE SUMMARY
    # --------------------------------------------------------

    status, body = request(
        "/india_state_summary?limit=5&offset=0"
    )

    state_columns = safe_list(
        body,
        "columns",
    )

    state_records = safe_list(
        body,
        "records",
    )

    state_ok = (
        status == 200
        and body.get("dataset") == "india_state_summary"
        and body.get("total_rows", 0) > 0
        and body.get("returned_rows", 0) > 0
        and len(state_columns) > 0
        and len(state_records) > 0
    )

    record_test(
        "India state renewable summary",
        state_ok,
        (
            f"HTTP {status}; "
            f"total_rows={body.get('total_rows')}; "
            f"returned={body.get('returned_rows')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 6: INDIA CAPACITY AND GENERATION
    # --------------------------------------------------------

    status, body = request(
        "/india_capacity_generation?limit=5&offset=0"
    )

    capacity_columns = safe_list(
        body,
        "columns",
    )

    capacity_records = safe_list(
        body,
        "records",
    )

    capacity_ok = (
        status == 200
        and body.get("total_rows", 0) > 0
        and body.get("returned_rows", 0) > 0
        and len(capacity_columns) > 0
        and len(capacity_records) > 0
    )

    record_test(
        "India capacity and generation",
        capacity_ok,
        (
            f"HTTP {status}; "
            f"total_rows={body.get('total_rows')}; "
            f"returned={body.get('returned_rows')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 7: GLOBAL RENEWABLE SHARE RANKING
    # --------------------------------------------------------

    status, body = request(
        "/global_renewable_share_ranking?limit=5&offset=0"
    )

    ranking_columns = safe_list(
        body,
        "columns",
    )

    ranking_records = safe_list(
        body,
        "records",
    )

    ranking_ok = (
        status == 200
        and body.get("total_rows", 0) > 0
        and body.get("returned_rows", 0) > 0
        and len(ranking_columns) > 0
        and len(ranking_records) > 0
    )

    record_test(
        "Global renewable share ranking",
        ranking_ok,
        (
            f"HTTP {status}; "
            f"total_rows={body.get('total_rows')}; "
            f"returned={body.get('returned_rows')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 8: GLOBAL TRANSITION TRENDS
    # --------------------------------------------------------

    status, body = request(
        "/global_renewables_transition_trends?limit=5&offset=0"
    )

    trends_columns = safe_list(
        body,
        "columns",
    )

    trends_records = safe_list(
        body,
        "records",
    )

    trends_ok = (
        status == 200
        and body.get("total_rows", 0) > 0
        and body.get("returned_rows", 0) > 0
        and len(trends_columns) > 0
        and len(trends_records) > 0
    )

    record_test(
        "Global renewable transition trends",
        trends_ok,
        (
            f"HTTP {status}; "
            f"total_rows={body.get('total_rows')}; "
            f"returned={body.get('returned_rows')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 9: DATASET METADATA
    # --------------------------------------------------------

    status, body = request(
        "/india_state_summary/metadata"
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
        and body.get("dataset") == "india_state_summary"
        and body.get("domain") == "india"
        and body.get("rows", 0) > 0
        and body.get("column_count", 0) > 0
        and len(columns) == body.get("column_count", 0)
        and valid_columns
        and isinstance(missing_values, dict)
        and len(missing_values) == len(columns)
    )

    record_test(
        "Dataset metadata",
        passed,
        (
            f"HTTP {status}; "
            f"rows={body.get('rows')}; "
            f"columns={body.get('column_count')}; "
            f"validated_columns={len(columns)}"
        ),
    )

    # --------------------------------------------------------
    # TEST 10: PAGINATION
    # --------------------------------------------------------

    status, body = request(
        "/india_state_summary?limit=3&offset=2"
    )

    records = safe_list(
        body,
        "records",
    )

    returned = body.get(
        "returned_rows",
        len(records),
    )

    passed = (
        status == 200
        and body.get("limit") == 3
        and body.get("offset") == 2
        and returned == 3
        and len(records) == 3
    )

    record_test(
        "Pagination",
        passed,
        (
            f"HTTP {status}; "
            f"returned={returned}; "
            f"limit={body.get('limit')}; "
            f"offset={body.get('offset')}"
        ),
    )

    # --------------------------------------------------------
    # TEST 11: INVALID DATASET
    # --------------------------------------------------------

    status, body = request(
        "/dataset_that_does_not_exist"
    )

    record_test(
        "Invalid dataset handling",
        status == 404,
        f"HTTP {status}; expected HTTP 404",
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    total = len(results)

    passed_count = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed_count = total - passed_count

    report = {
        "application": "INFRAWISE",
        "module": "Renewable Energy API",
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
    print("RENEWABLE API VALIDATION SUMMARY")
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
