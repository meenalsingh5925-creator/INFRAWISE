
"""
INFRAWISE | FORECASTING API VALIDATOR

Validates:
1. Forecasting API overview
2. Forecasting dataset catalog
3. India supply forecast
4. Supply model comparison
5. Supply forecast validation
6. Generation baseline forecast
7. Generation scenario analytics
8. Forecast metadata
9. Forecast pagination
10. Invalid forecast type handling

Exports JSON and CSV validation reports.
"""

import csv
import json
import os
import tempfile
import urllib.error
import urllib.parse
import urllib.request

from datetime import datetime, timezone
from pathlib import Path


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
    / "forecasting_api_validation"
)

JSON_REPORT = (
    REPORT_DIR / "forecasting_api_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "forecasting_api_validation.csv"
)

TIMEOUT = 30

results = []


# ============================================================
# HTTP HELPERS
# ============================================================

def get_json(path):
    """Request JSON and safely handle HTTP and network errors."""

    url = f"{BASE_URL}{path}"

    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "INFRAWISE-API-Validator/1.0",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=TIMEOUT,
        ) as response:

            body = response.read().decode(
                "utf-8",
                errors="replace",
            )

            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                data = {
                    "detail": "Response was not valid JSON",
                    "body_preview": body[:250],
                }

            return response.status, data

    except urllib.error.HTTPError as error:

        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            data = {
                "detail": body[:500],
            }

        return error.code, data

    except Exception as error:
        return 0, {
            "detail": str(error),
            "error_type": type(error).__name__,
        }


# ============================================================
# RESPONSE HELPERS
# ============================================================

def get_columns(data):
    value = data.get("columns", [])

    return value if isinstance(value, list) else []


def get_integer(data, key, default=0):
    try:
        return int(data.get(key, default))
    except (TypeError, ValueError):
        return default


def validate_table_response(data):
    """Check common tabular API response structure."""

    columns = get_columns(data)

    return (
        isinstance(data, dict)
        and len(columns) > 0
        and isinstance(data.get("records"), list)
        and isinstance(data.get("total_rows"), int)
        and isinstance(data.get("returned_rows"), int)
    )


# ============================================================
# RESULT MANAGEMENT
# ============================================================

def record_test(name, passed, detail):
    status = "PASS" if passed else "FAIL"

    results.append({
        "test": name,
        "status": status,
        "detail": str(detail),
    })

    print(
        f"[{status}] {name} | {detail}"
    )


def run_test(name, path, check):
    """Run one successful-response API test."""

    status, data = get_json(path)

    if status != 200:
        record_test(
            name,
            False,
            (
                f"HTTP {status}; "
                f"response={str(data)[:250]}"
            ),
        )
        return data

    if not isinstance(data, dict):
        record_test(
            name,
            False,
            "Response is not a JSON object",
        )
        return {}

    try:
        passed, detail = check(data)

        record_test(
            name,
            passed,
            f"HTTP {status}; {detail}",
        )

    except Exception as error:
        record_test(
            name,
            False,
            (
                f"Validation error: "
                f"{type(error).__name__}: {error}"
            ),
        )

    return data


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
                    "detail",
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

    print("\nINFRAWISE | FORECASTING API VALIDATOR")
    print("=" * 68)

    # --------------------------------------------------------
    # 1. API overview
    # --------------------------------------------------------

    run_test(
        "Forecasting API overview",
        "/api/forecasting/",
        lambda data: (
            (
                data.get("status") == "available"
                and data.get("dataset_count") == 14
            ),
            (
                f"status={data.get('status')}; "
                f"datasets={data.get('dataset_count')}"
            ),
        ),
    )

    # --------------------------------------------------------
    # 2. Catalog
    # --------------------------------------------------------

    run_test(
        "Forecasting dataset catalog",
        "/api/forecasting/catalog",
        lambda data: (
            (
                data.get("total_registered") == 14
                and data.get("available_count") == 14
            ),
            (
                f"registered={data.get('total_registered')}; "
                f"available={data.get('available_count')}"
            ),
        ),
    )

    # --------------------------------------------------------
    # 3. Supply forecast
    # --------------------------------------------------------

    run_test(
        "India supply forecast",
        "/api/forecasting/supply/forecast",
        lambda data: (
            (
                get_integer(data, "total_rows") == 12
                and get_integer(data, "returned_rows") > 0
                and "forecast_energy_requirement"
                in get_columns(data)
                and validate_table_response(data)
            ),
            (
                f"rows={data.get('total_rows')}; "
                f"returned={data.get('returned_rows')}; "
                f"columns={len(get_columns(data))}"
            ),
        ),
    )

    # --------------------------------------------------------
    # 4. Supply model comparison
    # --------------------------------------------------------

    run_test(
        "Supply model comparison",
        "/api/forecasting/supply/model_comparison",
        lambda data: (
            (
                get_integer(data, "total_rows") > 0
                and validate_table_response(data)
            ),
            (
                f"rows={data.get('total_rows')}; "
                f"columns={len(get_columns(data))}"
            ),
        ),
    )

    # --------------------------------------------------------
    # 5. Supply validation
    # --------------------------------------------------------

    run_test(
        "Supply forecast validation",
        "/api/forecasting/supply/validation",
        lambda data: (
            (
                get_integer(data, "total_rows") > 0
                and validate_table_response(data)
            ),
            (
                f"rows={data.get('total_rows')}; "
                f"columns={len(get_columns(data))}"
            ),
        ),
    )

    # --------------------------------------------------------
    # 6. Generation baseline
    # --------------------------------------------------------

    run_test(
        "Generation baseline forecast",
        "/api/forecasting/generation/baseline",
        lambda data: (
            (
                get_integer(data, "total_rows") == 40
                and "forecast_generation_twh"
                in get_columns(data)
                and validate_table_response(data)
            ),
            (
                f"rows={data.get('total_rows')}; "
                f"columns={len(get_columns(data))}"
            ),
        ),
    )

    # --------------------------------------------------------
    # 7. Generation scenarios
    # --------------------------------------------------------

    run_test(
        "Generation scenario analytics",
        "/api/forecasting/generation/scenarios",
        lambda data: (
            (
                get_integer(data, "total_rows") == 15
                and "scenario" in get_columns(data)
                and "year" in get_columns(data)
                and validate_table_response(data)
            ),
            (
                f"rows={data.get('total_rows')}; "
                f"columns={len(get_columns(data))}"
            ),
        ),
    )

    # --------------------------------------------------------
    # 8. Forecast metadata
    # --------------------------------------------------------

    run_test(
        "Forecast metadata",
        "/api/forecasting/supply/forecast/metadata",
        lambda data: (
            (
                isinstance(data, dict)
                and len(data) > 0
            ),
            f"metadata fields={len(data)}",
        ),
    )

    # --------------------------------------------------------
    # 9. Pagination
    # --------------------------------------------------------

    pagination_path = (
        "/api/forecasting/generation/baseline"
        "?limit=5&offset=0"
    )

    run_test(
        "Forecast pagination",
        pagination_path,
        lambda data: (
            (
                data.get("returned_rows") == 5
                and data.get("limit") == 5
                and data.get("offset") == 0
            ),
            (
                f"returned={data.get('returned_rows')}; "
                f"limit={data.get('limit')}; "
                f"offset={data.get('offset')}"
            ),
        ),
    )

    # --------------------------------------------------------
    # 10. Invalid forecast type
    # --------------------------------------------------------

    status, data = get_json(
        "/api/forecasting/unknown/invalid"
    )

    record_test(
        "Invalid forecast type handling",
        status == 404,
        (
            f"HTTP {status}; "
            f"response={str(data)[:200]}"
        ),
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    total = len(results)

    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed = total - passed

    report = {
        "platform": "INFRAWISE",
        "module": "Forecasting API",
        "base_url": BASE_URL,
        "validation_timestamp_utc": datetime.now(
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
        report,
        JSON_REPORT,
    )

    atomic_write_csv(
        results,
        CSV_REPORT,
    )

    print("\n" + "=" * 68)
    print("FORECASTING API VALIDATION SUMMARY")
    print("=" * 68)

    print(f"Total tests: {total}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Status: {report['status']}")

    print("\nREPORTS")
    print(JSON_REPORT)
    print(CSV_REPORT)

    if failed:
        raise SystemExit(
            "FORECASTING API VALIDATION FAILED"
        )

    print("\nFORECASTING API VALIDATOR READY")


if __name__ == "__main__":
    main()
