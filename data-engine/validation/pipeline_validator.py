
"""
INFRAWISE | PIPELINE READINESS VALIDATOR

Validates:
1. Required data directories
2. Core ingestion and processing modules
3. Validation and schema modules
4. Central configuration
5. Source registry availability
6. Supported file formats
7. Python import readiness

This is a structural readiness audit, not a scientific
or analytical validation of the underlying datasets.
"""

from pathlib import Path
from datetime import datetime, timezone
import importlib
import json
import os
import tempfile

import pandas as pd

from config.settings import (
    INDIA_RAW_DIR,
    GLOBAL_RAW_DIR,
    PROCESSED_DATA_DIR,
    INDIA_SOURCE_REGISTRY,
    GLOBAL_SOURCE_REGISTRY,
    SUPPORTED_FILE_FORMATS,
)


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

REPORT_DIR = (
    BASE_DIR
    / "data"
    / "reports"
    / "pipeline_validation"
)

JSON_REPORT = REPORT_DIR / "pipeline_readiness_report.json"
CSV_REPORT = REPORT_DIR / "pipeline_readiness_report.csv"

MODULE_VERSION = "2.0.0"


REQUIRED_DIRECTORIES = {
    "India raw-data directory": INDIA_RAW_DIR,
    "Global raw-data directory": GLOBAL_RAW_DIR,
    "Processed-data directory": PROCESSED_DATA_DIR,
    "Ingestion directory": BASE_DIR / "ingestion",
    "Processing directory": BASE_DIR / "processing",
    "Validation directory": BASE_DIR / "validation",
    "Schemas directory": BASE_DIR / "schemas",
    "Configuration directory": BASE_DIR / "config",
}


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
    "config.settings",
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
# CHECK HELPERS
# ============================================================

def check_directory(path):
    return (
        path.exists()
        and path.is_dir()
    )


def check_module_file(module_name):
    relative_path = Path(
        *module_name.split(".")
    )

    module_file = (
        BASE_DIR / relative_path
    ).with_suffix(".py")

    package_file = (
        BASE_DIR / relative_path / "__init__.py"
    )

    return (
        module_file.is_file()
        or package_file.is_file()
    )


def check_registry_file(path):
    if not path.is_file():
        return {
            "status": "PENDING",
            "details": "Registry file has not been generated.",
        }

    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, (dict, list)):
            return {
                "status": "FAIL",
                "details": "Unexpected JSON root type.",
            }

        return {
            "status": "PASS",
            "details": "Valid JSON registry.",
        }

    except (OSError, json.JSONDecodeError) as error:
        return {
            "status": "FAIL",
            "details": str(error),
        }


# ============================================================
# AUDIT EXECUTION
# ============================================================

def run_directory_checks():
    results = []

    for name, path in REQUIRED_DIRECTORIES.items():
        exists = check_directory(path)

        results.append({
            "category": "DIRECTORY",
            "name": name,
            "status": "PASS" if exists else "FAIL",
            "details": str(path),
        })

    return results


def run_module_file_checks():
    results = []

    for module_name in REQUIRED_MODULES:
        exists = check_module_file(module_name)

        results.append({
            "category": "MODULE_FILE",
            "name": module_name,
            "status": "PASS" if exists else "FAIL",
            "details": (
                "Module file exists."
                if exists
                else "Module file or package initializer missing."
            ),
        })

    return results


def run_import_checks():
    results = []

    project_path = str(BASE_DIR)

    if project_path not in os.sys.path:
        os.sys.path.insert(0, project_path)

    for module_name in REQUIRED_MODULES:
        try:
            importlib.import_module(module_name)

            results.append({
                "category": "MODULE_IMPORT",
                "name": module_name,
                "status": "PASS",
                "details": "Module imported successfully.",
            })

        except Exception as error:
            results.append({
                "category": "MODULE_IMPORT",
                "name": module_name,
                "status": "FAIL",
                "details": (
                    f"{type(error).__name__}: {error}"
                ),
            })

    return results


def run_registry_checks():
    results = []

    registries = {
        "India source registry": INDIA_SOURCE_REGISTRY,
        "Global source registry": GLOBAL_SOURCE_REGISTRY,
    }

    for name, path in registries.items():
        result = check_registry_file(path)

        results.append({
            "category": "SOURCE_REGISTRY",
            "name": name,
            "status": result["status"],
            "details": result["details"],
        })

    return results


def run_format_checks():
    results = []

    formats = sorted(
        str(value).lower()
        for value in SUPPORTED_FILE_FORMATS
    )

    expected_formats = {
        ".csv",
        ".json",
        ".xlsx",
        ".xls",
        ".parquet",
    }

    for file_format in formats:
        results.append({
            "category": "SUPPORTED_FORMAT",
            "name": file_format,
            "status": "PASS",
            "details": "Registered in central configuration.",
        })

    missing_formats = expected_formats - set(formats)

    for file_format in sorted(missing_formats):
        results.append({
            "category": "SUPPORTED_FORMAT",
            "name": file_format,
            "status": "INFO",
            "details": "Not registered as a supported format.",
        })

    return results


# ============================================================
# REPORT GENERATION
# ============================================================

def build_report(results):
    dataframe = pd.DataFrame(results)

    status_counts = (
        dataframe["status"]
        .value_counts()
        .to_dict()
    )

    passed = int(status_counts.get("PASS", 0))
    failed = int(status_counts.get("FAIL", 0))
    pending = int(status_counts.get("PENDING", 0))
    informational = int(status_counts.get("INFO", 0))

    if failed:
        overall_status = "INVESTIGATION_REQUIRED"
    elif pending:
        overall_status = "STRUCTURAL_VALIDATION_WITH_PENDING_ITEMS"
    else:
        overall_status = "STRUCTURAL_VALIDATION_PASSED"

    category_summary = {}

    for category, group in dataframe.groupby("category"):
        category_summary[category] = {
            "total": int(len(group)),
            "passed": int((group["status"] == "PASS").sum()),
            "failed": int((group["status"] == "FAIL").sum()),
            "pending": int((group["status"] == "PENDING").sum()),
        }

    return {
        "project": "INFRAWISE",
        "module": "PIPELINE_READINESS_VALIDATOR",
        "module_version": MODULE_VERSION,

        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "overall_status": overall_status,

        "summary": {
            "total_checks": int(len(dataframe)),
            "passed": passed,
            "failed": failed,
            "pending": pending,
            "informational": informational,
        },

        "category_summary": category_summary,

        "supported_file_formats": sorted(
            str(value).lower()
            for value in SUPPORTED_FILE_FORMATS
        ),

        "checks": results,

        "limitations": [
            "Directory availability does not establish data availability.",
            "Successful imports do not establish analytical correctness.",
            "Registry JSON validity does not establish source accuracy.",
            "Supported formats do not establish successful file parsing.",
            "No model training or performance evaluation is performed.",
            "This validator does not modify datasets or application configuration.",
        ],
    }


# ============================================================
# MAIN
# ============================================================

def run_validation():
    print("\nINFRAWISE | PIPELINE READINESS VALIDATOR")
    print("=" * 65)

    results = []

    print("\n1. DIRECTORY CHECKS")
    print("-" * 65)

    directory_results = run_directory_checks()
    results.extend(directory_results)

    for item in directory_results:
        print(
            f"[{item['status']}] {item['name']}"
        )

    print("\n2. MODULE FILE CHECKS")
    print("-" * 65)

    module_file_results = run_module_file_checks()
    results.extend(module_file_results)

    for item in module_file_results:
        print(
            f"[{item['status']}] {item['name']}"
        )

    print("\n3. MODULE IMPORT CHECKS")
    print("-" * 65)

    import_results = run_import_checks()
    results.extend(import_results)

    for item in import_results:
        print(
            f"[{item['status']}] {item['name']}"
        )

    print("\n4. SOURCE REGISTRY CHECKS")
    print("-" * 65)

    registry_results = run_registry_checks()
    results.extend(registry_results)

    for item in registry_results:
        print(
            f"[{item['status']}] {item['name']}: "
            f"{item['details']}"
        )

    print("\n5. SUPPORTED FORMAT CHECKS")
    print("-" * 65)

    format_results = run_format_checks()
    results.extend(format_results)

    for item in format_results:
        print(
            f"[{item['status']}] {item['name']}"
        )

    report = build_report(results)

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    atomic_write_csv(
        pd.DataFrame(results),
        CSV_REPORT,
    )

    atomic_write_json(
        report,
        JSON_REPORT,
    )

    print("\n6. FINAL VALIDATION SUMMARY")
    print("=" * 65)

    print(
        json.dumps(
            report["summary"],
            indent=4,
        )
    )

    print("\nOVERALL STATUS")
    print(report["overall_status"])

    print("\nREPORTS")
    print(CSV_REPORT)
    print(JSON_REPORT)

    print("\nPIPELINE READINESS VALIDATION MODULE READY")

    return report


if __name__ == "__main__":
    run_validation()
