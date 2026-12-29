
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import pandas as pd


# ============================================================
# INFRAWISE | INDIA GENERATION-DEMAND INTEGRATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

GENERATION_FILE = (
    BASE_DIR / "data" / "processed" / "india"
    / "india_generation_cleaned.csv"
)

SUPPLY_FILE = (
    BASE_DIR / "data" / "processed" / "india"
    / "demand_supply" / "india_demand_supply_cleaned.csv"
)

OUTPUT_DIR = (
    BASE_DIR / "data" / "processed" / "india"
    / "generation_demand_integration"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

MODULE_VERSION = "2.0.0"

GENERATION_REQUIRED = [
    "state",
    "reporting_month",
    "fuel",
    "actual_generation",
    "installed_capacity",
]

SUPPLY_REQUIRED = [
    "date",
    "level",
    "state_name",
    "energy_requirement",
    "energy_supplied",
    "energy_not_supplied",
    "peak_demand",
]


# ============================================================
# UTILITIES
# ============================================================

def utc_timestamp():

    return datetime.now(
        timezone.utc
    ).isoformat()


def atomic_write_csv(dataframe, filename):

    output_path = OUTPUT_DIR / filename

    temporary_path = output_path.with_name(
        output_path.stem + ".tmp" + output_path.suffix
    )

    dataframe.to_csv(
        temporary_path,
        index=False,
    )

    os.replace(
        temporary_path,
        output_path,
    )


def atomic_write_json(data, filename):

    output_path = OUTPUT_DIR / filename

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
            ensure_ascii=False,
            default=str,
        )

    os.replace(
        temporary_path,
        output_path,
    )


def normalize_text(series):

    return (
        series.astype("string")
        .str.strip()
        .str.upper()
        .str.replace(
            r"\s+",
            " ",
            regex=True,
        )
        .replace(
            {
                "": pd.NA,
                "NAN": pd.NA,
                "NONE": pd.NA,
                "NULL": pd.NA,
            }
        )
    )


def parse_generation_month(series):

    text = series.astype("string").str.strip()

    parsed = pd.to_datetime(
        text,
        format="%b-%y",
        errors="coerce",
    )

    fallback = pd.to_datetime(
        text,
        errors="coerce",
    )

    return parsed.fillna(fallback)


def safe_numeric(series):

    result = pd.to_numeric(
        series,
        errors="coerce",
    )

    return result.where(
        result.map(
            lambda value: (
                pd.isna(value)
                or pd.notna(value)
                and abs(value) != float("inf")
            )
        )
    )


def month_keys(series):

    return (
        series.dropna()
        .dt.to_period("M")
        .astype(str)
    )


def validate_columns(dataframe, required, dataset_name):

    missing = [
        column
        for column in required
        if column not in dataframe.columns
    ]

    if missing:

        raise ValueError(
            f"{dataset_name} schema validation failed. "
            f"Missing columns: {missing}"
        )


def dataframe_duplicate_summary(dataframe, keys):

    missing = [
        column
        for column in keys
        if column not in dataframe.columns
    ]

    if missing:

        return {
            "checked": False,
            "missing_key_columns": missing,
            "duplicate_rows": None,
            "duplicate_groups": None,
        }

    duplicated = dataframe.duplicated(
        subset=keys,
        keep=False,
    )

    duplicate_groups = (
        dataframe.loc[duplicated, keys]
        .drop_duplicates()
    )

    return {
        "checked": True,
        "key_columns": keys,
        "duplicate_rows": int(duplicated.sum()),
        "duplicate_groups": int(len(duplicate_groups)),
    }


# ============================================================
# INPUT LOADING
# ============================================================

def load_sources():

    for file_path in [
        GENERATION_FILE,
        SUPPLY_FILE,
    ]:

        if not file_path.exists():

            raise FileNotFoundError(
                f"Required input not found: {file_path}"
            )

        if file_path.stat().st_size == 0:

            raise ValueError(
                f"Input file is empty: {file_path}"
            )

    generation = pd.read_csv(
        GENERATION_FILE,
        low_memory=False,
    )

    supply = pd.read_csv(
        SUPPLY_FILE,
        low_memory=False,
    )

    if generation.empty or supply.empty:

        raise ValueError(
            "One or both input datasets contain no records."
        )

    validate_columns(
        generation,
        GENERATION_REQUIRED,
        "Generation dataset",
    )

    validate_columns(
        supply,
        SUPPLY_REQUIRED,
        "Supply dataset",
    )

    return generation, supply


# ============================================================
# GENERATION PREPARATION
# ============================================================

def prepare_generation(generation):

    df = generation.copy()

    df["state_normalized"] = normalize_text(
        df["state"]
    )

    df["fuel_normalized"] = normalize_text(
        df["fuel"]
    )

    df["generation_month"] = parse_generation_month(
        df["reporting_month"]
    )

    df["actual_generation"] = safe_numeric(
        df["actual_generation"]
    )

    df["installed_capacity"] = safe_numeric(
        df["installed_capacity"]
    )

    original_records = len(df)

    invalid_months = int(
        df["generation_month"].isna().sum()
    )

    missing_states = int(
        df["state_normalized"].isna().sum()
    )

    df = df.dropna(
        subset=[
            "state_normalized",
            "generation_month",
        ]
    ).copy()

    df["year"] = df["generation_month"].dt.year

    df["month"] = df["generation_month"].dt.month

    df["year_month"] = (
        df["generation_month"]
        .dt.to_period("M")
        .astype(str)
    )

    duplicate_audit = dataframe_duplicate_summary(
        df,
        [
            "state_normalized",
            "generation_month",
            "fuel_normalized",
        ],
    )

    return df, {
        "input_records": int(original_records),
        "retained_records": int(len(df)),
        "invalid_month_records": invalid_months,
        "missing_state_records": missing_states,
        "duplicate_key_audit": duplicate_audit,
    }


# ============================================================
# SUPPLY PREPARATION
# ============================================================

def prepare_supply(supply):

    df = supply.copy()

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
    )

    df["state_normalized"] = normalize_text(
        df["state_name"]
    )

    df["level_normalized"] = normalize_text(
        df["level"]
    )

    numeric_columns = [
        "energy_requirement",
        "energy_supplied",
        "energy_not_supplied",
        "peak_demand",
    ]

    for column in numeric_columns:

        df[column] = safe_numeric(
            df[column]
        )

    original_records = len(df)

    invalid_dates = int(
        df["date"].isna().sum()
    )

    df = df.dropna(
        subset=[
            "date",
            "level_normalized",
        ]
    ).copy()

    df["year"] = df["date"].dt.year

    df["month"] = df["date"].dt.month

    df["year_month"] = (
        df["date"]
        .dt.to_period("M")
        .astype(str)
    )

    national = df[
        df["level_normalized"] == "ALL INDIA"
    ].copy()

    state = df[
        df["level_normalized"] == "STATE"
    ].copy()

    state = state.dropna(
        subset=["state_normalized"]
    ).copy()

    national_duplicate_audit = dataframe_duplicate_summary(
        national,
        ["date"],
    )

    state_duplicate_audit = dataframe_duplicate_summary(
        state,
        [
            "state_normalized",
            "date",
        ],
    )

    return national, state, df, {
        "input_records": int(original_records),
        "retained_records": int(len(df)),
        "invalid_date_records": invalid_dates,
        "national_duplicate_key_audit": (
            national_duplicate_audit
        ),
        "state_duplicate_key_audit": (
            state_duplicate_audit
        ),
    }


# ============================================================
# TEMPORAL COVERAGE
# ============================================================

def create_temporal_coverage(
    generation,
    national_supply,
):

    generation_months = sorted(
        month_keys(
            generation["generation_month"]
        ).unique().tolist()
    )

    supply_months = sorted(
        month_keys(
            national_supply["date"]
        ).unique().tolist()
    )

    generation_set = set(
        generation_months
    )

    supply_set = set(
        supply_months
    )

    common_months = sorted(
        generation_set.intersection(
            supply_set
        )
    )

    all_months = sorted(
        generation_set.union(
            supply_set
        )
    )

    rows = []

    for month in all_months:

        in_generation = month in generation_set

        in_supply = month in supply_set

        rows.append({
            "month": month,
            "generation_available": in_generation,
            "supply_available": in_supply,
            "both_available": (
                in_generation and in_supply
            ),
        })

    comparison = pd.DataFrame(
        rows,
        columns=[
            "month",
            "generation_available",
            "supply_available",
            "both_available",
        ],
    )

    coverage = pd.DataFrame([
        {
            "dataset": "INDIA GENERATION",
            "records": int(len(generation)),
            "start_month": (
                generation_months[0]
                if generation_months
                else None
            ),
            "end_month": (
                generation_months[-1]
                if generation_months
                else None
            ),
            "unique_months": len(generation_months),
        },
        {
            "dataset": "INDIA NATIONAL SUPPLY",
            "records": int(len(national_supply)),
            "start_month": (
                supply_months[0]
                if supply_months
                else None
            ),
            "end_month": (
                supply_months[-1]
                if supply_months
                else None
            ),
            "unique_months": len(supply_months),
        },
    ])

    atomic_write_csv(
        coverage,
        "india_source_coverage_comparison.csv",
    )

    atomic_write_csv(
        comparison,
        "india_month_coverage_comparison.csv",
    )

    return (
        coverage,
        comparison,
        generation_months,
        supply_months,
        common_months,
    )


# ============================================================
# GEOGRAPHICAL COVERAGE
# ============================================================

def create_state_coverage(
    generation,
    state_supply,
):

    generation_states = set(
        generation["state_normalized"]
        .dropna()
        .unique()
    )

    supply_states = set(
        state_supply["state_normalized"]
        .dropna()
        .unique()
    )

    common_states = sorted(
        generation_states.intersection(
            supply_states
        )
    )

    generation_only = sorted(
        generation_states - supply_states
    )

    supply_only = sorted(
        supply_states - generation_states
    )

    rows = []

    for state in sorted(
        generation_states.union(
            supply_states
        )
    ):

        in_generation = state in generation_states

        in_supply = state in supply_states

        rows.append({
            "state": state,
            "in_generation_dataset": in_generation,
            "in_supply_dataset": in_supply,
            "in_both_datasets": (
                in_generation and in_supply
            ),
        })

    comparison = pd.DataFrame(
        rows,
        columns=[
            "state",
            "in_generation_dataset",
            "in_supply_dataset",
            "in_both_datasets",
        ],
    )

    atomic_write_csv(
        comparison,
        "india_state_coverage_comparison.csv",
    )

    return (
        comparison,
        generation_states,
        supply_states,
        common_states,
        generation_only,
        supply_only,
    )


# ============================================================
# METRIC COMPATIBILITY
# ============================================================

def create_metric_compatibility():

    rows = [
        {
            "generation_metric": "actual_generation",
            "supply_metric": "energy_requirement",
            "comparison_purpose": "Generation versus demand",
            "unit_verified": False,
            "time_basis_compatible": False,
            "system_boundary_verified": False,
            "numeric_integration_allowed": False,
            "reason": (
                "Generation units and reporting periods "
                "have not been independently reconciled."
            ),
        },
        {
            "generation_metric": "actual_generation",
            "supply_metric": "energy_supplied",
            "comparison_purpose": "Generation versus supplied energy",
            "unit_verified": False,
            "time_basis_compatible": False,
            "system_boundary_verified": False,
            "numeric_integration_allowed": False,
            "reason": (
                "Generation and supply measurement definitions "
                "and system boundaries require verification."
            ),
        },
        {
            "generation_metric": "installed_capacity",
            "supply_metric": "peak_demand",
            "comparison_purpose": "Capacity adequacy",
            "unit_verified": False,
            "time_basis_compatible": False,
            "system_boundary_verified": False,
            "numeric_integration_allowed": False,
            "reason": (
                "Capacity and peak-demand units and "
                "system boundaries are not reconciled."
            ),
        },
    ]

    result = pd.DataFrame(rows)

    atomic_write_csv(
        result,
        "india_metric_compatibility_audit.csv",
    )

    return result


# ============================================================
# REPORTING LEVEL AUDIT
# ============================================================

def reporting_level_summary(supply):

    counts = (
        supply["level_normalized"]
        .value_counts(dropna=False)
        .to_dict()
    )

    return {
        str(key): int(value)
        for key, value in counts.items()
    }


# ============================================================
# INTEGRATION READINESS REPORT
# ============================================================

def build_report(
    generation,
    national_supply,
    state_supply,
    supply,
    generation_audit,
    supply_audit,
    generation_months,
    supply_months,
    common_months,
    generation_states,
    supply_states,
    common_states,
    generation_only,
    supply_only,
    compatibility,
):

    generation_range = (
        {
            "start": generation_months[0],
            "end": generation_months[-1],
        }
        if generation_months
        else None
    )

    supply_range = (
        {
            "start": supply_months[0],
            "end": supply_months[-1],
        }
        if supply_months
        else None
    )

    return {
        "project": "INFRAWISE",
        "module": "India Generation-Demand Integration",
        "module_version": MODULE_VERSION,
        "generated_at": utc_timestamp(),

        "generation_dataset": {
            "file": GENERATION_FILE.name,
            "records": int(len(generation)),
            "states": int(len(generation_states)),
            "unique_months": len(generation_months),
            "date_range": generation_range,
            "audit": generation_audit,
        },

        "supply_dataset": {
            "file": SUPPLY_FILE.name,
            "records": int(len(supply)),
            "national_records": int(
                len(national_supply)
            ),
            "state_records": int(
                len(state_supply)
            ),
            "states": int(len(supply_states)),
            "unique_national_months": len(supply_months),
            "date_range": supply_range,
            "reporting_levels": reporting_level_summary(
                supply
            ),
            "audit": supply_audit,
        },

        "temporal_compatibility": {
            "common_months": common_months,
            "common_month_count": len(common_months),
            "generation_month_count": len(generation_months),
            "supply_month_count": len(supply_months),
            "coverage_overlap_ratio_pct": (
                round(
                    len(common_months)
                    / len(supply_months)
                    * 100,
                    2,
                )
                if supply_months
                else None
            ),
        },

        "geographical_compatibility": {
            "generation_state_count": len(generation_states),
            "supply_state_count": len(supply_states),
            "common_state_count": len(common_states),
            "generation_only_states": generation_only,
            "supply_only_states": supply_only,
        },

        "metric_compatibility": {
            "unit_compatibility_verified": False,
            "time_basis_compatibility_verified": False,
            "system_boundary_verified": False,
            "numeric_merge_performed": False,
            "compatible_metric_pairs": int(
                compatibility[
                    "numeric_integration_allowed"
                ].sum()
            ),
        },

        "integration_status": (
            "METADATA AUDIT COMPLETED - "
            "NUMERIC INTEGRATION NOT APPROVED"
        ),

        "limitations": [
            "Generation and demand observations are not yet proven comparable.",
            "Source measurement units have not been independently verified.",
            "Generation and supply time bases require reconciliation.",
            "State matching uses normalized text rather than authoritative state codes.",
            "National and state reporting levels are kept separate.",
            "Coverage overlap does not establish measurement compatibility.",
            "No generation-demand balance or surplus has been calculated.",
        ],

        "outputs": [
            "india_source_coverage_comparison.csv",
            "india_month_coverage_comparison.csv",
            "india_state_coverage_comparison.csv",
            "india_metric_compatibility_audit.csv",
            "india_generation_demand_integration_report.json",
        ],
    }


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():

    print(
        "\nINFRAWISE | INDIA GENERATION-DEMAND INTEGRATION"
    )

    print("=" * 70)

    print("\nLoading source datasets...")

    generation_raw, supply_raw = load_sources()

    print(
        f"Generation records: {len(generation_raw):,}"
    )

    print(
        f"Supply records: {len(supply_raw):,}"
    )

    print("\nPreparing generation data...")

    generation, generation_audit = prepare_generation(
        generation_raw
    )

    print("\nPreparing supply data...")

    (
        national_supply,
        state_supply,
        supply,
        supply_audit,
    ) = prepare_supply(
        supply_raw
    )

    print("\nComparing temporal coverage...")

    (
        coverage,
        month_comparison,
        generation_months,
        supply_months,
        common_months,
    ) = create_temporal_coverage(
        generation,
        national_supply,
    )

    print("\nComparing geographical coverage...")

    (
        state_comparison,
        generation_states,
        supply_states,
        common_states,
        generation_only,
        supply_only,
    ) = create_state_coverage(
        generation,
        state_supply,
    )

    print("\nAuditing metric compatibility...")

    compatibility = create_metric_compatibility()

    report = build_report(
        generation,
        national_supply,
        state_supply,
        supply,
        generation_audit,
        supply_audit,
        generation_months,
        supply_months,
        common_months,
        generation_states,
        supply_states,
        common_states,
        generation_only,
        supply_only,
        compatibility,
    )

    atomic_write_json(
        report,
        "india_generation_demand_integration_report.json",
    )

    # --------------------------------------------------------
    # TERMINAL SUMMARY
    # --------------------------------------------------------

    print("\nSOURCE COVERAGE")

    print(
        coverage.to_string(index=False)
    )

    print("\nTEMPORAL OVERLAP")

    print(
        f"Generation months: {len(generation_months)}"
    )

    print(
        f"Supply months: {len(supply_months)}"
    )

    print(
        f"Common months: {len(common_months)}"
    )

    print("\nGEOGRAPHICAL COVERAGE")

    print(
        f"Generation states: {len(generation_states)}"
    )

    print(
        f"Supply states: {len(supply_states)}"
    )

    print(
        f"Common states: {len(common_states)}"
    )

    print("\nDUPLICATE KEY AUDIT")

    print(
        "Generation:",
        generation_audit["duplicate_key_audit"],
    )

    print(
        "National supply:",
        supply_audit["national_duplicate_key_audit"],
    )

    print(
        "State supply:",
        supply_audit["state_duplicate_key_audit"],
    )

    print("\nMETRIC COMPATIBILITY")

    print(
        compatibility[
            [
                "generation_metric",
                "supply_metric",
                "numeric_integration_allowed",
            ]
        ].to_string(index=False)
    )

    print("\nINTEGRATION STATUS")

    print(
        report["integration_status"]
    )

    print("\nOUTPUT DIRECTORY")

    print(OUTPUT_DIR)

    print(
        "\nINDIA GENERATION-DEMAND INTEGRATION COMPLETED."
    )


if __name__ == "__main__":
    main()
