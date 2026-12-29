
"""
INFRAWISE | BACKEND INTEGRATION AUDIT

Audits:
1. Required project directories
2. Python module imports
3. Third-party dependencies
4. Source registry availability and JSON validity
5. Raw and processed dataset availability

This is a structural audit. It does not establish
analytical validity, model accuracy, or source correctness.
"""

from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
import importlib
import importlib.util
import json
import os
import sys
import tempfile

# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = PROJECT_ROOT / "data" / "reports" / "integration"
JSON_REPORT = REPORT_DIR / "backend_integration_audit.json"
CSV_REPORT = REPORT_DIR / "backend_integration_audit.csv"

MODULE_VERSION = "2.0.0"

REQUIRED_DIRECTORIES = [
    "data/raw/india",
    "data/raw/global",
    "data/processed",
    "data/external",
    "ingestion",
    "processing",
    "schemas",
    "validation",
    "config",
    "api",
]

REQUIRED_MODULES = [
    "ingestion.india_sources",
    "ingestion.global_sources",
    "ingestion.india_data_catalog",
    "ingestion.data_ingestor",
    "ingestion.source_registry_manager",
    "ingestion.source_downloader",
    "ingestion.provenance_tracker",
    "ingestion.acquisition_manager",
    "schemas.electricity_schema",
    "validation.electricity_validator",
    "validation.data_inventory",
    "validation.quality_rules",
    "validation.pipeline_validator",
    "validation.india_metric_contract_validator",
    "validation.india_supply_anomaly_audit",
    "validation.downstream_integration_audit",
    "validation.downstream_schema_compatibility_audit",
    "validation.integration_audit",
    "processing.data_cleaner",
    "processing.dataset_classifier",
    "processing.dataset_merger",
    "processing.demand_analyzer",
    "processing.ember_global_processor",
    "processing.global_carbon_intensity_analyzer",
    "processing.global_electricity_analytics",
    "processing.global_energy_transition_analyzer",
    "processing.india_anomaly_detection",
    "processing.india_dataset_integration",
    "processing.india_demand_analytics",
    "processing.india_demand_supply",
    "processing.india_demand_supply_processor",
    "processing.india_demand_supply_risk_engine",
    "processing.india_forecast_final_audit",
    "processing.india_generation_demand_integration",
    "processing.india_generation_forecasting",
    "processing.india_generation_insights",
    "processing.india_generation_processor",
    "processing.india_generation_state_analyzer",
    "processing.india_metric_contract_registry",
    "processing.india_reliability_analytics",
    "processing.india_renewable_analytics",
    "processing.india_supply_forecasting",
    "processing.india_supply_seasonality_analyzer",
    "processing.india_supply_trend_analyzer",
    "processing.global_energy_transition_analyzer",
    "config.settings",
]

# Python import names differ from some package names.
REQUIRED_DEPENDENCIES = {
    "pandas": "pandas",
    "numpy": "numpy",
    "pyarrow": "pyarrow",
    "requests": "requests",
    "openpyxl": "openpyxl",
    "pydantic": "pydantic",
    "python-dotenv": "dotenv",
    "scikit-learn": "sklearn",
    "fastapi": "fastapi",
    "uvicorn": "uvicorn",
}


REGISTRY_FILES = [
    "data/source_registry_india.json",
    "data/source_registry_global.json",
    "data/master_source_registry.json",
]


# ============================================================
# EXPORT HELPERS
# ============================================================

def atomic_write_json(data, output_path):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".tmp",
            dir=output_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)

            json.dump(
                data,
                temporary_file,
                indent=4,
                ensure_ascii=False,
                allow_nan=False,
            )

        os.replace(temporary_path, output_path)

    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def atomic_write_csv(dataframe, output_path):
    output_path.parent.mkdir(parents=True, exist_ok=True)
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
            temporary_path = Path(temporary_file.name)
            dataframe.to_csv(temporary_file, index=False)

        os.replace(temporary_path, output_path)

    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


# ============================================================
# AUDIT RECORDS
# ============================================================

AUDIT_RECORDS = []


def record_check(category, name, status, details=None):
    AUDIT_RECORDS.append({
        "category": category,
        "name": name,
        "status": status,
        "details": details or "",
    })


# ============================================================
# DIRECTORY AUDIT
# ============================================================

def check_directories():
    print("\n1. DIRECTORY AUDIT")
    print("-" * 60)

    passed = 0

    for directory in REQUIRED_DIRECTORIES:
        path = PROJECT_ROOT / directory

        if path.is_dir():
            status = "PASS"
            passed += 1
            print(f"[PASS] {directory}")
        else:
            status = "FAIL"
            print(f"[FAIL] {directory}")

        record_check(
            "DIRECTORY",
            directory,
            status,
            str(path),
        )

    return passed, len(REQUIRED_DIRECTORIES)


# ============================================================
# MODULE IMPORT AUDIT
# ============================================================

def check_modules():
    print("\n2. PYTHON MODULE IMPORT AUDIT")
    print("-" * 60)

    passed = 0

    project_path = str(PROJECT_ROOT)

    if project_path not in sys.path:
        sys.path.insert(0, project_path)

    for module_name in REQUIRED_MODULES:
        try:
            importlib.import_module(module_name)

            print(f"[PASS] {module_name}")
            record_check(
                "PYTHON_MODULE",
                module_name,
                "PASS",
            )
            passed += 1

        except Exception as error:
            message = (
                f"{type(error).__name__}: {error}"
            )

            print(f"[FAIL] {module_name}")
            print(f"       {message}")

            record_check(
                "PYTHON_MODULE",
                module_name,
                "FAIL",
                message,
            )

    return passed, len(REQUIRED_MODULES)


# ============================================================
# DEPENDENCY AUDIT
# ============================================================

def check_dependencies():
    print("\n3. THIRD-PARTY DEPENDENCY AUDIT")
    print("-" * 60)

    passed = 0

    for package_name, import_name in REQUIRED_DEPENDENCIES.items():
        try:
            available = (
                importlib.util.find_spec(import_name)
                is not None
            )

            if available:
                print(f"[PASS] {package_name}")
                record_check(
                    "DEPENDENCY",
                    package_name,
                    "PASS",
                    f"Import name: {import_name}",
                )
                passed += 1

            else:
                print(f"[FAIL] {package_name}")
                record_check(
                    "DEPENDENCY",
                    package_name,
                    "FAIL",
                    f"Import name not found: {import_name}",
                )

        except (ImportError, ValueError, ModuleNotFoundError) as error:
            print(f"[FAIL] {package_name}: {error}")

            record_check(
                "DEPENDENCY",
                package_name,
                "FAIL",
                str(error),
            )

    return passed, len(REQUIRED_DEPENDENCIES)


# ============================================================
# SOURCE REGISTRY AUDIT
# ============================================================

def check_registries():
    print("\n4. SOURCE REGISTRY AUDIT")
    print("-" * 60)

    passed = 0

    for relative_path in REGISTRY_FILES:
        path = PROJECT_ROOT / relative_path

        if not path.is_file():
            print(f"[PENDING] {relative_path}")

            record_check(
                "REGISTRY",
                relative_path,
                "PENDING",
                "Registry file has not been generated.",
            )
            continue

        try:
            with path.open("r", encoding="utf-8") as file:
                content = json.load(file)

            if isinstance(content, (list, dict)):
                print(f"[PASS] {relative_path}")

                record_check(
                    "REGISTRY",
                    relative_path,
                    "PASS",
                    "Valid JSON list or object.",
                )
                passed += 1

            else:
                print(f"[FAIL] {relative_path}")

                record_check(
                    "REGISTRY",
                    relative_path,
                    "FAIL",
                    "Unexpected JSON root type.",
                )

        except (json.JSONDecodeError, OSError) as error:
            print(f"[FAIL] {relative_path}: {error}")

            record_check(
                "REGISTRY",
                relative_path,
                "FAIL",
                str(error),
            )

    return passed, len(REGISTRY_FILES)


# ============================================================
# DATA AVAILABILITY AUDIT
# ============================================================

def count_files(directory):
    path = PROJECT_ROOT / directory

    if not path.is_dir():
        return 0

    return sum(
        1
        for item in path.rglob("*")
        if item.is_file()
        and not item.name.startswith(".")
    )


def check_data_availability():
    print("\n5. DATA AVAILABILITY AUDIT")
    print("-" * 60)

    india_files = count_files("data/raw/india")
    global_files = count_files("data/raw/global")
    processed_files = count_files("data/processed")

    external_files = count_files("data/external")

    counts = {
        "india_raw_files": india_files,
        "global_raw_files": global_files,
        "processed_files": processed_files,
        "external_files": external_files,
    }

    for name, count in counts.items():
        print(f"{name}: {count}")

        status = "PASS" if count > 0 else "PENDING"

        record_check(
            "DATA_AVAILABILITY",
            name,
            status,
            f"{count} files detected.",
        )

    return counts


# ============================================================
# FINAL REPORT
# ============================================================

def build_report(
    directory_result,
    module_result,
    dependency_result,
    registry_result,
    data_result,
):
    status_counts = {}

    for record in AUDIT_RECORDS:
        status = record["status"]
        status_counts[status] = (
            status_counts.get(status, 0) + 1
        )

    passed = status_counts.get("PASS", 0)
    failed = status_counts.get("FAIL", 0)
    pending = status_counts.get("PENDING", 0)

    if failed:
        overall_status = "INVESTIGATION_REQUIRED"
    elif pending:
        overall_status = "STRUCTURAL_AUDIT_WITH_PENDING_ITEMS"
    else:
        overall_status = "STRUCTURAL_AUDIT_PASSED"

    return {
        "project": "INFRAWISE",
        "module": "BACKEND_INTEGRATION_AUDIT",
        "module_version": MODULE_VERSION,

        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "overall_status": overall_status,

        "summary": {
            "checks_passed": passed,
            "checks_failed": failed,
            "checks_pending": pending,
            "total_checks": len(AUDIT_RECORDS),
        },

        "category_summary": {
            "directories": {
                "passed": directory_result[0],
                "total": directory_result[1],
            },
            "modules": {
                "passed": module_result[0],
                "total": module_result[1],
            },
            "dependencies": {
                "passed": dependency_result[0],
                "total": dependency_result[1],
            },
            "registries": {
                "passed": registry_result[0],
                "total": registry_result[1],
            },
        },

        "data_availability": data_result,

        "checks": AUDIT_RECORDS.copy(),

        "limitations": [
            "Successful imports do not establish analytical validity.",
            "Dependency availability does not establish version compatibility.",
            "Registry JSON validity does not establish source accuracy.",
            "File presence does not establish dataset quality.",
            "No model accuracy or forecast performance is evaluated.",
            "This audit does not modify source or processed datasets.",
        ],
    }


# ============================================================
# MAIN
# ============================================================

def run_audit():
    AUDIT_RECORDS.clear()

    print("\n" + "=" * 70)
    print("INFRAWISE | BACKEND INTEGRATION AUDIT")
    print("=" * 70)

    directory_result = check_directories()
    module_result = check_modules()
    dependency_result = check_dependencies()
    registry_result = check_registries()
    data_result = check_data_availability()

    report = build_report(
        directory_result,
        module_result,
        dependency_result,
        registry_result,
        data_result,
    )

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    audit_dataframe = pd.DataFrame(
        AUDIT_RECORDS
    )

    atomic_write_csv(
        audit_dataframe,
        CSV_REPORT,
    )

    atomic_write_json(
        report,
        JSON_REPORT,
    )

    print("\n6. FINAL AUDIT SUMMARY")
    print("=" * 70)

    print(
        json.dumps(
            report["summary"],
            indent=4,
        )
    )

    print("\nOVERALL STATUS")
    print(report["overall_status"])

    print("\nDATA STATUS")
    print(json.dumps(data_result, indent=4))

    print("\nREPORTS")
    print(CSV_REPORT)
    print(JSON_REPORT)

    print("\nNOTE")
    print(
        "Successful imports do not establish analytical validity."
    )
    print(
        "Real datasets and model validation remain separate requirements."
    )

    print("\nBACKEND INTEGRATION AUDIT MODULE READY")
    print("=" * 70)

    return report


if __name__ == "__main__":
    run_audit()
