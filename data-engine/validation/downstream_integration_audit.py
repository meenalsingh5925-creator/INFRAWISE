
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import tempfile

import pandas as pd


# ============================================================
# INFRAWISE | DOWNSTREAM INTEGRATION AUDIT
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = ROOT / "data" / "reports" / "integration"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

CSV_REPORT = REPORT_DIR / "downstream_integration_audit.csv"
JSON_REPORT = REPORT_DIR / "downstream_integration_audit.json"

MODULE_VERSION = "1.0.0"

# Explicit dependencies between upstream and downstream artifacts.
# Paths are relative to the data-engine directory.
INTEGRATION_CONTRACTS = [
    {
        "upstream": "data/processed/india/india_generation_cleaned.csv",
        "downstream": "data/processed/india/insights/generation_findings.json",
        "domain": "INDIA_GENERATION",
        "relationship": "generation processing to generation insights",
    },
    {
        "upstream": "data/processed/india/india_generation_cleaned.csv",
        "downstream": "data/processed/india/generation_analytics/india_generation_analytics_report.json",
        "domain": "INDIA_GENERATION",
        "relationship": "generation processing to state analytics",
    },
    {
        "upstream": "data/processed/india/india_generation_cleaned.csv",
        "downstream": "data/processed/india/renewable_analytics/india_renewable_analytics_report.json",
        "domain": "INDIA_RENEWABLE",
        "relationship": "generation processing to renewable analytics",
    },
    {
        "upstream": "data/processed/india/demand_supply/india_demand_supply_cleaned.csv",
        "downstream": "data/processed/india/demand_analytics/india_demand_analytics_report.json",
        "domain": "INDIA_DEMAND",
        "relationship": "demand-supply processing to demand analytics",
    },
    {
        "upstream": "data/processed/india/demand_supply/india_demand_supply_cleaned.csv",
        "downstream": "data/processed/india/reliability_analytics/india_reliability_analytics_report.json",
        "domain": "INDIA_RELIABILITY",
        "relationship": "demand-supply processing to reliability analytics",
    },
    {
        "upstream": "data/processed/india/demand_supply/india_demand_supply_cleaned.csv",
        "downstream": "data/processed/india/risk_engine/india_demand_supply_risk_report.json",
        "domain": "INDIA_RISK",
        "relationship": "demand-supply processing to risk analytics",
    },
    {
        "upstream": "data/processed/india/demand_supply/india_demand_supply_cleaned.csv",
        "downstream": "data/processed/india/seasonality_analytics/india_supply_seasonality_report.json",
        "domain": "INDIA_SEASONALITY",
        "relationship": "demand-supply processing to seasonality analytics",
    },
    {
        "upstream": "data/processed/india/demand_supply/india_demand_supply_cleaned.csv",
        "downstream": "data/processed/india/supply_analytics/india_supply_trend_report.json",
        "domain": "INDIA_SUPPLY_TRENDS",
        "relationship": "demand-supply processing to supply trends",
    },
    {
        "upstream": "data/processed/india/demand_supply/india_demand_supply_cleaned.csv",
        "downstream": "data/processed/india/forecast_analytics/india_supply_forecasting_report.json",
        "domain": "INDIA_FORECASTING",
        "relationship": "demand-supply processing to supply forecasting",
    },
    {
        "upstream": "data/processed/india/india_generation_cleaned.csv",
        "downstream": "data/processed/india/generation_forecasting/india_generation_forecasting_report.json",
        "domain": "INDIA_GENERATION_FORECASTING",
        "relationship": "generation processing to generation forecasting",
    },
    {
        "upstream": "data/processed/global/ember_analytics/ember_global_cleaned.csv",
        "downstream": "data/processed/global/electricity_analytics",
        "domain": "GLOBAL_ELECTRICITY",
        "relationship": "global processing to global electricity analytics",
    },
    {
        "upstream": "data/processed/global/ember_analytics/ember_global_cleaned.csv",
        "downstream": "data/processed/global/carbon_intensity",
        "domain": "GLOBAL_CARBON",
        "relationship": "global processing to carbon analytics",
    },
    {
        "upstream": "data/processed/global/ember_analytics/ember_global_cleaned.csv",
        "downstream": "data/processed/global/energy_transition",
        "domain": "GLOBAL_TRANSITION",
        "relationship": "global processing to energy transition analytics",
    },
]


# ============================================================
# EXPORT HELPERS
# ============================================================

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


# ============================================================
# ARTIFACT INSPECTION
# ============================================================

def inspect_artifact(relative_path):
    path = ROOT / relative_path

    result = {
        "path": relative_path,
        "exists": path.exists(),
        "is_file": path.is_file(),
        "is_directory": path.is_dir(),
        "size_bytes": None,
        "record_count": None,
        "readable": False,
        "status": "MISSING",
        "error": None,
    }

    if not path.exists():
        return result

    if path.is_file():
        result["size_bytes"] = path.stat().st_size

        if result["size_bytes"] == 0:
            result["status"] = "EMPTY"
            return result

        try:
            suffix = path.suffix.lower()

            if suffix == ".csv":
                dataframe = pd.read_csv(path)
                result["record_count"] = int(len(dataframe))

            elif suffix == ".json":
                with path.open("r", encoding="utf-8") as file:
                    json.load(file)

            elif suffix == ".parquet":
                dataframe = pd.read_parquet(path)
                result["record_count"] = int(len(dataframe))

            else:
                result["readable"] = True
                result["status"] = "PRESENT_UNINSPECTED"
                return result

            result["readable"] = True
            result["status"] = (
                "AVAILABLE"
                if result["record_count"] is None
                or result["record_count"] > 0
                else "EMPTY_DATASET"
            )

        except Exception as exc:
            result["status"] = "READ_ERROR"
            result["error"] = str(exc)

    elif path.is_dir():
        files = [
            item for item in path.rglob("*")
            if item.is_file()
        ]

        result["size_bytes"] = int(
            sum(item.stat().st_size for item in files)
        )
        result["record_count"] = len(files)
        result["readable"] = True
        result["status"] = (
            "AVAILABLE"
            if files
            else "EMPTY_DIRECTORY"
        )

    return result


# ============================================================
# INTEGRATION AUDIT
# ============================================================

def audit_integrations():
    results = []

    for contract in INTEGRATION_CONTRACTS:
        upstream = inspect_artifact(contract["upstream"])
        downstream = inspect_artifact(contract["downstream"])

        upstream_available = upstream["status"] == "AVAILABLE"
        downstream_available = downstream["status"] == "AVAILABLE"

        if not upstream_available and not downstream_available:
            status = "BOTH_ARTIFACTS_UNAVAILABLE"
        elif not upstream_available:
            status = "UPSTREAM_UNAVAILABLE"
        elif not downstream_available:
            status = "DOWNSTREAM_UNAVAILABLE"
        else:
            status = "ARTIFACTS_AVAILABLE"

        results.append({
            "domain": contract["domain"],
            "relationship": contract["relationship"],
            "upstream_path": contract["upstream"],
            "downstream_path": contract["downstream"],
            "upstream_status": upstream["status"],
            "downstream_status": downstream["status"],
            "upstream_records": upstream["record_count"],
            "downstream_records": downstream["record_count"],
            "integration_status": status,
            "upstream_error": upstream["error"],
            "downstream_error": downstream["error"],
        })

    return results


# ============================================================
# REPORT
# ============================================================

def build_report(results):
    dataframe = pd.DataFrame(results)

    status_counts = (
        dataframe["integration_status"]
        .value_counts()
        .to_dict()
    )

    available = int(
        (dataframe["integration_status"] == "ARTIFACTS_AVAILABLE").sum()
    )

    return {
        "project": "INFRAWISE",
        "module": "DOWNSTREAM_INTEGRATION_AUDIT",
        "module_version": MODULE_VERSION,
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "contracts_scanned": len(results),
        "artifacts_available": available,
        "artifacts_not_fully_available": len(results) - available,

        "integration_status_counts": {
            str(key): int(value)
            for key, value in status_counts.items()
        },

        "integration_results": results,

        "methodology": [
            "Checks configured upstream and downstream artifact paths.",
            "Inspects supported CSV, JSON and Parquet files.",
            "Checks directory availability and file counts.",
            "Does not execute downstream processing pipelines.",
            "Does not establish numerical or semantic compatibility.",
        ],

        "limitations": [
            "Artifact presence does not prove schema compatibility.",
            "Artifact presence does not prove numerical correctness.",
            "Directory-level checks establish file availability only.",
            "Some output paths may require adjustment to match actual module exports.",
            "Missing outputs may indicate that a module has not yet been executed.",
        ],

        "status": "AUDIT_COMPLETED",
    }


# ============================================================
# MAIN
# ============================================================

def main():
    print("\nINFRAWISE | DOWNSTREAM INTEGRATION AUDIT")
    print("=" * 60)

    results = audit_integrations()
    report = build_report(results)

    dataframe = pd.DataFrame(results)

    atomic_write_csv(
        dataframe,
        CSV_REPORT,
    )

    atomic_write_json(
        report,
        JSON_REPORT,
    )

    print("\nINTEGRATION SUMMARY")
    print("-" * 60)

    print(
        dataframe[
            [
                "domain",
                "integration_status",
            ]
        ].to_string(index=False)
    )

    print("\nREPORT SUMMARY")
    print("-" * 60)

    print(json.dumps({
        "contracts_scanned": report["contracts_scanned"],
        "artifacts_available": report["artifacts_available"],
        "artifacts_not_fully_available": (
            report["artifacts_not_fully_available"]
        ),
        "status": report["status"],
    }, indent=4))

    print("\nCSV REPORT:", CSV_REPORT)
    print("JSON REPORT:", JSON_REPORT)
    print("\nDOWNSTREAM INTEGRATION AUDIT MODULE READY")


if __name__ == "__main__":
    main()
