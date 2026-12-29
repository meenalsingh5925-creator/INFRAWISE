
import json
import urllib.error
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

BASE_URL = "http://127.0.0.1:8000"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = (
    PROJECT_ROOT
    / "data"
    / "reports"
    / "monitoring_api_validation"
)
REPORT_PATH = REPORT_DIR / "monitoring_api_validation.json"

results = []


def request_json(path):
    request = urllib.request.Request(
        BASE_URL + path,
        headers={"Accept": "application/json"}
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(
                response.read().decode("utf-8")
            )
    except urllib.error.HTTPError as error:
        return error.code, {}


def record_test(name, passed, details=""):
    results.append({
        "test": name,
        "status": "PASS" if passed else "FAIL",
        "details": details
    })

    print(
        f"{'PASS' if passed else 'FAIL'}: {name}"
        + (f" | {details}" if details else "")
    )


print("=" * 65)
print("INFRAWISE MONITORING API VALIDATION")
print("=" * 65)

# 1. Monitoring overview
status, overview = request_json("/api/monitoring/")
record_test(
    "Monitoring overview",
    status == 200
    and overview.get("module") == "INFRAWISE System Monitoring API",
    f"HTTP {status}"
)

# 2. Overall status
record_test(
    "Overall monitoring status",
    overview.get("status") == "operational",
    f"status={overview.get('status')}"
)

# 3. Directory health checks
health_checks = overview.get("health_checks", {})
record_test(
    "Required directory availability",
    len(health_checks) == 4
    and all(health_checks.values())
    and not overview.get("failed_checks"),
    f"checks={len(health_checks)}"
)

# 4. Detailed health endpoint
status, health = request_json("/api/monitoring/health")
checks = health.get("checks", {})
record_test(
    "Detailed health endpoint",
    status == 200
    and health.get("status") == "healthy"
    and len(checks) == 5,
    f"HTTP {status}; checks={len(checks)}"
)

# 5. Directory readability
readable = all(
    item.get("exists")
    and item.get("is_directory")
    and item.get("readable")
    for item in checks.values()
)
record_test(
    "Directory existence and readability",
    status == 200 and readable,
    f"directories={len(checks)}"
)

# 6. Storage endpoint
status, storage = request_json("/api/monitoring/storage")
storage_items = storage.get("storage", {})
record_test(
    "Storage monitoring endpoint",
    status == 200 and len(storage_items) == 3,
    f"HTTP {status}; directories={len(storage_items)}"
)

# 7. Storage file counts
total_files = sum(
    item.get("file_count", 0)
    for item in storage_items.values()
)
record_test(
    "Storage file count consistency",
    total_files == storage.get("total_files")
    and total_files > 0,
    f"files={total_files}"
)

# 8. Storage byte totals
total_bytes = sum(
    item.get("size_bytes", 0)
    for item in storage_items.values()
)
record_test(
    "Storage size consistency",
    total_bytes == storage.get("total_size_bytes")
    and total_bytes > 0,
    f"bytes={total_bytes}"
)

# 9. Storage MB conversion
expected_mb = round(total_bytes / (1024 * 1024), 3)
record_test(
    "Storage MB calculation",
    storage.get("total_size_mb") == expected_mb,
    f"size_mb={storage.get('total_size_mb')}"
)

# 10. Pipeline endpoint
status, pipeline = request_json("/api/monitoring/pipeline")
record_test(
    "Pipeline monitoring endpoint",
    status == 200
    and pipeline.get("pipeline_module_exists") is True,
    f"HTTP {status}"
)

# 11. Pipeline tracking honesty
record_test(
    "Pipeline execution tracking disclosure",
    pipeline.get("pipeline_execution_status") == "NOT_TRACKED"
    and pipeline.get("last_execution_timestamp") is None,
    f"status={pipeline.get('pipeline_execution_status')}"
)

# 12. Environment endpoint
status, environment = request_json("/api/monitoring/environment")
record_test(
    "Environment monitoring endpoint",
    status == 200
    and bool(environment.get("python_version"))
    and bool(environment.get("platform")),
    f"HTTP {status}; platform={environment.get('platform')}"
)

# 13. Disk capacity
disk = environment.get("disk", {})
record_test(
    "Disk capacity consistency",
    disk.get("total_bytes", 0)
    == disk.get("used_bytes", 0) + disk.get("free_bytes", 0),
    f"used_percent={disk.get('used_percent')}"
)

# 14. Disk usage percentage
expected_percent = round(
    disk["used_bytes"] / disk["total_bytes"] * 100, 2
) if disk.get("total_bytes") else None

record_test(
    "Disk usage percentage",
    expected_percent is not None
    and disk.get("used_percent") == expected_percent,
    f"percentage={disk.get('used_percent')}"
)

# 15. Existing base health endpoint
status, base_health = request_json("/api/health")
record_test(
    "Existing base health endpoint preserved",
    status == 200 and base_health.get("status") == "healthy",
    f"HTTP {status}"
)

# Summary
total = len(results)
passed = sum(item["status"] == "PASS" for item in results)
failed = total - passed

report = {
    "module": "INFRAWISE Monitoring API",
    "validation_timestamp": datetime.now(timezone.utc).isoformat(),
    "total_tests": total,
    "passed": passed,
    "failed": failed,
    "status": "PASS" if failed == 0 else "FAIL",
    "results": results
}

REPORT_DIR.mkdir(parents=True, exist_ok=True)

with REPORT_PATH.open("w", encoding="utf-8") as file:
    json.dump(report, file, indent=4)

print("\n" + "=" * 65)
print("MONITORING API VALIDATION SUMMARY")
print("=" * 65)
print(f"Total tests: {total}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Status: {report['status']}")
print(f"\nReport saved: {REPORT_PATH}")
