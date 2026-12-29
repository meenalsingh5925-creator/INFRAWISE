
"""
INFRAWISE | API REGISTRY VALIDATOR

Validates:
- Registry overview
- Endpoint listing and pagination
- Domain filtering
- HTTP method filtering
- Domain summary
- OpenAPI summary
- System endpoint registration
- Core API router registration
- Endpoint metadata structure
- Invalid domain handling
- OpenAPI path count consistency

Produces JSON and CSV reports.
"""

import json
import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path

import requests
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

BASE_URL = os.getenv(
    "INFRAWISE_API_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

TIMEOUT = 30

REPORT_DIR = (
    ROOT / "data" / "reports"
    / "api_registry_validation"
)

JSON_REPORT = (
    REPORT_DIR / "api_registry_validation.json"
)

CSV_REPORT = (
    REPORT_DIR / "api_registry_validation.csv"
)

REQUIRED_DOMAINS = [
    "datasets",
    "analytics",
    "forecasting",
    "risk",
    "reliability",
    "renewable",
    "anomalies",
    "geospatial",
    "data-quality",
    "sources",
    "monitoring",
    "registry",
    "security",
]


# ============================================================
# RESULT MANAGEMENT
# ============================================================

def check(results, name, condition, details=""):
    """Record one validation result."""

    status = "PASS" if condition else "FAIL"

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
    """Request an endpoint and safely parse its JSON."""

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


def endpoint_identity(item):
    """Create a stable endpoint identity."""

    if not isinstance(item, dict):
        return None

    return (
        item.get("method"),
        item.get("path"),
    )


# ============================================================
# REPORT EXPORT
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
    print("INFRAWISE API REGISTRY VALIDATION")
    print("=" * 68)

    try:
        session = requests.Session()

        # ----------------------------------------------------
        # 1. Registry overview
        # ----------------------------------------------------

        try:
            response, overview = get_json(
                session,
                "/api/registry/",
            )

            check(
                results,
                "Registry overview",
                (
                    response.status_code == 200
                    and "total_paths" in overview
                    and "total_operations" in overview
                ),
                (
                    f"HTTP {response.status_code}; "
                    f"Paths={overview.get('total_paths')}; "
                    f"operations={overview.get('total_operations')}"
                ),
            )

        except Exception as error:
            overview = {}

            check(
                results,
                "Registry overview",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 2. Endpoint listing
        # ----------------------------------------------------

        try:
            response, endpoint_data = get_json(
                session,
                "/api/registry/endpoints",
                {
                    "limit": 10,
                    "offset": 0,
                },
            )

            endpoints = endpoint_data.get(
                "endpoints",
                [],
            )

            if not isinstance(endpoints, list):
                endpoints = []

            check(
                results,
                "Endpoint listing",
                (
                    response.status_code == 200
                    and len(endpoints) > 0
                ),
                (
                    f"HTTP {response.status_code}; "
                    f"Returned={len(endpoints)}"
                ),
            )

        except Exception as error:
            endpoint_data = {}
            endpoints = []

            check(
                results,
                "Endpoint listing",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 3. Endpoint pagination
        # ----------------------------------------------------

        try:
            response_one, page_one = get_json(
                session,
                "/api/registry/endpoints",
                {
                    "limit": 5,
                    "offset": 0,
                },
            )

            response_two, page_two = get_json(
                session,
                "/api/registry/endpoints",
                {
                    "limit": 5,
                    "offset": 5,
                },
            )

            first = page_one.get(
                "endpoints",
                [],
            )

            second = page_two.get(
                "endpoints",
                [],
            )

            if not isinstance(first, list):
                first = []

            if not isinstance(second, list):
                second = []

            first_keys = {
                endpoint_identity(item)
                for item in first
            }

            second_keys = {
                endpoint_identity(item)
                for item in second
            }

            first_keys.discard(None)
            second_keys.discard(None)

            check(
                results,
                "Endpoint pagination",
                (
                    response_one.status_code == 200
                    and response_two.status_code == 200
                    and len(first) <= 5
                    and len(second) <= 5
                    and first_keys.isdisjoint(second_keys)
                ),
                (
                    f"Page 1={len(first)}; "
                    f"Page 2={len(second)}"
                ),
            )

        except Exception as error:
            check(
                results,
                "Endpoint pagination",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 4. Analytics domain filtering
        # ----------------------------------------------------

        try:
            response, analytics_data = get_json(
                session,
                "/api/registry/endpoints",
                {
                    "domain": "analytics",
                },
            )

            analytics_endpoints = analytics_data.get(
                "endpoints",
                [],
            )

            if not isinstance(analytics_endpoints, list):
                analytics_endpoints = []

            valid = (
                len(analytics_endpoints) > 0
                and all(
                    isinstance(item, dict)
                    and item.get("path", "").startswith(
                        "/api/analytics/"
                    )
                    for item in analytics_endpoints
                )
            )

            check(
                results,
                "Analytics domain filter",
                (
                    response.status_code == 200
                    and valid
                ),
                f"Returned={len(analytics_endpoints)}",
            )

        except Exception as error:
            check(
                results,
                "Analytics domain filter",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 5. HTTP method filtering
        # ----------------------------------------------------

        try:
            response, get_data = get_json(
                session,
                "/api/registry/endpoints",
                {
                    "method": "GET",
                },
            )

            get_endpoints = get_data.get(
                "endpoints",
                [],
            )

            if not isinstance(get_endpoints, list):
                get_endpoints = []

            valid = (
                len(get_endpoints) > 0
                and all(
                    isinstance(item, dict)
                    and str(
                        item.get("method", "")
                    ).upper() == "GET"
                    for item in get_endpoints
                )
            )

            check(
                results,
                "HTTP method filter",
                (
                    response.status_code == 200
                    and valid
                ),
                f"GET endpoints={len(get_endpoints)}",
            )

        except Exception as error:
            check(
                results,
                "HTTP method filter",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 6. Domain summary
        # ----------------------------------------------------

        try:
            response, domain_data = get_json(
                session,
                "/api/registry/domains",
            )

            domains = domain_data.get(
                "domains",
                [],
            )

            if not isinstance(domains, list):
                domains = []

            check(
                results,
                "Domain summary",
                (
                    response.status_code == 200
                    and len(domains) > 0
                ),
                f"Domains={len(domains)}",
            )

        except Exception as error:
            check(
                results,
                "Domain summary",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 7. OpenAPI summary
        # ----------------------------------------------------

        try:
            response, openapi_data = get_json(
                session,
                "/api/registry/openapi",
            )

            check(
                results,
                "OpenAPI summary",
                (
                    response.status_code == 200
                    and "openapi_version" in openapi_data
                ),
                (
                    f"HTTP {response.status_code}; "
                    f"OpenAPI version="
                    f"{openapi_data.get('openapi_version')}"
                ),
            )

        except Exception as error:
            check(
                results,
                "OpenAPI summary",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 8. System endpoints registered
        # ----------------------------------------------------

        try:
            response, all_data = get_json(
                session,
                "/api/registry/endpoints",
                {
                    "limit": 500,
                    "offset": 0,
                },
            )

            all_endpoints = all_data.get(
                "endpoints",
                [],
            )

            if not isinstance(all_endpoints, list):
                all_endpoints = []

            registered_paths = {
                item.get("path")
                for item in all_endpoints
                if isinstance(item, dict)
            }

            required_paths = {
                "/",
                "/api/health",
                "/api/info",
            }

            missing = required_paths - registered_paths

            check(
                results,
                "System endpoints registered",
                (
                    response.status_code == 200
                    and not missing
                ),
                f"Missing={sorted(missing)}",
            )

        except Exception as error:
            all_endpoints = []

            check(
                results,
                "System endpoints registered",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 9. Core API domains registered
        # ----------------------------------------------------

        try:
            if not all_endpoints:
                response, all_data = get_json(
                    session,
                    "/api/registry/endpoints",
                    {
                        "limit": 500,
                        "offset": 0,
                    },
                )

                all_endpoints = all_data.get(
                    "endpoints",
                    [],
                )

            paths = {
                item.get("path", "")
                for item in all_endpoints
                if isinstance(item, dict)
            }

            missing = [
                domain
                for domain in REQUIRED_DOMAINS
                if not any(
                    path.startswith(
                        f"/api/{domain}/"
                    )
                    or path == f"/api/{domain}/"
                    for path in paths
                )
            ]

            check(
                results,
                "Core API domains registered",
                not missing,
                f"Missing={missing}",
            )

        except Exception as error:
            check(
                results,
                "Core API domains registered",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 10. Endpoint metadata structure
        # ----------------------------------------------------

        try:
            sample = (
                endpoints[0]
                if endpoints
                else {}
            )

            required_fields = {
                "path",
                "method",
                "tags",
                "response_codes",
            }

            missing = (
                required_fields - set(sample.keys())
                if isinstance(sample, dict)
                else required_fields
            )

            check(
                results,
                "Endpoint metadata structure",
                (
                    bool(endpoints)
                    and not missing
                ),
                f"Missing fields={sorted(missing)}",
            )

        except Exception as error:
            check(
                results,
                "Endpoint metadata structure",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 11. Invalid domain filter
        # ----------------------------------------------------

        try:
            response, invalid_data = get_json(
                session,
                "/api/registry/endpoints",
                {
                    "domain": "nonexistent_domain",
                },
            )

            invalid_endpoints = invalid_data.get(
                "endpoints",
                [],
            )

            if not isinstance(invalid_endpoints, list):
                invalid_endpoints = []

            check(
                results,
                "Invalid domain filter",
                (
                    response.status_code == 200
                    and len(invalid_endpoints) == 0
                ),
                f"Returned={len(invalid_endpoints)}",
            )

        except Exception as error:
            check(
                results,
                "Invalid domain filter",
                False,
                repr(error),
            )

        # ----------------------------------------------------
        # 12. OpenAPI path count consistency
        # ----------------------------------------------------

        try:
            response, schema = get_json(
                session,
                "/api/openapi.json",
            )

            actual_path_count = len(
                schema.get("paths", {})
            )

            reported_path_count = overview.get(
                "total_paths"
            )

            check(
                results,
                "OpenAPI path count consistency",
                (
                    response.status_code == 200
                    and reported_path_count == actual_path_count
                ),
                (
                    f"Registry={reported_path_count}; "
                    f"OpenAPI={actual_path_count}"
                ),
            )

        except Exception as error:
            check(
                results,
                "OpenAPI path count consistency",
                False,
                repr(error),
            )

    except Exception as error:
        check(
            results,
            "API registry validation execution",
            False,
            f"{type(error).__name__}: {error}",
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
        "module": "API Integration and Endpoint Registry",
        "base_url": BASE_URL,
        "timestamp_utc": datetime.now(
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
    print("API REGISTRY VALIDATION SUMMARY")
    print("=" * 68)

    print(f"Total tests: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Status: {report['status']}")

    print("\nREPORTS")
    print(JSON_REPORT)
    print(CSV_REPORT)

    if failed:
        raise SystemExit(1)

    print("\nAPI REGISTRY VALIDATOR READY")


if __name__ == "__main__":
    main()
