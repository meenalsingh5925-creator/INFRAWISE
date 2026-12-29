
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA GENERATION INSIGHTS ENGINE V2
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
)

OUTPUT_DIR = (
    DATA_DIR
    / "insights"
)

INPUT_FILE = (
    DATA_DIR
    / "india_generation_cleaned.csv"
)

MODULE_VERSION = "2.0.0"

REQUIRED_COLUMNS = [
    "fuel",
    "state",
    "region_name",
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


def atomic_save_csv(dataframe, filename):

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

    print(
        f"Saved: {filename} | Rows: {len(dataframe):,}"
    )


def atomic_save_json(data, filename):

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

    result = pd.to_numeric(
        series,
        errors="coerce",
    )

    return result.replace(
        [np.inf, -np.inf],
        np.nan,
    )


def safe_percentage(numerator, denominator):

    numerator = np.asarray(
        numerator,
        dtype=float,
    )

    denominator = np.asarray(
        denominator,
        dtype=float,
    )

    return np.divide(
        numerator * 100,
        denominator,
        out=np.full(
            np.broadcast_shapes(
                numerator.shape,
                denominator.shape,
            ),
            np.nan,
            dtype=float,
        ),
        where=denominator != 0,
    )


def safe_float(value):

    if pd.isna(value):
        return None

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


def safe_label(value):

    if pd.isna(value):
        return "UNSPECIFIED"

    return str(value)


# ============================================================
# DATA LOADING AND VALIDATION
# ============================================================

def load_data():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Missing input: {INPUT_FILE}"
        )

    if INPUT_FILE.stat().st_size == 0:

        raise ValueError(
            "Generation input file is empty."
        )

    df = pd.read_csv(
        INPUT_FILE,
        low_memory=False,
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

    if df.empty:

        raise ValueError(
            "Generation dataset contains no records."
        )

    original_records = len(df)

    audit = {
        "input_records": int(original_records),
        "missing_values_before_cleaning": {},
        "invalid_numeric_values": {},
        "negative_numeric_values": {},
    }

    # --------------------------------------------------------
    # NORMALIZE TEXT
    # --------------------------------------------------------

    for column in [
        "fuel",
        "state",
        "region_name",
    ]:

        audit[
            "missing_values_before_cleaning"
        ][column] = int(
            df[column].isna().sum()
        )

        df[column] = normalize_text(
            df[column]
        )

    # --------------------------------------------------------
    # NORMALIZE NUMERIC FIELDS
    # --------------------------------------------------------

    for column in NUMERIC_COLUMNS:

        original_non_null = int(
            df[column].notna().sum()
        )

        converted = safe_numeric(
            df[column]
        )

        invalid_count = (
            original_non_null
            - int(converted.notna().sum())
        )

        audit[
            "invalid_numeric_values"
        ][column] = invalid_count

        audit[
            "missing_values_before_cleaning"
        ][column] = int(
            df[column].isna().sum()
        )

        audit[
            "negative_numeric_values"
        ][column] = int(
            (converted < 0).sum()
        )

        df[column] = converted

    # --------------------------------------------------------
    # BUSINESS VALIDATION
    # --------------------------------------------------------

    negative_values = (
        df[NUMERIC_COLUMNS] < 0
    ).any(axis=1)

    audit["negative_value_records"] = int(
        negative_values.sum()
    )

    audit["missing_fuel_records"] = int(
        df["fuel"].isna().sum()
    )

    audit["missing_state_records"] = int(
        df["state"].isna().sum()
    )

    audit["missing_region_records"] = int(
        df["region_name"].isna().sum()
    )

    audit["exact_duplicate_records"] = int(
        df.duplicated().sum()
    )

    # Negative values are retained for transparency.
    # They are flagged rather than silently discarded.

    audit["retained_records"] = int(
        len(df)
    )

    audit["fuel_categories"] = int(
        df["fuel"].nunique()
    )

    audit["state_categories"] = int(
        df["state"].nunique()
    )

    audit["region_categories"] = int(
        df["region_name"].nunique()
    )

    return df, audit


# ============================================================
# AGGREGATION UTILITIES
# ============================================================

def aggregate_generation(df, group_column):

    result = (
        df.groupby(
            group_column,
            dropna=False,
        )
        .agg(
            records=(
                "actual_generation",
                "count",
            ),
            installed_capacity=(
                "installed_capacity",
                lambda values: values.sum(min_count=1),
            ),
            planned_generation=(
                "program_generation",
                lambda values: values.sum(min_count=1),
            ),
            actual_generation=(
                "actual_generation",
                lambda values: values.sum(min_count=1),
            ),
        )
        .reset_index()
    )

    result["achievement_pct"] = safe_percentage(
        result["actual_generation"],
        result["planned_generation"],
    )

    return result.sort_values(
        "actual_generation",
        ascending=False,
        na_position="last",
    ).reset_index(drop=True)


# ============================================================
# FUEL INSIGHTS
# ============================================================

def fuel_insights(df):

    result = aggregate_generation(
        df,
        "fuel",
    )

    total_actual = df[
        "actual_generation"
    ].sum(min_count=1)

    result["generation_share_pct"] = safe_percentage(
        result["actual_generation"],
        total_actual,
    )

    result["fuel_group"] = (
        result["fuel"]
        .map({
            "Bioenergy": "RENEWABLE",
            "Hydro": "RENEWABLE",
            "Solar": "RENEWABLE",
            "Wind": "RENEWABLE",
            "Coal": "FOSSIL",
            "Gas": "FOSSIL",
            "Other fossil": "FOSSIL",
            "Nuclear": "NUCLEAR",
        })
        .fillna("OTHER")
    )

    return result


# ============================================================
# GEOGRAPHICAL INSIGHTS
# ============================================================

def geographic_insights(df, column):

    return aggregate_generation(
        df,
        column,
    )


# ============================================================
# GENERATION PERFORMANCE INSIGHTS
# ============================================================

def build_performance_insights(df):

    total_actual = df[
        "actual_generation"
    ].sum(min_count=1)

    total_planned = df[
        "program_generation"
    ].sum(min_count=1)

    total_capacity = df[
        "installed_capacity"
    ].sum(min_count=1)

    total_gap = (
        total_planned - total_actual
        if pd.notna(total_planned)
        and pd.notna(total_actual)
        else np.nan
    )

    return {
        "total_actual_generation": safe_float(
            total_actual
        ),
        "total_planned_generation": safe_float(
            total_planned
        ),
        "total_installed_capacity": safe_float(
            total_capacity
        ),
        "generation_gap": safe_float(
            total_gap
        ),
        "overall_achievement_pct": safe_float(
            safe_percentage(
                total_actual,
                total_planned,
            )
        ),
    }


# ============================================================
# FINDINGS
# ============================================================

def build_findings(
    df,
    fuel,
    states,
    regions,
    audit,
):

    performance = build_performance_insights(
        df
    )

    valid_fuel = fuel.dropna(
        subset=["actual_generation"]
    )

    valid_states = states.dropna(
        subset=["actual_generation"]
    )

    valid_regions = regions.dropna(
        subset=["actual_generation"]
    )

    leading_fuel = (
        valid_fuel.iloc[0]
        if not valid_fuel.empty
        else None
    )

    leading_state = (
        valid_states.iloc[0]
        if not valid_states.empty
        else None
    )

    leading_region = (
        valid_regions.iloc[0]
        if not valid_regions.empty
        else None
    )

    findings = {
        "project": "INFRAWISE",
        "module": "India Generation Insights Engine",
        "module_version": MODULE_VERSION,
        "generated_at": utc_timestamp(),

        "dataset": "India electricity generation",

        "coverage": {
            "reporting_period": "October 2015",
            "data_scope": "India",
            "record_count": int(len(df)),
            "fuel_categories": int(
                df["fuel"].nunique()
            ),
            "state_categories": int(
                df["state"].nunique()
            ),
            "region_categories": int(
                df["region_name"].nunique()
            ),
        },

        **performance,

        "leading_fuel": (
            safe_label(leading_fuel["fuel"])
            if leading_fuel is not None
            else None
        ),

        "leading_fuel_share_pct": (
            safe_float(
                leading_fuel["generation_share_pct"]
            )
            if leading_fuel is not None
            else None
        ),

        "leading_state": (
            safe_label(leading_state["state"])
            if leading_state is not None
            else None
        ),

        "leading_region": (
            safe_label(leading_region["region_name"])
            if leading_region is not None
            else None
        ),

        "data_quality": audit,

        "interpretation": {
            "generation_share": (
                "Share of total recorded actual generation."
            ),
            "achievement_pct": (
                "Recorded actual generation divided by "
                "recorded planned generation."
            ),
            "generation_gap": (
                "Planned generation minus actual generation; "
                "not necessarily an unmet-demand measure."
            ),
        },

        "limitations": [
            "The source represents October 2015 only.",
            "The dataset is not suitable for historical forecasting.",
            "Source measurement units require verification.",
            "Installed capacity and generation reporting bases require verification.",
            "Achievement percentages describe source-reported planned versus actual values.",
            "Missing values are excluded from individual metric sums.",
            "Negative values are flagged and retained for audit transparency.",
            "Findings describe this dataset, not current national conditions.",
        ],

        "outputs": [
            "fuel_insights.csv",
            "state_insights.csv",
            "region_insights.csv",
            "generation_findings.json",
        ],
    }

    return findings


# ============================================================
# MAIN
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE | INDIA GENERATION INSIGHTS ENGINE V2"
    )

    print("=" * 65)

    # --------------------------------------------------------
    # 1. LOAD DATA
    # --------------------------------------------------------

    print("\n1. LOADING GENERATION DATA")

    df, audit = load_data()

    print(
        f"Records: {len(df):,}"
    )

    print(
        f"Fuel categories: {df['fuel'].nunique()}"
    )

    print(
        f"States: {df['state'].nunique()}"
    )

    print(
        f"Regions: {df['region_name'].nunique()}"
    )

    # --------------------------------------------------------
    # 2. GENERATE INSIGHTS
    # --------------------------------------------------------

    print("\n2. GENERATING FUEL INSIGHTS")

    fuel = fuel_insights(
        df
    )

    print("\n3. GENERATING STATE INSIGHTS")

    states = geographic_insights(
        df,
        "state",
    )

    print("\n4. GENERATING REGIONAL INSIGHTS")

    regions = geographic_insights(
        df,
        "region_name",
    )

    # --------------------------------------------------------
    # 3. BUILD FINDINGS
    # --------------------------------------------------------

    findings = build_findings(
        df,
        fuel,
        states,
        regions,
        audit,
    )

    # --------------------------------------------------------
    # 4. EXPORT OUTPUTS
    # --------------------------------------------------------

    print("\n5. EXPORTING INSIGHT DATASETS")

    atomic_save_csv(
        fuel,
        "fuel_insights.csv",
    )

    atomic_save_csv(
        states,
        "state_insights.csv",
    )

    atomic_save_csv(
        regions,
        "region_insights.csv",
    )

    atomic_save_json(
        findings,
        "generation_findings.json",
    )

    # --------------------------------------------------------
    # 5. TERMINAL SUMMARY
    # --------------------------------------------------------

    print("\nGENERATION PERFORMANCE")

    print("=" * 65)

    print(
        "Total actual generation:",
        findings["total_actual_generation"],
    )

    print(
        "Total planned generation:",
        findings["total_planned_generation"],
    )

    print(
        "Total installed capacity:",
        findings["total_installed_capacity"],
    )

    print(
        "Overall achievement:",
        findings["overall_achievement_pct"],
    )

    print("\nFUEL CONTRIBUTION")

    print(
        fuel[
            [
                "fuel",
                "actual_generation",
                "generation_share_pct",
                "achievement_pct",
            ]
        ].to_string(index=False)
    )

    print("\nTOP 5 STATES")

    print(
        states.head(5).to_string(index=False)
    )

    print("\nREGIONAL INSIGHTS")

    print(
        regions.to_string(index=False)
    )

    print("\nDATA QUALITY SUMMARY")

    print(
        json.dumps(
            audit,
            indent=4,
        )
    )

    print("\nLEADING CATEGORIES")

    print(
        "Leading fuel:",
        findings["leading_fuel"],
    )

    print(
        "Leading state:",
        findings["leading_state"],
    )

    print(
        "Leading region:",
        findings["leading_region"],
    )

    print("\nOUTPUT DIRECTORY")

    print(
        OUTPUT_DIR
    )

    print(
        "\nINDIA GENERATION INSIGHTS ENGINE V2 COMPLETED."
    )


if __name__ == "__main__":
    main()
