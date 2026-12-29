
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import tempfile

import pandas as pd


# ============================================================
# INFRAWISE | INDIA DATASET INTEGRATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

GENERATION_FILE = (
    ROOT / "data" / "processed" / "india"
    / "india_generation_cleaned.csv"
)

SUPPLY_FILE = (
    ROOT / "data" / "processed" / "india"
    / "demand_supply"
    / "india_demand_supply_cleaned.csv"
)

OUTPUT_DIR = (
    ROOT / "data" / "processed" / "india"
    / "integration"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

MODULE_NAME = "India Dataset Integration"
MODULE_VERSION = "2.0"


# ============================================================
# 1. COMMON HELPERS
# ============================================================

def timestamp_utc():
    return datetime.now(timezone.utc).isoformat()


def atomic_write_csv(df, path):
    path = Path(path)

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{path.stem}_",
        suffix=".csv",
        dir=path.parent,
    )
    os.close(fd)

    temporary_path = Path(temporary_name)

    try:
        df.to_csv(
            temporary_path,
            index=False,
        )

        os.replace(
            temporary_path,
            path,
        )

    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def atomic_write_json(data, path):
    path = Path(path)

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{path.stem}_",
        suffix=".json",
        dir=path.parent,
    )
    os.close(fd)

    temporary_path = Path(temporary_name)

    try:
        with open(
            temporary_path,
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
            temporary_path,
            path,
        )

    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def find_column(df, candidates, dataset_name):
    for candidate in candidates:
        if candidate in df.columns:
            return candidate

    raise ValueError(
        f"{dataset_name}: Could not find any of "
        f"these columns: {candidates}. "
        f"Available: {df.columns.tolist()}"
    )


def normalise_state(series):
    result = (
        series.astype("string")
        .str.strip()
        .str.upper()
    )

    return result.replace(
        {
            "": pd.NA,
            "NAN": pd.NA,
            "NONE": pd.NA,
            "NULL": pd.NA,
        }
    )


def create_coverage_table(
    first_values,
    second_values,
    column_name,
):
    first_set = set(first_values.dropna().unique())
    second_set = set(second_values.dropna().unique())

    all_values = sorted(
        first_set | second_set,
        key=str,
    )

    coverage = pd.DataFrame({
        column_name: all_values,
    })

    coverage["present_in_generation"] = (
        coverage[column_name].isin(first_set)
    )

    coverage["present_in_supply"] = (
        coverage[column_name].isin(second_set)
    )

    coverage["present_in_both"] = (
        coverage["present_in_generation"]
        & coverage["present_in_supply"]
    )

    return coverage, first_set, second_set


# ============================================================
# 2. LOAD DATASETS
# ============================================================

def load_datasets():
    if not GENERATION_FILE.exists():
        raise FileNotFoundError(
            f"Generation dataset not found: {GENERATION_FILE}"
        )

    if not SUPPLY_FILE.exists():
        raise FileNotFoundError(
            f"Supply dataset not found: {SUPPLY_FILE}"
        )

    generation = pd.read_csv(
        GENERATION_FILE
    )

    supply = pd.read_csv(
        SUPPLY_FILE
    )

    if generation.empty:
        raise ValueError(
            "Generation dataset is empty."
        )

    if supply.empty:
        raise ValueError(
            "Demand-supply dataset is empty."
        )

    return generation, supply


# ============================================================
# 3. SCHEMA DETECTION
# ============================================================

def identify_schemas(generation, supply):
    gen_state_col = find_column(
        generation,
        [
            "state",
            "state_name",
        ],
        "Generation dataset",
    )

    gen_date_col = find_column(
        generation,
        [
            "month",
            "reporting_month",
            "mon_yr",
        ],
        "Generation dataset",
    )

    supply_state_col = find_column(
        supply,
        [
            "state_name",
            "state",
        ],
        "Supply dataset",
    )

    supply_date_col = find_column(
        supply,
        [
            "date",
            "month",
            "reporting_month",
        ],
        "Supply dataset",
    )

    supply_level_col = find_column(
        supply,
        [
            "level",
            "data_level",
        ],
        "Supply dataset",
    )

    return {
        "generation_state": gen_state_col,
        "generation_date": gen_date_col,
        "supply_state": supply_state_col,
        "supply_date": supply_date_col,
        "supply_level": supply_level_col,
    }


# ============================================================
# 4. NORMALISE MATCHING FIELDS
# ============================================================

def prepare_matching_fields(
    generation,
    supply,
    columns,
):
    generation = generation.copy()
    supply = supply.copy()

    generation["match_state"] = normalise_state(
        generation[columns["generation_state"]]
    )

    supply["match_state"] = normalise_state(
        supply[columns["supply_state"]]
    )

    generation["match_date"] = pd.to_datetime(
        generation[columns["generation_date"]],
        errors="coerce",
    )

    supply["match_date"] = pd.to_datetime(
        supply[columns["supply_date"]],
        errors="coerce",
    )

    generation["match_month"] = (
        generation["match_date"]
        .dt.to_period("M")
    )

    supply["match_month"] = (
        supply["match_date"]
        .dt.to_period("M")
    )

    supply["level_normalized"] = (
        supply[columns["supply_level"]]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    return generation, supply


# ============================================================
# 5. STATE COVERAGE AUDIT
# ============================================================

def audit_state_coverage(
    generation,
    supply,
):
    generation_states = (
        generation["match_state"]
        .dropna()
    )

    supply_states = (
        supply.loc[
            supply["level_normalized"] == "STATE",
            "match_state",
        ]
        .dropna()
    )

    coverage, gen_set, supply_set = (
        create_coverage_table(
            generation_states,
            supply_states,
            "state",
        )
    )

    common_states = sorted(
        gen_set & supply_set
    )

    atomic_write_csv(
        coverage,
        OUTPUT_DIR / "india_state_coverage_comparison.csv",
    )

    return (
        coverage,
        gen_set,
        supply_set,
        common_states,
    )


# ============================================================
# 6. MONTHLY COVERAGE AUDIT
# ============================================================

def audit_month_coverage(
    generation,
    supply,
):
    generation_months = (
        generation["match_month"]
        .dropna()
    )

    # State-level supply observations only.
    supply_months = (
        supply.loc[
            supply["level_normalized"] == "STATE",
            "match_month",
        ]
        .dropna()
    )

    coverage, gen_set, supply_set = (
        create_coverage_table(
            generation_months,
            supply_months,
            "month",
        )
    )

    common_months = sorted(
        gen_set & supply_set
    )

    coverage["month"] = (
        coverage["month"].astype(str)
    )

    atomic_write_csv(
        coverage,
        OUTPUT_DIR / "india_month_coverage_comparison.csv",
    )

    return (
        coverage,
        gen_set,
        supply_set,
        common_months,
    )


# ============================================================
# 7. DATA QUALITY AUDIT
# ============================================================

def create_data_quality_audit(
    generation,
    supply,
):
    report = {
        "generation": {
            "total_records": int(len(generation)),
            "missing_state_records": int(
                generation["match_state"].isna().sum()
            ),
            "invalid_date_records": int(
                generation["match_date"].isna().sum()
            ),
            "duplicate_state_month_keys": int(
                generation.duplicated(
                    subset=[
                        "match_state",
                        "match_month",
                    ]
                ).sum()
            ),
        },
        "supply": {
            "total_records": int(len(supply)),
            "missing_state_records": int(
                supply["match_state"].isna().sum()
            ),
            "invalid_date_records": int(
                supply["match_date"].isna().sum()
            ),
            "duplicate_state_month_keys": int(
                supply.loc[
                    supply["level_normalized"] == "STATE"
                ].duplicated(
                    subset=[
                        "match_state",
                        "match_month",
                    ]
                ).sum()
            ),
        },
    }

    atomic_write_json(
        report,
        OUTPUT_DIR / "india_integration_quality_audit.json",
    )

    return report


# ============================================================
# 8. INTEGRATION REPORT
# ============================================================

def create_integration_report(
    generation,
    supply,
    columns,
    state_results,
    month_results,
    quality,
):
    (
        state_coverage,
        generation_states,
        supply_states,
        common_states,
    ) = state_results

    (
        month_coverage,
        generation_months,
        supply_months,
        common_months,
    ) = month_results

    report = {
        "project": "INFRAWISE",
        "module": MODULE_NAME,
        "module_version": MODULE_VERSION,
        "generated_at": timestamp_utc(),
        "integration_type": (
            "State and monthly coverage and compatibility audit"
        ),
        "status": "COVERAGE_AUDIT_COMPLETED",

        "generation_records": int(len(generation)),
        "supply_records": int(len(supply)),

        "generation_unique_states": int(
            len(generation_states)
        ),
        "supply_unique_states": int(
            len(supply_states)
        ),
        "common_states": int(
            len(common_states)
        ),
        "common_state_names": common_states,

        "generation_months": int(
            len(generation_months)
        ),
        "supply_state_months": int(
            len(supply_months)
        ),
        "common_months": int(
            len(common_months)
        ),
        "common_month_names": [
            str(month)
            for month in common_months
        ],

        "detected_columns": columns,

        "quality_audit": quality,

        "integration_controls": {
            "numeric_values_joined": False,
            "unit_compatibility_verified": False,
            "direct_metric_merge_performed": False,
            "state_names_normalised_for_matching_only": True,
            "month_level_matching_used": True,
            "source_values_modified": False,
        },

        "methodology": [
            "Generation and demand-supply records are loaded independently.",
            "State names are normalised only for matching.",
            "Dates are compared at calendar-month granularity.",
            "Only state-level supply records are used for state and monthly coverage.",
            "Coverage overlap does not establish metric comparability.",
            "No generation and demand quantities are added or directly compared.",
            "No missing observations are imputed.",
            "Duplicate state-month keys are reported for review.",
        ],

        "outputs": [
            "india_state_coverage_comparison.csv",
            "india_month_coverage_comparison.csv",
            "india_integration_quality_audit.json",
            "india_integration_audit.json",
        ],

        "output_directory": str(OUTPUT_DIR),
    }

    atomic_write_json(
        report,
        OUTPUT_DIR / "india_integration_audit.json",
    )

    return report


# ============================================================
# 9. MAIN EXECUTION
# ============================================================

def main():
    print(
        "\nINFRAWISE | INDIA DATASET INTEGRATION"
    )
    print("=" * 65)

    generation, supply = load_datasets()

    columns = identify_schemas(
        generation,
        supply,
    )

    generation, supply = prepare_matching_fields(
        generation,
        supply,
        columns,
    )

    state_results = audit_state_coverage(
        generation,
        supply,
    )

    month_results = audit_month_coverage(
        generation,
        supply,
    )

    quality = create_data_quality_audit(
        generation,
        supply,
    )

    report = create_integration_report(
        generation,
        supply,
        columns,
        state_results,
        month_results,
        quality,
    )

    (
        _,
        generation_states,
        supply_states,
        common_states,
    ) = state_results

    (
        _,
        generation_months,
        supply_months,
        common_months,
    ) = month_results

    print("\nINTEGRATION SUMMARY")
    print("=" * 65)

    print(
        "Generation records:",
        f"{len(generation):,}",
    )

    print(
        "Supply records:",
        f"{len(supply):,}",
    )

    print(
        "Generation states:",
        len(generation_states),
    )

    print(
        "Supply states:",
        len(supply_states),
    )

    print(
        "Common states:",
        len(common_states),
    )

    print(
        "Generation months:",
        len(generation_months),
    )

    print(
        "Supply state months:",
        len(supply_months),
    )

    print(
        "Common months:",
        len(common_months),
    )

    print("\nCOMMON STATES:")

    for state in common_states:
        print("-", state)

    print("\nDATA QUALITY:")
    print(
        json.dumps(
            quality,
            indent=2,
        )
    )

    print("\nSTATUS:")
    print(report["status"])

    print("\nOUTPUT DIRECTORY:")
    print(OUTPUT_DIR)

    print(
        "\nIntegration audit completed."
    )

    print(
        "No unsupported numerical joins were performed."
    )


if __name__ == "__main__":
    main()
