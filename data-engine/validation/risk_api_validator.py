
"""
INFRAWISE | RISK API VALIDATOR

Validates:
1. Risk API overview
2. Risk dataset catalog
3. Regional risk ranking
4. State risk ranking
5. Annual risk summary
6. Monthly risk priority
7. National monthly risk
8. Data quality metadata
9. Pagination
10. Invalid dataset handling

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
).rstrip("/")

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = (
    PROJECT_ROOT
    / "data"
    / "reports"
    / "risk_api_validation"
)

JSON_REPORT = (
    REPORT_DIR / "risk_api_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "risk_api_validation.csv"
)

TIMEOUT = 30

results = []


# ============================================================
# HTTP REQUEST HANDLER
# ============================================================

def request_json(path):
    """Perform GET request and safely decode JSON."""

    url = f"{BASE_URL}{path}"

    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "INFRAWISE-Risk-Validator/1.0",
        },
        method="GET",
    )

    try:
        with urlopen(request, timeout=TIMEOUT) as response:

            raw = response.read().decode("utf-8")

            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                data = {
                    "error": "Invalid JSON response",
                    "response_preview": raw[:300],
                }

            if not isinstance(data, dict):
                data = {"response": data}

            return response.status, data

    except HTTPError as exc:
        try:
            raw = exc.read().decode("utf-8")
            data = json.loads(raw)

            if not isinstance(data, dict):
                data = {"response": data}

        except Exception:
            data = {"error": str(exc)}

        return exc.code, data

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


def run_test(name, function):

    try:
        passed, details = function()

        record_test(
            name,
            bool(passed),
            details,
        )

    except Exception as exc:

        record_test(
            name,
            False,
            repr(exc),
        )


def safe_list(data, key):
    value = data.get(key, [])

    return value if isinstance(value, list) else []


# ============================================================
# INDIVIDUAL VALIDATION TESTS
# ============================================================

def test_overview():

    status, data = request_json(
        "/api/risk/"
    )

    passed = (
        status == 200
        and data.get("dataset_count") == 6
        and data.get("available_count") == 6
    )

    return passed, (
        f"HTTP {status}; "
        f"datasets={data.get('dataset_count')}; "
        f"available={data.get('available_count')}"
    )


def test_catalog():

    status, data = request_json(
        "/api/risk/catalog"
    )

    datasets = safe_list(
        data,
        "datasets",
    )

    passed = (
        status == 200
        and data.get("total_registered") == 6
        and len(datasets) == 6
    )

    return passed, (
        f"HTTP {status}; "
        f"registered={data.get('total_registered')}"
    )


def test_regional_ranking():

    status, data = request_json(
        "/api/risk/regional_ranking?limit=5"
    )

    columns = safe_list(
        data,
        "columns",
    )

    passed = (
        status == 200
        and data.get("total_rows") == 5
        and data.get("returned_rows") == 5
        and "risk_score" in columns
        and len(safe_list(data, "records")) == 5
    )

    return passed, (
        f"HTTP {status}; "
        f"rows={data.get('returned_rows')}; "
        f"columns={len(columns)}"
    )


def test_state_ranking():

    status, data = request_json(
        "/api/risk/state_ranking?limit=5"
    )

    columns = safe_list(
        data,
        "columns",
    )

    passed = (
        status == 200
        and data.get("total_rows") == 36
        and data.get("returned_rows") == 5
        and "state_normalized" in columns
        and len(safe_list(data, "records")) == 5
    )

    return passed, (
        f"HTTP {status}; "
        f"total={data.get('total_rows')}; "
        f"returned={data.get('returned_rows')}"
    )


def test_annual_summary():

    status, data = request_json(
        "/api/risk/annual_summary"
    )

    columns = safe_list(
        data,
        "columns",
    )

    passed = (
        status == 200
        and data.get("total_rows") == 14
        and "risk_class" in columns
    )

    return passed, (
        f"HTTP {status}; "
        f"rows={data.get('total_rows')}"
    )


def test_monthly_priority():

    status, data = request_json(
        "/api/risk/monthly_priority?limit=10"
    )

    passed = (
        status == 200
        and data.get("total_rows") == 166
        and data.get("returned_rows") == 10
        and len(safe_list(data, "records")) == 10
    )

    return passed, (
        f"HTTP {status}; "
        f"total={data.get('total_rows')}; "
        f"returned={data.get('returned_rows')}"
    )


def test_national_monthly():

    status, data = request_json(
        "/api/risk/national_monthly?limit=5"
    )

    passed = (
        status == 200
        and data.get("total_rows") == 166
        and data.get("returned_rows") == 5
        and len(safe_list(data, "records")) == 5
    )

    return passed, (
        f"HTTP {status}; "
        f"rows={data.get('returned_rows')}"
    )


def test_data_quality_metadata():

    status, data = request_json(
        "/api/risk/data_quality/metadata"
    )

    columns = safe_list(
        data,
        "columns",
    )

    missing_values = data.get(
        "missing_values",
        {},
    )

    passed = (
        status == 200
        and data.get("rows") == 778
        and len(columns) == 27
        and isinstance(missing_values, dict)
    )

    return passed, (
        f"HTTP {status}; "
        f"rows={data.get('rows')}; "
        f"columns={data.get('column_count')}"
    )


def test_pagination():

    status, data = request_json(
        "/api/risk/state_ranking?limit=3&offset=2"
    )

    records = safe_list(
        data,
        "records",
    )

    passed = (
        status == 200
        and data.get("returned_rows") == 3
        and data.get("limit") == 3
        and data.get("offset") == 2
        and len(records) == 3
    )

    return passed, (
        f"HTTP {status}; "
        f"returned={data.get('returned_rows')}; "
        f"limit={data.get('limit')}; "
        f"offset={data.get('offset')}"
    )


def test_invalid_dataset():

    status, data = request_json(
        "/api/risk/unknown_dataset"
    )

    passed = status == 404

    return passed, (
        f"HTTP {status}; expected HTTP 404"
    )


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

    print("\nINFRAWISE | RISK API VALIDATOR")
    print("=" * 68)

    run_test(
        "Risk API overview",
        test_overview,
    )

    run_test(
        "Risk dataset catalog",
        test_catalog,
    )

    run_test(
        "Regional risk ranking",
        test_regional_ranking,
    )

    run_test(
        "State risk ranking",
        test_state_ranking,
    )

    run_test(
        "Annual risk summary",
        test_annual_summary,
    )

    run_test(
        "Monthly risk priority",
        test_monthly_priority,
    )

    run_test(
        "National monthly risk",
        test_national_monthly,
    )

    run_test(
        "Data quality metadata",
        test_data_quality_metadata,
    )

    run_test(
        "Risk pagination",
        test_pagination,
    )

    run_test(
        "Invalid dataset handling",
        test_invalid_dataset,
    )

    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    total = len(results)

    passed_count = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed_count = total - passed_count

    report = {
        "application": "INFRAWISE",
        "module": "Risk API",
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
    print("RISK API VALIDATION SUMMARY")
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
