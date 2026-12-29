
import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient

import api.security as security
from api.main import app


# ============================================================
# CONFIGURATION
# ============================================================

REPORT_DIR = (
    PROJECT_ROOT
    / "data"
    / "reports"
    / "security_rbac_validation"
)

REPORT_FILE = REPORT_DIR / "security_rbac_validation.json"
CSV_FILE = REPORT_DIR / "security_rbac_validation.csv"

TEST_KEYS = {
    "test-viewer-key": "viewer",
    "test-analyst-key": "analyst",
    "test-admin-key": "admin",
}

EXPECTED_TEST_COUNT = 17


# ============================================================
# REPORT HELPERS
# ============================================================

def atomic_write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary = path.with_suffix(path.suffix + ".tmp")

    temporary.write_text(
        json.dumps(data, indent=4, default=str),
        encoding="utf-8",
    )

    os.replace(temporary, path)


def atomic_write_csv(path: Path, results: list):
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary = path.with_suffix(path.suffix + ".tmp")

    fields = [
        "test",
        "path",
        "expected_status",
        "actual_status",
        "status",
        "error",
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
        writer.writerows(results)

    os.replace(temporary, path)


# ============================================================
# MAIN VALIDATION
# ============================================================

def main():

    original_auth = security.AUTH_ENABLED
    original_keys = security.API_KEYS

    results = []

    def check(
        client,
        label,
        path,
        expected_status,
        api_key=None,
    ):
        headers = {}

        if api_key:
            headers["X-API-Key"] = api_key

        try:
            response = client.get(
                path,
                headers=headers,
            )

            actual_status = response.status_code
            passed = actual_status == expected_status

            results.append({
                "test": label,
                "path": path,
                "expected_status": expected_status,
                "actual_status": actual_status,
                "status": "PASS" if passed else "FAIL",
                "error": "",
            })

            print(
                f"{'PASS' if passed else 'FAIL'}: "
                f"{label} | HTTP {actual_status}"
            )

        except Exception as exc:

            results.append({
                "test": label,
                "path": path,
                "expected_status": expected_status,
                "actual_status": None,
                "status": "FAIL",
                "error": str(exc),
            })

            print(
                f"FAIL: {label} | {type(exc).__name__}: {exc}"
            )

    print("=" * 70)
    print("INFRAWISE SECURITY AND RBAC VALIDATION")
    print("=" * 70)

    try:

        # Temporarily enable authentication.
        security.AUTH_ENABLED = True
        security.API_KEYS = TEST_KEYS.copy()

        with TestClient(app) as client:

            # ------------------------------------------------
            # AUTHENTICATION
            # ------------------------------------------------

            check(
                client,
                "Missing API key rejected",
                "/api/monitoring/",
                401,
            )

            check(
                client,
                "Invalid API key rejected",
                "/api/monitoring/",
                401,
                "invalid-test-key",
            )

            # ------------------------------------------------
            # VIEWER ROLE
            # ------------------------------------------------

            check(
                client,
                "Viewer can access source registry",
                "/api/sources/registry",
                200,
                "test-viewer-key",
            )

            check(
                client,
                "Viewer can access quality catalog",
                "/api/data-quality/catalog",
                200,
                "test-viewer-key",
            )

            check(
                client,
                "Viewer cannot access source provenance",
                "/api/sources/provenance",
                403,
                "test-viewer-key",
            )

            check(
                client,
                "Viewer cannot access data inventory",
                "/api/data-quality/inventory",
                403,
                "test-viewer-key",
            )

            check(
                client,
                "Viewer cannot access monitoring",
                "/api/monitoring/",
                403,
                "test-viewer-key",
            )

            # ------------------------------------------------
            # ANALYST ROLE
            # ------------------------------------------------

            check(
                client,
                "Analyst can access source provenance",
                "/api/sources/provenance",
                200,
                "test-analyst-key",
            )

            check(
                client,
                "Analyst can access data inventory",
                "/api/data-quality/inventory",
                200,
                "test-analyst-key",
            )

            check(
                client,
                "Analyst cannot access monitoring",
                "/api/monitoring/",
                403,
                "test-analyst-key",
            )

            # ------------------------------------------------
            # ADMIN ROLE
            # ------------------------------------------------

            check(
                client,
                "Admin can access source integrity",
                "/api/sources/integrity",
                200,
                "test-admin-key",
            )

            check(
                client,
                "Admin can access data inventory",
                "/api/data-quality/inventory",
                200,
                "test-admin-key",
            )

            check(
                client,
                "Admin can access monitoring overview",
                "/api/monitoring/",
                200,
                "test-admin-key",
            )

            check(
                client,
                "Admin can access detailed health",
                "/api/monitoring/health",
                200,
                "test-admin-key",
            )

            check(
                client,
                "Admin can access storage monitoring",
                "/api/monitoring/storage",
                200,
                "test-admin-key",
            )

            check(
                client,
                "Admin can access pipeline monitoring",
                "/api/monitoring/pipeline",
                200,
                "test-admin-key",
            )

            check(
                client,
                "Admin can access environment monitoring",
                "/api/monitoring/environment",
                200,
                "test-admin-key",
            )

    except Exception as exc:

        results.append({
            "test": "Security validation execution",
            "path": "",
            "expected_status": None,
            "actual_status": None,
            "status": "FAIL",
            "error": f"{type(exc).__name__}: {exc}",
        })

        print(
            f"\nVALIDATION EXECUTION ERROR: "
            f"{type(exc).__name__}: {exc}"
        )

    finally:

        # Restore original security configuration.
        security.AUTH_ENABLED = original_auth
        security.API_KEYS = original_keys

    # ========================================================
    # SUMMARY
    # ========================================================

    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    failed = sum(
        item["status"] == "FAIL"
        for item in results
    )

    report = {
        "module": "INFRAWISE Security and RBAC Validation",
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "authentication_enabled_during_tests": True,
        "test_api_keys_are_temporary": True,

        "expected_test_count": EXPECTED_TEST_COUNT,
        "total_tests": len(results),
        "passed": passed,
        "failed": failed,

        "role_coverage": [
            "viewer",
            "analyst",
            "admin",
        ],

        "status": (
            "PASS"
            if failed == 0
            and len(results) == EXPECTED_TEST_COUNT
            else "FAIL"
        ),

        "results": results,
    }

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    atomic_write_json(
        REPORT_FILE,
        report,
    )

    atomic_write_csv(
        CSV_FILE,
        results,
    )

    print("\n" + "=" * 70)
    print("SECURITY AND RBAC VALIDATION SUMMARY")
    print("=" * 70)

    print(f"Expected tests: {EXPECTED_TEST_COUNT}")
    print(f"Executed tests: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Status: {report['status']}")

    print(f"\nJSON report: {REPORT_FILE}")
    print(f"CSV report:  {CSV_FILE}")

    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
