
import csv
import json
import os
import urllib.error
import urllib.request

from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import quote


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
    / "source_management_api_validation"
)

REPORT_PATH = REPORT_DIR / "source_management_api_validation.json"
CSV_PATH = REPORT_DIR / "source_management_api_validation.csv"

TIMEOUT = 30

results = []


# ============================================================
# HTTP HELPERS
# ============================================================

def request_json(path):

    url = BASE_URL + path

    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "INFRAWISE-Source-Validator/1.0",
        },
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
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = {"detail": body}

            return response.status, payload

    except urllib.error.HTTPError as error:

        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            payload = {"detail": body}

        return error.code, payload

    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
    ) as error:

        return None, {
            "error": str(error),
            "error_type": type(error).__name__,
        }

    except Exception as error:

        return None, {
            "error": str(error),
            "error_type": type(error).__name__,
        }


# ============================================================
# TEST HELPERS
# ============================================================

def record_test(name, passed, details=""):

    results.append({
        "test": name,
        "status": "PASS" if passed else "FAIL",
        "details": str(details),
    })

    print(
        f"{'PASS' if passed else 'FAIL'}: {name}"
        + (f" | {details}" if details else "")
    )


def status_text(status):

    return (
        f"HTTP {status}"
        if status is not None
        else "HTTP REQUEST FAILED"
    )


# ============================================================
# REPORT HELPERS
# ============================================================

def atomic_write_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    temporary.write_text(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
            default=str,
        ),
        encoding="utf-8",
    )

    os.replace(temporary, path)


def atomic_write_csv(path, rows):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    fields = [
        "test",
        "status",
        "details",
    ]

    with temporary.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields,
            extrasaction="ignore",
        )

        writer.writeheader()
        writer.writerows(rows)

    os.replace(temporary, path)


# ============================================================
# VALIDATION
# ============================================================

def main():

    print("=" * 70)
    print("INFRAWISE SOURCE MANAGEMENT API VALIDATION")
    print("=" * 70)

    print(f"API: {BASE_URL}")
    print()

    # --------------------------------------------------------
    # 1. API OVERVIEW
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/"
    )

    record_test(
        "Source API overview",
        status == 200
        and data.get("status") == "operational",
        status_text(status),
    )

    # --------------------------------------------------------
    # 2. MASTER REGISTRY
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/registry?scope=master"
    )

    record_test(
        "Master registry",
        status == 200
        and data.get("total_sources") == 6,
        f"{status_text(status)}; "
        f"sources={data.get('total_sources')}",
    )

    # --------------------------------------------------------
    # 3. INDIA REGISTRY
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/registry?scope=india"
    )

    record_test(
        "India registry",
        status == 200
        and data.get("total_sources") == 3,
        f"{status_text(status)}; "
        f"sources={data.get('total_sources')}",
    )

    # --------------------------------------------------------
    # 4. GLOBAL REGISTRY
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/registry?scope=global"
    )

    record_test(
        "Global registry",
        status == 200
        and data.get("total_sources") == 3,
        f"{status_text(status)}; "
        f"sources={data.get('total_sources')}",
    )

    # --------------------------------------------------------
    # 5. REGISTRY CONSISTENCY
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/"
    )

    registered = data.get(
        "registered_sources",
        {},
    )

    consistent = (
        registered.get("master")
        == (
            registered.get("india", 0)
            + registered.get("global", 0)
        )
        and data.get(
            "source_registry_consistency"
        ) == "CONSISTENT"
    )

    record_test(
        "Registry consistency",
        status == 200 and consistent,
        (
            f"master={registered.get('master')}; "
            f"India={registered.get('india')}; "
            f"Global={registered.get('global')}"
        ),
    )

    # --------------------------------------------------------
    # 6. CEA SOURCE LOOKUP
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/registry/IND_CEA"
    )

    record_test(
        "CEA source lookup",
        status == 200
        and data.get(
            "source", {}
        ).get("source_id") == "IND_CEA"
        and data.get(
            "acquisition_status"
        ) == "NOT_YET_ACQUIRED",
        (
            f"{status_text(status)}; "
            f"status={data.get('acquisition_status')}"
        ),
    )

    # --------------------------------------------------------
    # 7. EMBER SOURCE LOOKUP
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/registry/GLOBAL_EMBER"
    )

    record_test(
        "Ember source lookup",
        status == 200
        and data.get(
            "source", {}
        ).get("source_id") == "GLOBAL_EMBER"
        and data.get(
            "acquisition_status"
        ) == "ACQUIRED",
        (
            f"{status_text(status)}; "
            f"status={data.get('acquisition_status')}"
        ),
    )

    # --------------------------------------------------------
    # 8. UNKNOWN SOURCE
    # --------------------------------------------------------

    status, _ = request_json(
        "/api/sources/registry/INVALID_SOURCE"
    )

    record_test(
        "Invalid source handling",
        status == 404,
        status_text(status),
    )

    # --------------------------------------------------------
    # 9. PROVENANCE LISTING
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/provenance"
    )

    records = data.get(
        "records",
        [],
    )

    record_test(
        "Provenance listing",
        status == 200
        and data.get("total_records") == 1
        and len(records) == 1,
        (
            f"{status_text(status)}; "
            f"records={len(records)}"
        ),
    )

    # --------------------------------------------------------
    # 10. PROVENANCE METADATA
    # --------------------------------------------------------

    expected_file = "ember_global_yearly_electricity.csv"

    provenance_record = (
        records[0]
        if records and isinstance(records[0], dict)
        else {}
    )

    required_fields = [
        "file_name",
        "file_path",
        "source_id",
        "source_url",
        "data_scope",
        "acquisition_method",
        "file_size_bytes",
        "sha256",
        "collection_date",
    ]

    complete = all(
        provenance_record.get(field) is not None
        and provenance_record.get(field) != ""
        for field in required_fields
    )

    record_test(
        "Provenance metadata completeness",
        complete
        and provenance_record.get(
            "file_name"
        ) == expected_file,
        f"Required fields checked={len(required_fields)}",
    )

    # --------------------------------------------------------
    # 11. INDIVIDUAL PROVENANCE
    # --------------------------------------------------------

    encoded_file = quote(
        expected_file,
        safe="",
    )

    status, data = request_json(
        f"/api/sources/provenance/{encoded_file}"
    )

    record_test(
        "Individual provenance lookup",
        status == 200
        and data.get(
            "record", {}
        ).get("file_name") == expected_file,
        status_text(status),
    )

    # --------------------------------------------------------
    # 12. INTEGRITY ENDPOINT
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/integrity"
    )

    integrity_results = data.get(
        "results",
        [],
    )

    record_test(
        "Integrity endpoint",
        status == 200
        and data.get("total_datasets") == 1
        and len(integrity_results) == 1,
        (
            f"{status_text(status)}; "
            f"datasets={len(integrity_results)}"
        ),
    )

    # --------------------------------------------------------
    # 13. SHA-256 VERIFICATION
    # --------------------------------------------------------

    integrity = (
        integrity_results[0]
        if integrity_results
        and isinstance(integrity_results[0], dict)
        else {}
    )

    record_test(
        "SHA-256 checksum verification",
        integrity.get("status") == "VERIFIED"
        and integrity.get(
            "checksum_verified"
        ) is True
        and integrity.get(
            "actual_sha256"
        ) == provenance_record.get("sha256"),
        f"status={integrity.get('status')}",
    )

    # --------------------------------------------------------
    # 14. PROVENANCE PAGINATION
    # --------------------------------------------------------

    status, data = request_json(
        "/api/sources/provenance?limit=1&offset=0"
    )

    paginated_records = data.get(
        "records",
        [],
    )

    record_test(
        "Provenance pagination",
        status == 200
        and data.get("limit") == 1
        and data.get("offset") == 0
        and len(paginated_records) <= 1,
        (
            f"{status_text(status)}; "
            f"returned={len(paginated_records)}"
        ),
    )

    # --------------------------------------------------------
    # 15. INVALID PROVENANCE FILE
    # --------------------------------------------------------

    status, _ = request_json(
        "/api/sources/provenance/invalid_file.csv"
    )

    record_test(
        "Invalid provenance file handling",
        status == 404,
        status_text(status),
    )

    # --------------------------------------------------------
    # 16. INVALID REGISTRY SCOPE
    # --------------------------------------------------------

    status, _ = request_json(
        "/api/sources/registry?scope=invalid"
    )

    record_test(
        "Invalid registry scope handling",
        status == 422,
        status_text(status),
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

    report = {
        "module": "INFRAWISE Source Management API",
        "validation_timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "base_url": BASE_URL,

        "expected_tests": 16,
        "total_tests": total,
        "passed": passed,
        "failed": failed,

        "status": (
            "PASS"
            if failed == 0 and total == 16
            else "FAIL"
        ),

        "results": results,
    }

    atomic_write_json(
        REPORT_PATH,
        report,
    )

    atomic_write_csv(
        CSV_PATH,
        results,
    )

    print("\n" + "=" * 70)
    print("SOURCE MANAGEMENT API VALIDATION SUMMARY")
    print("=" * 70)

    print(f"Expected tests: 16")
    print(f"Executed tests: {total}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Status: {report['status']}")

    print(f"\nJSON report: {REPORT_PATH}")
    print(f"CSV report:  {CSV_PATH}")

    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
