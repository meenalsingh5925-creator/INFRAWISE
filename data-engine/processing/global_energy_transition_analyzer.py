
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import tempfile

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | GLOBAL ENERGY TRANSITION ANALYZER
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR
    / "data"
    / "processed"
    / "global"
    / "ember_analytics"
    / "ember_global_cleaned.parquet"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "global"
    / "energy_transition"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODULE_NAME = "INFRAWISE Global Energy Transition Analyzer"
MODULE_VERSION = "2.0"

TRANSITION_SOURCES = [
    "Renewables",
    "Fossil",
    "Clean",
]

INDIA_NAME = "INDIA"

REQUIRED_COLUMNS = [
    "area",
    "area_type",
    "year",
    "electricity_source",
    "is_aggregated_source",
    "generation_twh",
    "share_of_generation_pct",
]


# ============================================================
# 1. COMMON HELPERS
# ============================================================

def timestamp_utc():
    return datetime.now(timezone.utc).isoformat()


def atomic_write_csv(df, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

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
    path.parent.mkdir(parents=True, exist_ok=True)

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


def save_csv(df, filename):
    path = OUTPUT_DIR / filename

    atomic_write_csv(
        df,
        path,
    )

    print(
        f"Saved: {filename} | Rows: {len(df):,}"
    )


def validate_schema(df):
    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Expected a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Input dataset is empty."
        )

    missing = [
        col
        for col in REQUIRED_COLUMNS
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )


def safe_int(value):
    if pd.isna(value):
        return None

    return int(value)


# ============================================================
# 2. LOAD AND NORMALISE DATA
# ============================================================

def load_dataset():
    print(
        "\nINFRAWISE | GLOBAL ENERGY TRANSITION ANALYZER"
    )
    print("=" * 68)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    df = pd.read_parquet(INPUT_FILE)

    validate_schema(df)

    print(
        "Input records:",
        f"{len(df):,}",
    )

    return df


def prepare_dataset(df):
    validate_schema(df)

    result = df.copy()

    for col in [
        "area",
        "area_type",
        "electricity_source",
    ]:
        result[col] = (
            result[col]
            .astype("string")
            .str.strip()
        )

    for col in [
        "year",
        "generation_twh",
        "share_of_generation_pct",
    ]:
        result[col] = pd.to_numeric(
            result[col],
            errors="coerce",
        )

        result.loc[
            ~np.isfinite(result[col]),
            col,
        ] = np.nan

    result["validation_issue"] = ""

    invalid_area = (
        result["area"].isna()
        | result["area"].eq("").fillna(True)
    )

    invalid_area_type = (
        result["area_type"].isna()
        | result["area_type"].eq("").fillna(True)
    )

    invalid_source = (
        result["electricity_source"].isna()
        | result["electricity_source"].eq("").fillna(True)
    )

    invalid_year = (
        result["year"].isna()
        | ~result["year"].between(
            1900,
            2100,
        ).fillna(False)
    )

    result.loc[
        invalid_area,
        "validation_issue",
    ] += "MISSING_AREA;"

    result.loc[
        invalid_area_type,
        "validation_issue",
    ] += "MISSING_AREA_TYPE;"

    result.loc[
        invalid_source,
        "validation_issue",
    ] += "MISSING_ELECTRICITY_SOURCE;"

    result.loc[
        invalid_year,
        "validation_issue",
    ] += "INVALID_YEAR;"

    return result


# ============================================================
# 3. COUNTRY DATA SEPARATION
# ============================================================

def get_country_data(df):
    valid = df[
        df["validation_issue"] == ""
    ].copy()

    countries = valid[
        valid["area_type"] == "Country or economy"
    ].copy()

    countries["year"] = countries["year"].astype(int)

    return countries


# ============================================================
# 4. TRANSITION DATASET
# ============================================================

def create_transition_dataset(countries):
    transition = countries[
        countries["electricity_source"].isin(
            TRANSITION_SOURCES
        )
    ].copy()

    required_output_columns = [
        "area",
        "year",
        "electricity_source",
        "is_aggregated_source",
        "generation_twh",
        "share_of_generation_pct",
    ]

    optional_columns = [
        "iso_3_code",
    ]

    selected_columns = required_output_columns.copy()

    for col in optional_columns:
        if col in transition.columns:
            selected_columns.insert(
                1,
                col,
            )

    transition = transition[
        selected_columns
    ].copy()

    transition = transition.sort_values(
        [
            "area",
            "year",
            "electricity_source",
        ]
    ).reset_index(drop=True)

    duplicate_keys = int(
        transition.duplicated(
            subset=[
                "area",
                "year",
                "electricity_source",
            ]
        ).sum()
    )

    if duplicate_keys > 0:
        raise ValueError(
            "Duplicate transition keys detected: "
            f"{duplicate_keys}. Resolve duplicates "
            "before generating transition rankings."
        )

    save_csv(
        transition,
        "global_energy_transition_history.csv",
    )

    return transition, duplicate_keys


# ============================================================
# 5. LONG-TERM TRANSITION TRENDS
# ============================================================

def create_transition_trends(transition):
    results = {}

    for source in TRANSITION_SOURCES:
        source_data = transition[
            transition["electricity_source"] == source
        ].copy()

        source_data = source_data.sort_values(
            ["area", "year"]
        )

        grouped = source_data.groupby(
            "area",
            sort=False,
        )

        source_data["share_change_pp"] = (
            grouped["share_of_generation_pct"].diff()
        )

        source_data["generation_change_twh"] = (
            grouped["generation_twh"].diff()
        )

        source_data["share_change_pct_relative"] = (
            grouped["share_of_generation_pct"]
            .pct_change(fill_method=None)
            * 100
        )

        filename = (
            "global_"
            + source.lower()
            + "_transition_trends.csv"
        )

        save_csv(
            source_data,
            filename,
        )

        results[source] = source_data

    return results


# ============================================================
# 6. LATEST AVAILABLE OBSERVATIONS
# ============================================================

def create_latest_observations(transition):
    latest = (
        transition.sort_values(
            ["area", "year"]
        )
        .groupby(
            ["area", "electricity_source"],
            sort=False,
        )
        .tail(1)
        .sort_values(
            [
                "electricity_source",
                "area",
            ]
        )
        .reset_index(drop=True)
    )

    save_csv(
        latest,
        "global_latest_transition_indicators.csv",
    )

    return latest


# ============================================================
# 7. COUNTRY SHARE RANKINGS
# ============================================================

def create_share_ranking(
    latest,
    source,
    rank_column,
    filename,
):
    ranking = latest[
        latest["electricity_source"] == source
    ].copy()

    ranking = ranking.dropna(
        subset=[
            "share_of_generation_pct",
        ]
    )

    ranking = ranking.sort_values(
        "share_of_generation_pct",
        ascending=False,
    )

    ranking[rank_column] = (
        ranking["share_of_generation_pct"]
        .rank(
            method="min",
            ascending=False,
        )
        .astype(int)
    )

    ranking = ranking.reset_index(drop=True)

    save_csv(
        ranking,
        filename,
    )

    return ranking


# ============================================================
# 8. INDIA TRANSITION HISTORY
# ============================================================

def create_india_history(transition):
    india_history = transition[
        transition["area"].str.upper()
        == INDIA_NAME
    ].copy()

    india_history = india_history.sort_values(
        [
            "year",
            "electricity_source",
        ]
    )

    save_csv(
        india_history,
        "india_energy_transition_history.csv",
    )

    return india_history


# ============================================================
# 9. INDIA RENEWABLE TRANSITION
# ============================================================

def create_india_renewable_trend(india_history):
    india_renewables = india_history[
        india_history["electricity_source"]
        == "Renewables"
    ].copy()

    india_renewables = india_renewables.sort_values(
        "year"
    )

    india_renewables["renewable_share_change_pp"] = (
        india_renewables[
            "share_of_generation_pct"
        ].diff()
    )

    india_renewables[
        "renewable_generation_change_twh"
    ] = india_renewables[
        "generation_twh"
    ].diff()

    save_csv(
        india_renewables,
        "india_renewable_transition_trend.csv",
    )

    return india_renewables


# ============================================================
# 10. INDIA FOSSIL AND CLEAN TRANSITION
# ============================================================

def create_india_fossil_clean(india_history):
    india_fossil_clean = india_history[
        india_history["electricity_source"].isin(
            [
                "Fossil",
                "Clean",
            ]
        )
    ].copy()

    save_csv(
        india_fossil_clean,
        "india_fossil_clean_transition.csv",
    )

    return india_fossil_clean


# ============================================================
# 11. INDIA YEARLY TRANSITION SUMMARY
# ============================================================

def create_india_yearly_summary(india_history):
    india_wide = india_history.pivot(
        index="year",
        columns="electricity_source",
        values="share_of_generation_pct",
    ).reset_index()

    india_wide.columns.name = None

    save_csv(
        india_wide,
        "india_energy_transition_summary.csv",
    )

    return india_wide


# ============================================================
# 12. COUNTRY TRANSITION COVERAGE
# ============================================================

def create_transition_coverage(transition):
    coverage = (
        transition.groupby(
            [
                "area",
                "electricity_source",
            ]
        )
        .agg(
            first_year=("year", "min"),
            last_year=("year", "max"),
            observations=("year", "count"),
            available_share_values=(
                "share_of_generation_pct",
                "count",
            ),
            available_generation_values=(
                "generation_twh",
                "count",
            ),
        )
        .reset_index()
    )

    save_csv(
        coverage,
        "global_transition_data_coverage.csv",
    )

    return coverage


# ============================================================
# 13. QUALITY REPORT
# ============================================================

def create_quality_report(
    df,
    countries,
    transition,
    duplicate_keys,
):
    report = {
        "module": MODULE_NAME,
        "module_version": MODULE_VERSION,
        "generated_at": timestamp_utc(),
        "input_records": int(len(df)),
        "invalid_input_records": int(
            (df["validation_issue"] != "").sum()
        ),
        "country_records": int(len(countries)),
        "transition_records": int(len(transition)),
        "unique_countries_or_economies": int(
            transition["area"].nunique()
        ),
        "duplicate_transition_keys": int(
            duplicate_keys
        ),
        "missing_share_values": int(
            transition[
                "share_of_generation_pct"
            ].isna().sum()
        ),
        "missing_generation_values": int(
            transition["generation_twh"].isna().sum()
        ),
        "missing_aggregation_flags": (
            int(
                transition[
                    "is_aggregated_source"
                ].isna().sum()
            )
            if "is_aggregated_source" in transition.columns
            else None
        ),
        "methodology": [
            "Only valid country/economy observations are included.",
            "Regional aggregates are excluded.",
            "Renewables, Fossil and Clean are retained as separate published indicators.",
            "Transition categories are never added together.",
            "Missing values are not replaced with zero.",
            "Duplicate country-year-category keys are rejected.",
            "Year-to-year share differences are expressed in percentage points.",
            "Generation changes are expressed in TWh.",
            "Relative percentage changes are reported separately from percentage-point changes.",
            "Clean electricity is not synonymous with renewable electricity because it includes nuclear generation.",
        ],
    }

    atomic_write_json(
        report,
        OUTPUT_DIR / "global_energy_transition_quality_report.json",
    )

    return report


# ============================================================
# 14. PROCESSING REPORT
# ============================================================

def create_processing_report(
    df,
    countries,
    transition,
    india_history,
    duplicate_keys,
):
    india_years = sorted(
        india_history["year"]
        .dropna()
        .unique()
        .tolist()
    )

    report = {
        "module": MODULE_NAME,
        "module_version": MODULE_VERSION,
        "status": "SUCCESS",
        "generated_at": timestamp_utc(),
        "input_records": int(len(df)),
        "country_records": int(len(countries)),
        "transition_records": int(len(transition)),
        "unique_countries_or_economies": int(
            transition["area"].nunique()
        ),
        "transition_categories": TRANSITION_SOURCES,
        "duplicate_transition_keys": int(
            duplicate_keys
        ),
        "india": {
            "records": int(len(india_history)),
            "first_year": (
                safe_int(min(india_years))
                if india_years else None
            ),
            "last_year": (
                safe_int(max(india_years))
                if india_years else None
            ),
        },
        "methodology": [
            "Uses Ember's published Renewables, Fossil and Clean categories.",
            "Transition categories are kept separate and never summed.",
            "Country/economy records are analysed separately from regional records.",
            "Latest observations are selected independently for each country and category.",
            "Country rankings are descriptive, not performance scores.",
            "Year-to-year share changes are expressed in percentage points.",
            "Generation changes are expressed in TWh.",
            "Missing observations are not imputed.",
            "Different latest observation years must be considered when comparing countries.",
            "Clean electricity is not synonymous with renewable electricity because it includes nuclear generation.",
        ],
        "output_directory": str(OUTPUT_DIR),
    }

    atomic_write_json(
        report,
        OUTPUT_DIR / "global_energy_transition_report.json",
    )

    return report


# ============================================================
# 15. MAIN EXECUTION
# ============================================================

def main():
    original = load_dataset()

    df = prepare_dataset(original)

    countries = get_country_data(df)

    if countries.empty:
        raise ValueError(
            "No valid country/economy records found."
        )

    transition, duplicate_keys = (
        create_transition_dataset(countries)
    )

    trends = create_transition_trends(
        transition
    )

    latest = create_latest_observations(
        transition
    )

    renewable_ranking = create_share_ranking(
        latest,
        "Renewables",
        "renewable_share_rank",
        "global_renewable_share_ranking.csv",
    )

    fossil_ranking = create_share_ranking(
        latest,
        "Fossil",
        "fossil_share_rank",
        "global_fossil_share_ranking.csv",
    )

    clean_ranking = create_share_ranking(
        latest,
        "Clean",
        "clean_share_rank",
        "global_clean_share_ranking.csv",
    )

    india_history = create_india_history(
        transition
    )

    india_renewables = create_india_renewable_trend(
        india_history
    )

    india_fossil_clean = create_india_fossil_clean(
        india_history
    )

    india_summary = create_india_yearly_summary(
        india_history
    )

    coverage = create_transition_coverage(
        transition
    )

    quality = create_quality_report(
        df,
        countries,
        transition,
        duplicate_keys,
    )

    report = create_processing_report(
        df,
        countries,
        transition,
        india_history,
        duplicate_keys,
    )

    print("\nTRANSITION ANALYTICS SUMMARY")
    print("=" * 68)

    print(
        "Country/economies:",
        transition["area"].nunique(),
    )

    print(
        "Transition records:",
        f"{len(transition):,}",
    )

    print(
        "Duplicate keys:",
        duplicate_keys,
    )

    print(
        "India transition records:",
        len(india_history),
    )

    print(
        "India renewable observations:",
        len(india_renewables),
    )

    print(
        "India fossil/clean observations:",
        len(india_fossil_clean),
    )

    print(
        "India yearly summary rows:",
        len(india_summary),
    )

    print(
        "Coverage records:",
        len(coverage),
    )

    print(
        "Invalid input records:",
        quality["invalid_input_records"],
    )

    print(
        "\nGLOBAL ENERGY TRANSITION ANALYSIS COMPLETED"
    )
    print("=" * 68)


if __name__ == "__main__":
    main()
