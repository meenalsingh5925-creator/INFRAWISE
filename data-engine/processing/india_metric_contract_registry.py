
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import pandas as pd


# ============================================================
# INFRAWISE | INDIA METRIC CONTRACT REGISTRY V2
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "india"
    / "metric_contracts"
)

MODULE_VERSION = "2.0.0"
REGISTRY_VERSION = "2.0"

GENERATION_SOURCE = (
    "data/processed/india/india_generation_cleaned.csv"
)

SUPPLY_SOURCE = (
    "data/processed/india/demand_supply/"
    "india_demand_supply_cleaned.csv"
)


# ============================================================
# METRIC CONTRACT DEFINITION
# ============================================================

def metric(
    metric_id,
    definition,
    source_dataset,
    source_file,
    source_column,
    unit,
    unit_status,
    frequency,
    coverage,
    geographic_level,
    dimensions,
    data_type,
    aggregation_semantics,
    quality_status,
    integration_status,
    limitations,
):

    return {
        "metric_id": metric_id,
        "definition": definition,
        "source_dataset": source_dataset,
        "source_file": source_file,
        "source_column": source_column,
        "unit": unit,
        "unit_status": unit_status,
        "frequency": frequency,
        "time_coverage": coverage,
        "geographic_level": geographic_level,
        "dimensions": dimensions,
        "data_type": data_type,
        "aggregation_semantics": aggregation_semantics,
        "quality_status": quality_status,
        "numeric_integration_status": integration_status,
        "limitations": limitations,
        "contract_version": REGISTRY_VERSION,
        "data_scope": "INDIA",
        "is_observed_metric": True,
        "requires_unit_validation": unit_status != "VERIFIED",
    }


# ============================================================
# REGISTERED METRICS
# ============================================================

METRICS = [

    metric(
        "actual_generation",
        "Reported actual electricity generation.",
        "India generation dataset",
        GENERATION_SOURCE,
        "actual_generation",
        "Unknown",
        "UNVERIFIED",
        "Monthly reporting period; available extract covers one month.",
        "2015-10",
        "Region, state, sector, fuel, utility and station",
        "region, state, sector, category, fuel, utility, station",
        "Observed",
        "Disaggregated generation records; aggregation rules require validation.",
        "PROCESSED_NOT_FULLY_VERIFIED",
        "NOT_APPROVED_FOR_CROSS_SOURCE_NUMERIC_INTEGRATION",
        "Units are unverified. Available generation extract covers October 2015 only.",
    ),

    metric(
        "program_generation",
        "Reported planned or programmed electricity generation.",
        "India generation dataset",
        GENERATION_SOURCE,
        "program_generation",
        "Unknown",
        "UNVERIFIED",
        "Monthly reporting period; available extract covers one month.",
        "2015-10",
        "Region, state, sector, fuel, utility and station",
        "region, state, sector, category, fuel, utility, station",
        "Observed target or programme value",
        "Disaggregated programme records; aggregation rules require validation.",
        "PROCESSED_NOT_FULLY_VERIFIED",
        "NOT_APPROVED_FOR_CROSS_SOURCE_NUMERIC_INTEGRATION",
        "Units and programme reporting definitions are unverified.",
    ),

    metric(
        "installed_capacity",
        "Reported installed electricity generation capacity.",
        "India generation dataset",
        GENERATION_SOURCE,
        "installed_capacity",
        "Unknown",
        "UNVERIFIED",
        "Snapshot or reporting-period basis not verified.",
        "2015-10 extract",
        "Region, state, sector, fuel, utility and station",
        "region, state, sector, category, fuel, utility, station",
        "Reported capacity",
        "Capacity records may represent plant-level or grouped capacity.",
        "PROCESSED_NOT_FULLY_VERIFIED",
        "NOT_APPROVED_FOR_CROSS_SOURCE_NUMERIC_INTEGRATION",
        "Unit, capacity reference date and system boundary require verification.",
    ),

    metric(
        "energy_requirement",
        "Reported electricity energy requirement.",
        "India power supply position dataset",
        SUPPLY_SOURCE,
        "energy_requirement",
        "Unknown",
        "UNVERIFIED",
        "Monthly",
        "2013-01 to 2026-10",
        "National, regional and state reporting levels",
        "region, state, reporting level, date",
        "Observed",
        "Source-reported requirement; aggregation definitions require verification.",
        "PROCESSED_WITH_ANOMALY_SCREENING",
        "NOT_APPROVED_FOR_CROSS_SOURCE_NUMERIC_INTEGRATION",
        "Do not compare numerically with generation until units and reporting definitions are verified.",
    ),

    metric(
        "energy_supplied",
        "Reported electricity energy supplied.",
        "India power supply position dataset",
        SUPPLY_SOURCE,
        "energy_supplied",
        "Unknown",
        "UNVERIFIED",
        "Monthly",
        "2013-01 to 2026-10",
        "National, regional and state reporting levels",
        "region, state, reporting level, date",
        "Observed",
        "Source-reported supplied energy; aggregation definitions require verification.",
        "PROCESSED_WITH_ANOMALY_SCREENING",
        "NOT_APPROVED_FOR_CROSS_SOURCE_NUMERIC_INTEGRATION",
        "Source units and reporting definitions require verification.",
    ),

    metric(
        "energy_not_supplied",
        "Reported electricity energy not supplied.",
        "India power supply position dataset",
        SUPPLY_SOURCE,
        "energy_not_supplied",
        "Unknown",
        "UNVERIFIED",
        "Monthly",
        "2013-01 to 2026-10",
        "National, regional and state reporting levels",
        "region, state, reporting level, date",
        "Observed",
        "Source-reported shortage measure; balance definition requires verification.",
        "PROCESSED_WITH_ANOMALY_SCREENING",
        "NOT_APPROVED_FOR_CROSS_SOURCE_NUMERIC_INTEGRATION",
        "Preserve source values and flagged anomalies; do not silently recalculate.",
    ),

    metric(
        "peak_demand",
        "Reported peak electricity demand.",
        "India power supply position dataset",
        SUPPLY_SOURCE,
        "peak_demand",
        "Unknown",
        "UNVERIFIED",
        "Monthly",
        "2013-01 to 2026-10",
        "National, regional and state reporting levels",
        "region, state, reporting level, date",
        "Observed",
        "Source-reported monthly peak measure.",
        "PROCESSED_WITH_ANOMALY_SCREENING",
        "NOT_APPROVED_FOR_CROSS_SOURCE_NUMERIC_INTEGRATION",
        "Unit, peak definition and reporting boundary require verification.",
    ),

    metric(
        "peak_met",
        "Reported peak electricity demand met.",
        "India power supply position dataset",
        SUPPLY_SOURCE,
        "peak_met",
        "Unknown",
        "UNVERIFIED",
        "Monthly",
        "2013-01 to 2026-10",
        "National, regional and state reporting levels",
        "region, state, reporting level, date",
        "Observed",
        "Source-reported monthly peak measure.",
        "PROCESSED_WITH_ANOMALY_SCREENING",
        "NOT_APPROVED_FOR_CROSS_SOURCE_NUMERIC_INTEGRATION",
        "Unit and peak reporting definition require verification.",
    ),

    metric(
        "peak_not_met",
        "Reported unmet peak electricity demand.",
        "India power supply position dataset",
        SUPPLY_SOURCE,
        "peak_not_met",
        "Unknown",
        "UNVERIFIED",
        "Monthly",
        "2013-01 to 2026-10",
        "National, regional and state reporting levels",
        "region, state, reporting level, date",
        "Observed",
        "Source-reported monthly peak shortage measure.",
        "PROCESSED_WITH_ANOMALY_SCREENING",
        "NOT_APPROVED_FOR_CROSS_SOURCE_NUMERIC_INTEGRATION",
        "Preserve source values, including flagged negative values.",
    ),
]


# ============================================================
# CROSS-SOURCE COMPARISON RESTRICTIONS
# ============================================================

COMPARISON_RESTRICTIONS = [

    {
        "metric_a": "actual_generation",
        "metric_b": "energy_requirement",
        "purpose": "Generation versus demand",
        "unit_verified": False,
        "time_basis_compatible": False,
        "geographic_basis_compatible": False,
        "numeric_integration_allowed": False,
        "reason": (
            "Generation units are unverified and generation "
            "covers October 2015 only."
        ),
    },

    {
        "metric_a": "actual_generation",
        "metric_b": "energy_supplied",
        "purpose": "Generation versus supplied energy",
        "unit_verified": False,
        "time_basis_compatible": False,
        "geographic_basis_compatible": False,
        "numeric_integration_allowed": False,
        "reason": (
            "Source units and reporting definitions have not "
            "been reconciled."
        ),
    },

    {
        "metric_a": "installed_capacity",
        "metric_b": "peak_demand",
        "purpose": "Capacity adequacy",
        "unit_verified": False,
        "time_basis_compatible": False,
        "geographic_basis_compatible": False,
        "numeric_integration_allowed": False,
        "reason": (
            "Capacity and peak demand units, reference dates "
            "and system boundaries require verification."
        ),
    },
]


# ============================================================
# REGISTRY VALIDATION
# ============================================================

def validate_registry():

    errors = []

    metric_ids = [
        item["metric_id"]
        for item in METRICS
    ]

    if len(metric_ids) != len(set(metric_ids)):

        errors.append(
            "Duplicate metric IDs detected."
        )

    required_fields = [
        "metric_id",
        "definition",
        "source_dataset",
        "source_file",
        "source_column",
        "unit",
        "unit_status",
        "frequency",
        "time_coverage",
        "geographic_level",
        "dimensions",
        "data_type",
        "aggregation_semantics",
        "quality_status",
        "numeric_integration_status",
        "limitations",
    ]

    for item in METRICS:

        missing = [
            field
            for field in required_fields
            if field not in item
            or item[field] is None
            or item[field] == ""
        ]

        if missing:

            errors.append(
                f"{item['metric_id']}: missing {missing}"
            )

    registered_ids = set(
        metric_ids
    )

    for restriction in COMPARISON_RESTRICTIONS:

        for field in [
            "metric_a",
            "metric_b",
        ]:

            if restriction[field] not in registered_ids:

                errors.append(
                    f"Unknown metric in restriction: "
                    f"{restriction[field]}"
                )

    if errors:

        raise ValueError(
            "Metric contract validation failed:\n"
            + "\n".join(errors)
        )

    return {
        "valid": True,
        "metric_count": len(METRICS),
        "restriction_count": len(COMPARISON_RESTRICTIONS),
        "validation_errors": [],
    }


# ============================================================
# EXPORT UTILITIES
# ============================================================

def atomic_save_csv(dataframe, path):

    temporary = path.with_name(
        path.stem + ".tmp" + path.suffix
    )

    dataframe.to_csv(
        temporary,
        index=False,
    )

    os.replace(
        temporary,
        path,
    )


def atomic_save_json(data, path):

    temporary = path.with_name(
        path.stem + ".tmp" + path.suffix
    )

    with open(
        temporary,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            default=str,
        )

    os.replace(
        temporary,
        path,
    )


# ============================================================
# REPORT
# ============================================================

def build_report(
    validation,
    registry_path,
    restrictions_path,
):

    unit_status_counts = {}

    integration_status_counts = {}

    for item in METRICS:

        unit_status = item["unit_status"]

        integration_status = (
            item["numeric_integration_status"]
        )

        unit_status_counts[unit_status] = (
            unit_status_counts.get(unit_status, 0) + 1
        )

        integration_status_counts[integration_status] = (
            integration_status_counts.get(
                integration_status,
                0,
            ) + 1
        )

    return {

        "project": "INFRAWISE",

        "module": "India Metric Contract Registry",

        "module_version": MODULE_VERSION,

        "registry_version": REGISTRY_VERSION,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "metric_count": len(METRICS),

        "cross_source_comparison_count": len(
            COMPARISON_RESTRICTIONS
        ),

        "numeric_cross_source_integrations_approved": 0,

        "unit_verification_complete": False,

        "validation": validation,

        "unit_status_counts": unit_status_counts,

        "integration_status_counts": integration_status_counts,

        "status": "CONTRACTS_REGISTERED_WITH_RESTRICTIONS",

        "principles": [

            "Unknown units must remain explicitly unknown.",

            "Do not infer unit compatibility from column names.",

            "Do not silently convert or reconcile source values.",

            "Preserve source-specific time and geographic boundaries.",

            "Forecasts and scenarios must remain distinct from observations.",

            "Integration requires explicit validation and approval.",

            "Every registered metric must have a stable metric ID.",

            "Metric definitions must remain traceable to source columns.",

            "Data quality status must not be confused with unit verification.",

        ],

        "files": {

            "metric_registry": str(registry_path),

            "integration_restrictions": str(restrictions_path),

        },

        "metrics": METRICS,

        "integration_restrictions": COMPARISON_RESTRICTIONS,

    }


# ============================================================
# MAIN
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE | INDIA METRIC CONTRACT REGISTRY V2"
    )

    print("=" * 65)

    # 1. Validate

    validation = validate_registry()

    print("\nREGISTRY VALIDATION")

    print(
        "Validation status:",
        "PASSED" if validation["valid"] else "FAILED",
    )

    # 2. Create dataframes

    registry = pd.DataFrame(
        METRICS
    )

    restrictions = pd.DataFrame(
        COMPARISON_RESTRICTIONS
    )

    # 3. Output paths

    registry_path = (
        OUTPUT_DIR
        / "india_metric_contract_registry.csv"
    )

    restrictions_path = (
        OUTPUT_DIR
        / "india_metric_integration_restrictions.csv"
    )

    json_path = (
        OUTPUT_DIR
        / "india_metric_contract_registry.json"
    )

    # 4. Export CSVs

    atomic_save_csv(
        registry,
        registry_path,
    )

    atomic_save_csv(
        restrictions,
        restrictions_path,
    )

    # 5. Build report

    report = build_report(
        validation,
        registry_path,
        restrictions_path,
    )

    atomic_save_json(
        report,
        json_path,
    )

    # 6. Terminal summary

    print("\nREGISTERED METRICS")

    print(
        registry[
            [
                "metric_id",
                "unit_status",
                "quality_status",
                "numeric_integration_status",
            ]
        ].to_string(index=False)
    )

    print("\nUNIT STATUS")

    print(
        registry["unit_status"]
        .value_counts()
        .to_string()
    )

    print("\nINTEGRATION STATUS")

    print(
        registry["numeric_integration_status"]
        .value_counts()
        .to_string()
    )

    print("\nSUMMARY")

    print(
        "Registered metrics:",
        len(registry),
    )

    print(
        "Cross-source comparisons:",
        len(restrictions),
    )

    print(
        "Approved numeric integrations: 0"
    )

    print("\nOUTPUT FILES")

    print(registry_path)

    print(restrictions_path)

    print(json_path)

    print(
        "\nSTATUS: CONTRACTS REGISTERED WITH RESTRICTIONS"
    )


if __name__ == "__main__":
    main()
