
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA STATE GENERATION ANALYTICS V2
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = (
    ROOT / "data" / "processed" / "india"
)

INPUT = (
    DATA_DIR / "india_generation_cleaned.csv"
)

OUTPUT = (
    DATA_DIR / "generation_analytics"
)

MODULE_VERSION = "2.0.0"

REQUIRED_COLUMNS = [
    "state",
    "reporting_month",
    "fuel",
    "station",
    "installed_capacity",
    "program_generation",
    "actual_generation",
]

NUMERIC_COLUMNS = [
    "installed_capacity",
    "program_generation",
    "actual_generation",
]


# ============================================================
# UTILITIES
# ============================================================

def utc_timestamp():

    return datetime.now(
        timezone.utc
    ).isoformat()


def atomic_csv(df, filename):

    path = OUTPUT / filename

    temporary = path.with_name(
        path.stem + ".tmp" + path.suffix
    )

    df.to_csv(
        temporary,
        index=False,
    )

    os.replace(
        temporary,
        path,
    )


def atomic_json(data, filename):

    path = OUTPUT / filename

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


def normalize_text(series):

    return (
        series.astype("string")
        .str.strip()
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


def safe_numeric(series):

    values = pd.to_numeric(
        series,
        errors="coerce",
    )

    return values.replace(
        [np.inf, -np.inf],
        np.nan,
    )


def safe_sum(series):

    return series.sum(
        min_count=1
    )


def safe_percentage(numerator, denominator):

    return np.divide(
        numerator * 100,
        denominator,
        out=np.full(
            len(numerator),
            np.nan,
            dtype=float,
        ),
        where=(
            denominator.notna()
            & (denominator != 0)
        ),
    )


def json_number(value):

    if pd.isna(value):
        return None

    value = float(value)

    return (
        value
        if np.isfinite(value)
        else None
    )


# ============================================================
# DATA LOADING
# ============================================================

def load_data():

    if not INPUT.exists():

        raise FileNotFoundError(
            f"Missing generation dataset: {INPUT}"
        )

    if INPUT.stat().st_size == 0:

        raise ValueError(
            "Generation dataset is empty."
        )

    df = pd.read_csv(
        INPUT,
        low_memory=False,
    )

    if df.empty:

        raise ValueError(
            "Generation dataset contains no records."
        )

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Missing required columns: {missing}"
        )

    return df


# ============================================================
# PREPARATION AND QUALITY AUDIT
# ============================================================

def prepare_data(df):

    df = df.copy()

    quality = {
        "input_records": int(len(df)),
        "numeric_conversion_failures": {},
        "negative_value_records": {},
    }

    # Text fields

    for column in [
        "state",
        "fuel",
        "station",
    ]:

        df[column] = normalize_text(
            df[column]
        )

    # Reporting month

    original_dates = df[
        "reporting_month"
    ].copy()

    parsed_dates = pd.to_datetime(
        original_dates,
        errors="coerce",
    )

    fallback_mask = (
        parsed_dates.isna()
        & original_dates.notna()
    )

    if fallback_mask.any():

        parsed_dates.loc[
            fallback_mask
        ] = pd.to_datetime(
            original_dates.loc[
                fallback_mask
            ],
            format="%b-%y",
            errors="coerce",
        )

    df["reporting_month"] = (
        parsed_dates.dt.to_period("M")
        .dt.to_timestamp()
    )

    quality["invalid_reporting_months"] = int(
        df["reporting_month"].isna().sum()
    )

    # Numeric fields

    for column in NUMERIC_COLUMNS:

        original_non_null = int(
            df[column].notna().sum()
        )

        converted = safe_numeric(
            df[column]
        )

        quality[
            "numeric_conversion_failures"
        ][column] = (
            original_non_null
            - int(converted.notna().sum())
        )

        quality[
            "negative_value_records"
        ][column] = int(
            (converted < 0).sum()
        )

        df[column] = converted

    # Duplicate audit

    quality["exact_duplicate_records"] = int(
        df.duplicated().sum()
    )

    # Keep source rows. Aggregation should not silently
    # discard legitimate repeated station observations.

    quality["missing_state_records"] = int(
        df["state"].isna().sum()
    )

    quality["missing_station_records"] = int(
        df["station"].isna().sum()
    )

    quality["missing_fuel_records"] = int(
        df["fuel"].isna().sum()
    )

    quality["missing_actual_generation"] = int(
        df["actual_generation"].isna().sum()
    )

    quality["retained_records"] = int(
        len(df)
    )

    return df, quality


# ============================================================
# AGGREGATION ENGINE
# ============================================================

def aggregate_generation(
    df,
    grouping_columns,
):

    result = (
        df.groupby(
            grouping_columns,
            dropna=False,
        )
        .agg(
            station_records=(
                "station",
                "count",
            ),
            installed_capacity_total=(
                "installed_capacity",
                safe_sum,
            ),
            program_generation_total=(
                "program_generation",
                safe_sum,
            ),
            actual_generation_total=(
                "actual_generation",
                safe_sum,
            ),
        )
        .reset_index()
    )

    result["generation_variance"] = (
        result["actual_generation_total"]
        - result["program_generation_total"]
    )

    result["generation_achievement_pct"] = safe_percentage(
        result["actual_generation_total"],
        result["program_generation_total"],
    )

    return result


# ============================================================
# STATE ANALYTICS
# ============================================================

def build_state_summary(df):

    result = aggregate_generation(
        df,
        [
            "reporting_month",
            "state",
        ],
    )

    return result.sort_values(
        [
            "reporting_month",
            "actual_generation_total",
        ],
        ascending=[
            True,
            False,
        ],
        na_position="last",
    ).reset_index(drop=True)


# ============================================================
# STATE-FUEL ANALYTICS
# ============================================================

def build_fuel_summary(df):

    result = aggregate_generation(
        df,
        [
            "reporting_month",
            "state",
            "fuel",
        ],
    )

    return result.sort_values(
        [
            "reporting_month",
            "state",
            "actual_generation_total",
        ],
        ascending=[
            True,
            True,
            False,
        ],
        na_position="last",
    ).reset_index(drop=True)


# ============================================================
# NATIONAL FUEL ANALYTICS
# ============================================================

def build_national_fuel_summary(df):

    result = aggregate_generation(
        df,
        ["fuel"],
    )

    total_actual = df[
        "actual_generation"
    ].sum(min_count=1)

    result["generation_share_pct"] = safe_percentage(
        result["actual_generation_total"],
        total_actual,
    )

    return result.sort_values(
        "actual_generation_total",
        ascending=False,
        na_position="last",
    ).reset_index(drop=True)


# ============================================================
# STATE RANKING
# ============================================================

def build_state_ranking(state_summary):

    ranked = state_summary.copy()

    ranked["generation_rank"] = (
        ranked.groupby(
            "reporting_month",
            dropna=False,
        )["actual_generation_total"]
        .rank(
            method="min",
            ascending=False,
            na_option="keep",
        )
        .astype("Int64")
    )

    ranked = ranked.sort_values(
        [
            "reporting_month",
            "generation_rank",
        ],
        na_position="last",
    ).reset_index(drop=True)

    return ranked


# ============================================================
# REPORT GENERATION
# ============================================================

def build_report(
    df,
    state_summary,
    fuel_summary,
    national_fuel,
    ranked_states,
    quality,
):

    reporting_months = sorted(
        df["reporting_month"]
        .dropna()
        .dt.strftime("%Y-%m")
        .unique()
        .tolist()
    )

    valid_states = (
        ranked_states.dropna(
            subset=["actual_generation_total"]
        )
    )

    top_state = (
        valid_states.iloc[0]
        if not valid_states.empty
        else None
    )

    valid_fuels = national_fuel.dropna(
        subset=["actual_generation_total"]
    )

    top_fuel = (
        valid_fuels.iloc[0]
        if not valid_fuels.empty
        else None
    )

    report = {
        "project": "INFRAWISE",

        "module": "India State Generation Analytics",

        "module_version": MODULE_VERSION,

        "generated_at": utc_timestamp(),

        "dataset": "India Station-wise Power Generation",

        "records_analyzed": int(len(df)),

        "reporting_months": reporting_months,

        "unique_states": int(
            df["state"].nunique()
        ),

        "unique_stations": int(
            df["station"].nunique()
        ),

        "fuel_categories": sorted(
            df["fuel"].dropna().unique().tolist()
        ),

        "missing_actual_generation": int(
            df["actual_generation"].isna().sum()
        ),

        "top_state": (
            str(top_state["state"])
            if top_state is not None
            else None
        ),

        "top_state_actual_generation": (
            json_number(
                top_state["actual_generation_total"]
            )
            if top_state is not None
            else None
        ),

        "top_fuel": (
            str(top_fuel["fuel"])
            if top_fuel is not None
            else None
        ),

        "top_fuel_actual_generation": (
            json_number(
                top_fuel["actual_generation_total"]
            )
            if top_fuel is not None
            else None
        ),

        "generation_unit": "NOT YET VERIFIED",

        "capacity_unit": "NOT YET VERIFIED",

        "capacity_and_generation_kept_separate": True,

        "demand_supply_join_performed": False,

        "data_quality": quality,

        "methodology": [
            "Station-level records are aggregated by reporting month and state.",
            "Fuel analytics retain state and reporting month dimensions.",
            "National fuel contribution is aggregated independently.",
            "State rankings are calculated within each reporting month.",
            "Generation variance equals actual minus planned generation.",
            "Achievement percentage equals actual divided by planned generation.",
            "Missing metric values are excluded from their respective sums.",
            "Generation and capacity units are not assumed.",
        ],

        "limitations": [
            "Source measurement units require verification.",
            "Reporting-period completeness requires validation.",
            "A single reporting month cannot establish historical trends.",
            "Rankings represent reported generation, not operational efficiency.",
            "Generation ranking does not measure demand satisfaction.",
            "No demand-supply numerical integration is performed.",
            "Results describe source data, not current national conditions.",
        ],

        "status": "STATE_GENERATION_ANALYSIS_COMPLETED",
    }

    return report


# ============================================================
# EXPORT ENGINE
# ============================================================

def save_outputs(
    state_summary,
    fuel_summary,
    national_fuel,
    ranked_states,
    report,
):

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True,
    )

    outputs = {
        "india_state_generation_summary.csv": state_summary,
        "india_state_fuel_generation_summary.csv": fuel_summary,
        "india_national_fuel_generation_summary.csv": national_fuel,
        "india_state_generation_ranking.csv": ranked_states,
    }

    for filename, dataframe in outputs.items():

        atomic_csv(
            dataframe,
            filename,
        )

    atomic_json(
        report,
        "india_generation_analytics_report.json",
    )


# ============================================================
# MAIN
# ============================================================

def main():

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE | INDIA STATE GENERATION ANALYTICS V2"
    )

    print("=" * 65)

    # 1. Load

    print("\n1. LOADING GENERATION DATA")

    raw = load_data()

    print(
        "Source records:",
        f"{len(raw):,}",
    )

    # 2. Prepare

    print("\n2. PREPARING AND AUDITING DATA")

    df, quality = prepare_data(
        raw
    )

    # 3. Aggregate

    print("\n3. BUILDING STATE ANALYTICS")

    state_summary = build_state_summary(
        df
    )

    print("\n4. BUILDING STATE-FUEL ANALYTICS")

    fuel_summary = build_fuel_summary(
        df
    )

    print("\n5. BUILDING NATIONAL FUEL ANALYTICS")

    national_fuel = build_national_fuel_summary(
        df
    )

    print("\n6. RANKING STATES")

    ranked_states = build_state_ranking(
        state_summary
    )

    # 4. Report

    report = build_report(
        df,
        state_summary,
        fuel_summary,
        national_fuel,
        ranked_states,
        quality,
    )

    # 5. Export

    print("\n7. EXPORTING ANALYTICS")

    save_outputs(
        state_summary,
        fuel_summary,
        national_fuel,
        ranked_states,
        report,
    )

    # 6. Summary

    print("\nSTATE GENERATION ANALYTICS COMPLETED")

    print("=" * 65)

    print(
        "Records analyzed:",
        report["records_analyzed"],
    )

    print(
        "States:",
        report["unique_states"],
    )

    print(
        "Stations:",
        report["unique_stations"],
    )

    print(
        "Fuel categories:",
        report["fuel_categories"],
    )

    print(
        "\nTOP STATES BY REPORTED GENERATION:"
    )

    columns = [
        "generation_rank",
        "state",
        "actual_generation_total",
        "generation_achievement_pct",
    ]

    print(
        ranked_states[
            columns
        ].head(10).to_string(index=False)
    )

    print(
        "\nNATIONAL FUEL CONTRIBUTION:"
    )

    print(
        national_fuel[
            [
                "fuel",
                "actual_generation_total",
                "generation_share_pct",
            ]
        ].to_string(index=False)
    )

    print(
        "\nOUTPUT DIRECTORY:"
    )

    print(
        OUTPUT
    )

    print(
        "\nSTATE GENERATION ANALYTICS V2 READY."
    )


if __name__ == "__main__":
    main()
