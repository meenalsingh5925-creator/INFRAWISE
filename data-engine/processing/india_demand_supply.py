
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA DEMAND & SUPPLY INTELLIGENCE
# Data discovery, source classification and audit engine
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = BASE_DIR / "data" / "raw" / "india"
PROCESSED_DIR = BASE_DIR / "data" / "processed" / "india"
OUTPUT_DIR = PROCESSED_DIR / "demand_supply"

GENERATION_FILE = (
    PROCESSED_DIR / "india_generation_cleaned.csv"
)

MODULE_VERSION = "2.0.0"

SUPPORTED_EXTENSIONS = {
    ".csv",
}

DEMAND_KEYWORDS = [
    "demand",
    "requirement",
    "peak_demand",
    "energy_requirement",
    "energy_demand",
]

SUPPLY_KEYWORDS = [
    "supply",
    "availability",
    "energy_available",
    "available_energy",
]

DEFICIT_KEYWORDS = [
    "deficit",
    "shortage",
    "energy_shortage",
    "power_shortage",
]

GENERATION_KEYWORDS = [
    "generation",
    "actual_generation",
    "program_generation",
]

DATE_KEYWORDS = [
    "date",
    "month",
    "year",
    "period",
    "timestamp",
    "reporting_month",
]

GEOGRAPHIC_KEYWORDS = [
    "state",
    "state_name",
    "region",
    "zone",
    "country",
    "area",
]


# ============================================================
# GENERAL UTILITIES
# ============================================================

def utc_timestamp():
    return datetime.now(timezone.utc).isoformat()


def atomic_write_json(data, output_path):

    output_path = Path(output_path)

    temporary_path = output_path.with_name(
        output_path.stem + ".tmp" + output_path.suffix
    )

    with open(
        temporary_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            data,
            file,
            indent=4,
            default=str,
        )

    os.replace(
        temporary_path,
        output_path,
    )


def normalise_column_name(column):

    return (
        str(column)
        .strip()
        .lower()
        .replace(" ", "_")
        .replace("-", "_")
        .replace("/", "_")
    )


def safe_numeric_sum(series):

    values = pd.to_numeric(
        series,
        errors="coerce",
    )

    values = values.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    result = values.sum(min_count=1)

    if pd.isna(result):
        return None

    return float(result)


# ============================================================
# COLUMN CLASSIFICATION
# ============================================================

def classify_columns(columns):

    result = {
        "demand": [],
        "supply": [],
        "deficit": [],
        "generation": [],
        "date": [],
        "geography": [],
    }

    for column in columns:

        name = normalise_column_name(column)

        if any(
            keyword in name
            for keyword in DEMAND_KEYWORDS
        ):
            result["demand"].append(column)

        if any(
            keyword in name
            for keyword in SUPPLY_KEYWORDS
        ):
            result["supply"].append(column)

        if any(
            keyword in name
            for keyword in DEFICIT_KEYWORDS
        ):
            result["deficit"].append(column)

        if any(
            keyword in name
            for keyword in GENERATION_KEYWORDS
        ):
            result["generation"].append(column)

        if any(
            keyword in name
            for keyword in DATE_KEYWORDS
        ):
            result["date"].append(column)

        if any(
            keyword in name
            for keyword in GEOGRAPHIC_KEYWORDS
        ):
            result["geography"].append(column)

    return result


# ============================================================
# CSV DISCOVERY
# ============================================================

def discover_csv_files():

    if not RAW_DIR.exists():
        return []

    return sorted(
        file
        for file in RAW_DIR.rglob("*")
        if (
            file.is_file()
            and file.suffix.lower() in SUPPORTED_EXTENSIONS
        )
    )


# ============================================================
# CSV INSPECTION
# ============================================================

def read_csv_sample(file_path):

    encodings = [
        "utf-8",
        "utf-8-sig",
        "cp1252",
        "latin1",
    ]

    last_error = None

    for encoding in encodings:

        try:
            dataframe = pd.read_csv(
                file_path,
                nrows=10,
                encoding=encoding,
                low_memory=False,
            )

            return dataframe, encoding

        except Exception as error:
            last_error = error

    raise ValueError(
        f"Unable to read CSV: {last_error}"
    )


def inspect_csv_files():

    inventory = []

    for file in discover_csv_files():

        try:

            dataframe, encoding = read_csv_sample(
                file
            )

            fields = classify_columns(
                dataframe.columns
            )

            inventory.append({
                "file": file.name,
                "relative_path": str(
                    file.relative_to(RAW_DIR)
                ),
                "file_size_bytes": int(
                    file.stat().st_size
                ),
                "columns": dataframe.columns.tolist(),
                "sample_records": int(
                    len(dataframe)
                ),
                "encoding": encoding,
                "row_sample_available": True,
                "classified_fields": fields,
                "status": "INSPECTED",
            })

        except Exception as error:

            inventory.append({
                "file": file.name,
                "relative_path": str(
                    file.relative_to(RAW_DIR)
                ),
                "status": "INSPECTION_FAILED",
                "error": str(error),
            })

    return inventory


# ============================================================
# GENERATION DATA ANALYSIS
# ============================================================

def analyse_generation_data():

    if not GENERATION_FILE.exists():

        return {
            "status": "GENERATION_DATA_NOT_FOUND",
            "records": 0,
            "available_fields": {},
            "demand_analysis": (
                "NOT_POSSIBLE_WITH_GENERATION_ONLY_DATA"
            ),
        }

    try:

        dataframe = pd.read_csv(
            GENERATION_FILE,
            low_memory=False,
        )

        fields = classify_columns(
            dataframe.columns
        )

        result = {
            "status": "GENERATION_DATA_AVAILABLE",
            "records": int(len(dataframe)),
            "columns": dataframe.columns.tolist(),
            "available_fields": fields,
            "demand_analysis": (
                "NOT_POSSIBLE_WITH_GENERATION_ONLY_DATA"
            ),
            "units_verified": False,
        }

        for column in [
            "actual_generation",
            "program_generation",
        ]:

            if column in dataframe.columns:

                result[
                    f"total_{column}"
                ] = safe_numeric_sum(
                    dataframe[column]
                )

        return result

    except Exception as error:

        return {
            "status": "GENERATION_DATA_READ_FAILED",
            "error": str(error),
            "demand_analysis": (
                "NOT_POSSIBLE_WITH_GENERATION_ONLY_DATA"
            ),
        }


# ============================================================
# FIELD INVENTORY AGGREGATION
# ============================================================

def aggregate_available_fields(inventory):

    all_columns = []

    for item in inventory:

        if item.get("status") != "INSPECTED":
            continue

        all_columns.extend(
            item.get("columns", [])
        )

    return classify_columns(
        sorted(set(all_columns))
    )


def identify_candidate_sources(inventory):

    candidates = []

    for item in inventory:

        if item.get("status") != "INSPECTED":
            continue

        fields = item.get(
            "classified_fields",
            {},
        )

        demand = bool(fields.get("demand"))
        supply = bool(fields.get("supply"))
        deficit = bool(fields.get("deficit"))

        if demand or supply or deficit:

            candidates.append({
                "file": item["file"],
                "relative_path": item["relative_path"],
                "demand_fields_found": demand,
                "supply_fields_found": supply,
                "deficit_fields_found": deficit,
                "date_fields_found": bool(
                    fields.get("date")
                ),
                "geography_fields_found": bool(
                    fields.get("geography")
                ),
                "classified_fields": fields,
            })

    return candidates


# ============================================================
# DATA AVAILABILITY ASSESSMENT
# ============================================================

def assess_availability(available_fields):

    demand_available = bool(
        available_fields["demand"]
    )

    supply_available = bool(
        available_fields["supply"]
    )

    deficit_available = bool(
        available_fields["deficit"]
    )

    generation_available = bool(
        available_fields["generation"]
    )

    if demand_available and supply_available:

        status = (
            "DEMAND_AND_SUPPLY_FIELDS_IDENTIFIED"
        )

    elif demand_available:

        status = "DEMAND_FIELDS_ONLY"

    elif supply_available:

        status = "SUPPLY_FIELDS_ONLY"

    else:

        status = "ADDITIONAL_DATA_REQUIRED"

    return {
        "demand_data_available": demand_available,
        "supply_data_available": supply_available,
        "deficit_data_available": deficit_available,
        "generation_data_available": generation_available,
        "availability_status": status,
        "comparison_ready": False,
        "comparison_note": (
            "Field discovery alone does not establish compatible "
            "units, time intervals, geographic coverage or "
            "measurement definitions."
        ),
    }


# ============================================================
# MAIN AUDIT PIPELINE
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE | INDIA DEMAND & SUPPLY INTELLIGENCE"
    )

    print("=" * 65)

    print("\nDiscovering raw India datasets...")

    inventory = inspect_csv_files()

    generation = analyse_generation_data()

    available_fields = aggregate_available_fields(
        inventory
    )

    candidate_sources = identify_candidate_sources(
        inventory
    )

    availability = assess_availability(
        available_fields
    )

    inspected_count = sum(
        item.get("status") == "INSPECTED"
        for item in inventory
    )

    failed_count = sum(
        item.get("status") == "INSPECTION_FAILED"
        for item in inventory
    )

    report = {
        "project": "INFRAWISE",
        "module": (
            "India Demand and Supply Intelligence"
        ),
        "module_version": MODULE_VERSION,
        "generated_at": utc_timestamp(),
        "data_scope": "INDIA",
        "raw_directory": str(RAW_DIR),
        "output_directory": str(OUTPUT_DIR),

        "source_files_discovered": int(
            len(inventory)
        ),

        "source_files_inspected": int(
            inspected_count
        ),

        "source_files_failed": int(
            failed_count
        ),

        **availability,

        "available_fields": available_fields,

        "candidate_demand_supply_sources": (
            candidate_sources
        ),

        "file_inventory": inventory,

        "generation_analysis": generation,

        "limitations": [
            (
                "Generation is not equivalent to electricity demand."
            ),
            (
                "Demand and supply comparisons require compatible "
                "time periods and units."
            ),
            (
                "Field-name discovery does not prove that a column "
                "represents a particular physical measurement."
            ),
            (
                "No demand indicators are estimated from generation "
                "alone."
            ),
            (
                "No synthetic demand, supply or deficit observations "
                "are generated."
            ),
            (
                "Geographic and temporal coverage must be validated "
                "before aggregation."
            ),
            (
                "Source documentation and measurement units require "
                "independent verification."
            ),
        ],

        "next_integration_requirements": [
            "Official demand observations",
            "Official energy availability or supply observations",
            "Compatible monthly or daily reporting periods",
            "Verified measurement units",
            "Consistent state and regional identifiers",
            "Source-level provenance and publication metadata",
        ],
    }

    report_path = (
        OUTPUT_DIR / "demand_supply_data_audit.json"
    )

    atomic_write_json(
        report,
        report_path,
    )

    # --------------------------------------------------------
    # TERMINAL SUMMARY
    # --------------------------------------------------------

    print("\nDATA AVAILABILITY")
    print("-" * 65)

    print(
        "Demand:",
        availability["demand_data_available"],
    )

    print(
        "Supply:",
        availability["supply_data_available"],
    )

    print(
        "Deficit:",
        availability["deficit_data_available"],
    )

    print(
        "Generation:",
        availability["generation_data_available"],
    )

    print(
        "\nSTATUS:",
        availability["availability_status"],
    )

    print("\nAVAILABLE FIELD MATCHES")

    for category, fields in available_fields.items():

        print(
            f"{category.upper()}: {fields}"
        )

    print("\nSOURCE INVENTORY")

    print(
        f"Discovered: {len(inventory)}"
    )

    print(
        f"Inspected: {inspected_count}"
    )

    print(
        f"Failed: {failed_count}"
    )

    print(
        f"Candidate demand/supply files: "
        f"{len(candidate_sources)}"
    )

    print("\nAUDIT REPORT:")
    print(report_path)

    print(
        "\nDEMAND-SUPPLY AUDIT COMPLETED."
    )


if __name__ == "__main__":
    main()
