
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA RENEWABLE GENERATION ANALYTICS V2
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
    / "india_generation_cleaned.csv"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
    / "renewable_analytics"
)

MODULE_VERSION = "2.0.0"

OUTPUT_FILES = [
    "india_fuel_generation_summary.csv",
    "india_renewable_vs_nonrenewable.csv",
    "india_state_renewable_summary.csv",
    "india_state_renewable_fuel_breakdown.csv",
    "india_regional_renewable_summary.csv",
    "india_capacity_generation_summary.csv",
    "india_renewable_analytics_report.json",
]


# ============================================================
# FUEL CLASSIFICATION
# ============================================================

RENEWABLE_FUELS = {
    "HYDRO",
    "LARGE HYDRO",
    "SMALL HYDRO",
    "WIND",
    "SOLAR",
    "BIOMASS",
    "BIOPOWER",
    "BAGASSE",
    "WASTE TO ENERGY",
    "WASTE-TO-ENERGY",
    "RENEWABLE",
    "OTHER RENEWABLE",
}

NON_RENEWABLE_FUELS = {
    "COAL",
    "LIGNITE",
    "GAS",
    "NATURAL GAS",
    "DIESEL",
    "OIL",
    "NUCLEAR",
    "THERMAL",
    "COAL AND LIGNITE",
    "FOSSIL",
    "OTHER FOSSIL",
}


# ============================================================
# OUTPUT UTILITIES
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
# SAFE VALUE UTILITIES
# ============================================================

def safe_numeric(series):

    result = pd.to_numeric(
        series,
        errors="coerce",
    )

    return result.replace(
        [np.inf, -np.inf],
        np.nan,
    )


def safe_float(value):

    if pd.isna(value):
        return None

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


def safe_percentage(numerator, denominator):

    numerator = np.asarray(
        numerator,
        dtype=float,
    )

    denominator = np.asarray(
        denominator,
        dtype=float,
    )

    numerator, denominator = np.broadcast_arrays(
        numerator,
        denominator,
    )

    result = np.full(
        numerator.shape,
        np.nan,
        dtype=float,
    )

    valid = (
        np.isfinite(numerator)
        & np.isfinite(denominator)
        & (denominator > 0)
    )

    np.divide(
        numerator * 100,
        denominator,
        out=result,
        where=valid,
    )

    return result


# ============================================================
# DATA PREPARATION
# ============================================================

def load_and_prepare_data():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    df = pd.read_csv(
        INPUT_FILE,
        low_memory=False,
    )

    if df.empty:

        raise ValueError(
            "India generation dataset is empty."
        )

    df.columns = [
        str(column).strip().lower()
        for column in df.columns
    ]

    if df.columns.duplicated().any():

        duplicates = df.columns[
            df.columns.duplicated()
        ].tolist()

        raise ValueError(
            f"Duplicate normalized columns: {duplicates}"
        )

    required = [
        "state",
        "region",
        "fuel",
        "actual_generation",
        "installed_capacity",
        "reporting_month",
    ]

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Missing required columns: {missing}"
        )

    original_count = len(df)

    # Normalize categorical columns.

    for column in [
        "state",
        "region",
        "fuel",
        "reporting_month",
    ]:

        df[column] = (
            df[column]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    df["fuel"] = (
        df["fuel"]
        .str.upper()
    )

    # Normalize numeric columns.

    numeric_audit = {}

    for column in [
        "actual_generation",
        "installed_capacity",
    ]:

        original_non_null = int(
            df[column].notna().sum()
        )

        df[column] = safe_numeric(
            df[column]
        )

        numeric_audit[column] = {
            "source_non_null": original_non_null,
            "valid_numeric": int(
                df[column].notna().sum()
            ),
            "invalid_numeric": int(
                original_non_null
                - df[column].notna().sum()
            ),
        }

    missing_fuel_records = int(
        df["fuel"].isna().sum()
    )

    missing_generation_records = int(
        df["actual_generation"].isna().sum()
    )

    missing_state_records = int(
        df["state"].isna().sum()
    )

    missing_region_records = int(
        df["region"].isna().sum()
    )

    # Preserve records with missing generation or fuel
    # in the audit, but exclude them from generation totals.

    excluded = df[
        df["fuel"].isna()
        | df["actual_generation"].isna()
    ].copy()

    valid = df.dropna(
        subset=[
            "fuel",
            "actual_generation",
        ]
    ).copy()

    if valid.empty:

        raise ValueError(
            "No valid fuel and generation records remain."
        )

    # Negative values remain visible in the data,
    # but are flagged for review.

    valid["negative_generation_flag"] = (
        valid["actual_generation"] < 0
    )

    valid["negative_capacity_flag"] = (
        valid["installed_capacity"] < 0
    )

    valid["missing_capacity_flag"] = (
        valid["installed_capacity"].isna()
    )

    audit = {

        "input_records": original_count,

        "analysis_records": int(len(valid)),

        "excluded_records": int(len(excluded)),

        "missing_fuel_records": missing_fuel_records,

        "missing_generation_records": missing_generation_records,

        "missing_state_records": missing_state_records,

        "missing_region_records": missing_region_records,

        "negative_generation_records": int(
            valid["negative_generation_flag"].sum()
        ),

        "negative_capacity_records": int(
            valid["negative_capacity_flag"].sum()
        ),

        "missing_capacity_records": int(
            valid["missing_capacity_flag"].sum()
        ),

        "numeric_conversion": numeric_audit,

    }

    return valid, excluded, audit


# ============================================================
# FUEL CLASSIFICATION
# ============================================================

def classify_fuel(fuel):

    if pd.isna(fuel):
        return "UNCLASSIFIED"

    normalized = str(fuel).strip().upper()

    if normalized in RENEWABLE_FUELS:
        return "RENEWABLE"

    if normalized in NON_RENEWABLE_FUELS:
        return "NON-RENEWABLE"

    return "UNCLASSIFIED"


def apply_fuel_classification(df):

    result = df.copy()

    result["generation_type"] = (
        result["fuel"]
        .apply(classify_fuel)
    )

    return result


# ============================================================
# GROUP AGGREGATION
# ============================================================

def aggregate_generation(grouped):

    return grouped.agg(
        records=("actual_generation", "count"),
        actual_generation=(
            "actual_generation",
            lambda values: values.sum(min_count=1),
        ),
        average_generation=(
            "actual_generation",
            "mean",
        ),
        installed_capacity=(
            "installed_capacity",
            lambda values: values.sum(min_count=1),
        ),
    )


def add_generation_share(dataframe, total_generation):

    if (
        total_generation is not None
        and np.isfinite(total_generation)
        and total_generation > 0
    ):

        dataframe["generation_share_pct"] = (
            dataframe["actual_generation"]
            / total_generation
            * 100
        )

    else:

        dataframe["generation_share_pct"] = np.nan

    return dataframe


# ============================================================
# FUEL-WISE GENERATION
# ============================================================

def build_fuel_summary(df, total_generation):

    fuel_summary = (
        df.groupby(
            "fuel",
            as_index=False,
        )
        .agg(
            records=("actual_generation", "count"),
            actual_generation=(
                "actual_generation",
                lambda values: values.sum(min_count=1),
            ),
            average_generation=(
                "actual_generation",
                "mean",
            ),
            installed_capacity=(
                "installed_capacity",
                lambda values: values.sum(min_count=1),
            ),
        )
    )

    fuel_summary = add_generation_share(
        fuel_summary,
        total_generation,
    )

    fuel_summary = fuel_summary.sort_values(
        "actual_generation",
        ascending=False,
        na_position="last",
    )

    return fuel_summary.reset_index(
        drop=True
    )


# ============================================================
# RENEWABLE VS NON-RENEWABLE
# ============================================================

def build_type_summary(df, total_generation):

    type_summary = (
        df.groupby(
            "generation_type",
            as_index=False,
        )
        .agg(
            actual_generation=(
                "actual_generation",
                lambda values: values.sum(min_count=1),
            ),
            station_records=(
                "actual_generation",
                "count",
            ),
            installed_capacity=(
                "installed_capacity",
                lambda values: values.sum(min_count=1),
            ),
            fuel_categories=(
                "fuel",
                "nunique",
            ),
        )
    )

    type_summary = add_generation_share(
        type_summary,
        total_generation,
    )

    return type_summary.sort_values(
        "generation_type"
    ).reset_index(
        drop=True
    )


# ============================================================
# STATE-WISE RENEWABLE GENERATION
# ============================================================

def build_state_summary(renewable):

    state_data = renewable.dropna(
        subset=["state"]
    ).copy()

    if state_data.empty:

        return pd.DataFrame(
            columns=[
                "state",
                "renewable_generation",
                "renewable_station_records",
                "renewable_capacity",
                "renewable_generation_share_pct",
            ]
        )

    state_summary = (
        state_data.groupby(
            "state",
            as_index=False,
        )
        .agg(
            renewable_generation=(
                "actual_generation",
                lambda values: values.sum(min_count=1),
            ),
            renewable_station_records=(
                "actual_generation",
                "count",
            ),
            renewable_capacity=(
                "installed_capacity",
                lambda values: values.sum(min_count=1),
            ),
        )
    )

    total_renewable = (
        state_summary["renewable_generation"].sum(
            min_count=1
        )
    )

    state_summary["renewable_generation_share_pct"] = (
        safe_percentage(
            state_summary["renewable_generation"],
            total_renewable,
        )
    )

    return state_summary.sort_values(
        "renewable_generation",
        ascending=False,
        na_position="last",
    ).reset_index(
        drop=True
    )


# ============================================================
# STATE-WISE FUEL BREAKDOWN
# ============================================================

def build_state_fuel_breakdown(renewable):

    state_fuel = renewable.dropna(
        subset=[
            "state",
            "fuel",
        ]
    ).copy()

    if state_fuel.empty:

        return pd.DataFrame(
            columns=[
                "state",
                "fuel",
                "actual_generation",
                "records",
            ]
        )

    result = (
        state_fuel.groupby(
            [
                "state",
                "fuel",
            ],
            as_index=False,
        )
        .agg(
            actual_generation=(
                "actual_generation",
                lambda values: values.sum(min_count=1),
            ),
            records=(
                "actual_generation",
                "count",
            ),
        )
    )

    return result.sort_values(
        [
            "state",
            "actual_generation",
        ],
        ascending=[
            True,
            False,
        ],
    ).reset_index(
        drop=True
    )


# ============================================================
# REGIONAL RENEWABLE GENERATION
# ============================================================

def build_regional_summary(renewable):

    regional = renewable.dropna(
        subset=["region"]
    ).copy()

    if regional.empty:

        return pd.DataFrame(
            columns=[
                "region",
                "renewable_generation",
                "station_records",
                "renewable_capacity",
            ]
        )

    region_summary = (
        regional.groupby(
            "region",
            as_index=False,
        )
        .agg(
            renewable_generation=(
                "actual_generation",
                lambda values: values.sum(min_count=1),
            ),
            station_records=(
                "actual_generation",
                "count",
            ),
            renewable_capacity=(
                "installed_capacity",
                lambda values: values.sum(min_count=1),
            ),
        )
    )

    return region_summary.sort_values(
        "renewable_generation",
        ascending=False,
        na_position="last",
    ).reset_index(
        drop=True
    )


# ============================================================
# CAPACITY AND GENERATION COMPARISON
# ============================================================

def build_capacity_summary(df):

    capacity_summary = (
        df.groupby(
            "generation_type",
            as_index=False,
        )
        .agg(
            installed_capacity=(
                "installed_capacity",
                lambda values: values.sum(min_count=1),
            ),
            actual_generation=(
                "actual_generation",
                lambda values: values.sum(min_count=1),
            ),
            records=(
                "actual_generation",
                "count",
            ),
        )
    )

    capacity_summary["capacity_generation_ratio"] = np.where(
        capacity_summary["actual_generation"] > 0,
        (
            capacity_summary["installed_capacity"]
            / capacity_summary["actual_generation"]
        ),
        np.nan,
    )

    capacity_summary["interpretation_warning"] = (
        "Capacity and generation units and time bases "
        "are unverified. Ratio is descriptive only."
    )

    return capacity_summary


# ============================================================
# COVERAGE AND CLASSIFICATION AUDIT
# ============================================================

def build_coverage(df, excluded):

    reporting_months = sorted(
        df["reporting_month"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    fuel_categories = sorted(
        df["fuel"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    classification_counts = (
        df["generation_type"]
        .value_counts()
        .to_dict()
    )

    unclassified_fuels = sorted(
        df.loc[
            df["generation_type"] == "UNCLASSIFIED",
            "fuel",
        ]
        .dropna()
        .unique()
        .tolist()
    )

    return {

        "reporting_months": reporting_months,

        "fuel_categories": fuel_categories,

        "states": int(
            df["state"].nunique()
        ),

        "regions": int(
            df["region"].nunique()
        ),

        "station_records": int(len(df)),

        "excluded_records": int(len(excluded)),

        "generation_type_record_counts": {
            str(key): int(value)
            for key, value in classification_counts.items()
        },

        "unclassified_fuels": unclassified_fuels,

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
        "\nINFRAWISE | INDIA RENEWABLE GENERATION ANALYTICS V2"
    )

    print("=" * 72)

    # 1. Load data

    df, excluded, data_audit = load_and_prepare_data()

    # 2. Classify fuel categories

    df = apply_fuel_classification(
        df
    )

    # 3. Overall generation

    total_generation = df[
        "actual_generation"
    ].sum(min_count=1)

    if pd.isna(total_generation):

        raise ValueError(
            "No valid generation total could be calculated."
        )

    # 4. Fuel summary

    fuel_summary = build_fuel_summary(
        df,
        total_generation,
    )

    # 5. Renewable and non-renewable summary

    type_summary = build_type_summary(
        df,
        total_generation,
    )

    # 6. Renewable subset

    renewable = df[
        df["generation_type"] == "RENEWABLE"
    ].copy()

    # 7. State summary

    state_summary = build_state_summary(
        renewable
    )

    # 8. State fuel breakdown

    state_fuel = build_state_fuel_breakdown(
        renewable
    )

    # 9. Regional summary

    region_summary = build_regional_summary(
        renewable
    )

    # 10. Capacity summary

    capacity_summary = build_capacity_summary(
        df
    )

    # 11. Coverage

    coverage = build_coverage(
        df,
        excluded,
    )

    # 12. Renewable total

    renewable_total = renewable[
        "actual_generation"
    ].sum(min_count=1)

    if pd.isna(renewable_total):
        renewable_total = 0.0

    renewable_share = (
        safe_float(
            safe_percentage(
                renewable_total,
                total_generation,
            )
        )
    )

    # 13. Classification audit

    classification_audit = {

        "renewable_fuels": sorted(
            RENEWABLE_FUELS
        ),

        "non_renewable_fuels": sorted(
            NON_RENEWABLE_FUELS
        ),

        "unclassified_fuels": coverage[
            "unclassified_fuels"
        ],

        "unclassified_records": int(
            (
                df["generation_type"]
                == "UNCLASSIFIED"
            ).sum()
        ),

        "unknown_fuels_are_not_assumed_non_renewable": True,

    }

    # 14. Output registry

    exports = {

        "india_fuel_generation_summary.csv": fuel_summary,

        "india_renewable_vs_nonrenewable.csv": type_summary,

        "india_state_renewable_summary.csv": state_summary,

        "india_state_renewable_fuel_breakdown.csv": state_fuel,

        "india_regional_renewable_summary.csv": region_summary,

        "india_capacity_generation_summary.csv": capacity_summary,

    }

    for filename, dataframe in exports.items():

        atomic_save_csv(
            dataframe,
            OUTPUT_DIR / filename,
        )

    # 15. Research report

    report = {

        "project": "INFRAWISE",

        "module": "India Renewable Generation Analytics",

        "module_version": MODULE_VERSION,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source_file": INPUT_FILE.name,

        "coverage": coverage,

        "data_audit": data_audit,

        "classification_audit": classification_audit,

        "total_generation_records": int(len(df)),

        "total_reported_generation": safe_float(
            total_generation
        ),

        "renewable_generation": safe_float(
            renewable_total
        ),

        "renewable_share_pct": renewable_share,

        "units_verified": False,

        "time_coverage_warning": (
            "The source dataset contains October 2015 only. "
            "This is a historical cross-section, not a current "
            "or annual renewable energy assessment."
        ),

        "classification_warning": (
            "Fuel classification uses explicit source-label "
            "mappings. Unknown labels are retained as UNCLASSIFIED "
            "and are not silently assigned to non-renewable."
        ),

        "capacity_generation_warning": (
            "Installed capacity and generation have not been "
            "verified for compatible units or time bases. "
            "Their ratio is descriptive only."
        ),

        "methodology": {

            "generation_share": (
                "Fuel or generation-type reported generation "
                "divided by total reported generation multiplied by 100."
            ),

            "state_renewable_share": (
                "State renewable generation divided by total "
                "renewable generation in this extract."
            ),

            "classification": (
                "Explicit renewable and non-renewable fuel "
                "label dictionaries. Unrecognized labels remain "
                "unclassified."
            ),

        },

        "limitations": [

            "No long-term renewable growth trend can be inferred.",

            "Generation units have not been independently verified.",

            "Installed capacity and generation are not assumed to have compatible time bases.",

            "This dataset does not provide a complete modern solar and wind generation inventory.",

            "Fuel classification depends on the source labels and may require domain review.",

            "Unclassified fuel records are excluded from renewable-only summaries.",

            "Missing state or regional labels prevent geographic allocation of those records.",

            "Negative reported values are preserved and flagged for review.",

        ],

        "outputs": OUTPUT_FILES,

        "status": "RENEWABLE_ANALYTICS_GENERATED",

    }

    report_path = (
        OUTPUT_DIR
        / "india_renewable_analytics_report.json"
    )

    atomic_save_json(
        report,
        report_path,
    )

    # 16. Terminal summary

    print("\nDATA COVERAGE")

    print(
        "Generation records:",
        len(df),
    )

    print(
        "Excluded records:",
        len(excluded),
    )

    print(
        "States:",
        df["state"].nunique(),
    )

    print(
        "Regions:",
        df["region"].nunique(),
    )

    print(
        "Reporting months:",
        coverage["reporting_months"],
    )

    print("\nFUEL-WISE GENERATION")

    print(
        fuel_summary.round(3).to_string(index=False)
    )

    print("\nRENEWABLE VS NON-RENEWABLE")

    print(
        type_summary.round(3).to_string(index=False)
    )

    print("\nTOP RENEWABLE STATES")

    print(
        state_summary.head(10)
        .round(3)
        .to_string(index=False)
    )

    print("\nREGIONAL RENEWABLE GENERATION")

    print(
        region_summary.round(3).to_string(index=False)
    )

    print("\nFUEL CLASSIFICATION AUDIT")

    print(
        json.dumps(
            classification_audit,
            indent=2,
        )
    )

    print("\nRENEWABLE SHARE")

    print(
        f"{renewable_share:.3f}%"
        if renewable_share is not None
        else "Unavailable"
    )

    print("\nOUTPUT FILES")

    for filename in OUTPUT_FILES:

        print(
            OUTPUT_DIR / filename
        )

    print("\nSTATUS: SUCCESS")


if __name__ == "__main__":
    main()
