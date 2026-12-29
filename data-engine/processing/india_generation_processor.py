
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA GENERATION PROCESSOR V2
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR
    / "data"
    / "raw"
    / "india"
    / "india_station_wise_power_generation.csv"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
)

MODULE_VERSION = "2.0.0"


# ============================================================
# COLUMN STANDARDIZATION
# ============================================================

COLUMN_MAP = {
    "REGION_NM": "region_name",
    "MON_YR": "reporting_month",
    "REGION": "region",
    "STATE": "state",
    "SECTOR": "sector",
    "CATEGORY": "category",
    "FUEL": "fuel",
    "UTILITY": "utility",
    "STATION": "station",
    "INST_CAP": "installed_capacity",
    "PROGRAM_GENERATION": "program_generation",
    "ACTUAL GENERATION": "actual_generation",
}

REQUIRED_COLUMNS = [
    "region_name",
    "reporting_month",
    "region",
    "state",
    "sector",
    "category",
    "fuel",
    "utility",
    "station",
    "installed_capacity",
    "program_generation",
    "actual_generation",
]

TEXT_COLUMNS = [
    "region_name",
    "region",
    "state",
    "sector",
    "category",
    "fuel",
    "utility",
    "station",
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


def atomic_save_csv(dataframe, output_path):

    temporary_path = output_path.with_name(
        output_path.stem
        + ".tmp"
        + output_path.suffix
    )

    dataframe.to_csv(
        temporary_path,
        index=False,
    )

    os.replace(
        temporary_path,
        output_path,
    )


def atomic_save_parquet(dataframe, output_path):

    temporary_path = output_path.with_name(
        output_path.stem
        + ".tmp"
        + output_path.suffix
    )

    dataframe.to_parquet(
        temporary_path,
        index=False,
    )

    os.replace(
        temporary_path,
        output_path,
    )


def atomic_save_json(data, output_path):

    temporary_path = output_path.with_name(
        output_path.stem
        + ".tmp"
        + output_path.suffix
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


def normalize_column_name(column):

    return (
        str(column)
        .strip()
        .upper()
        .replace("_", " ")
        .replace("-", " ")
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


def safe_sum(series):

    return series.sum(
        min_count=1
    )


# ============================================================
# DATA LOADING
# ============================================================

def load_data():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Dataset not found: {INPUT_FILE}"
        )

    if INPUT_FILE.stat().st_size == 0:

        raise ValueError(
            "Source dataset is empty."
        )

    encodings = [
        "utf-8-sig",
        "utf-8",
        "cp1252",
        "latin1",
    ]

    last_error = None

    for encoding in encodings:

        try:

            df = pd.read_csv(
                INPUT_FILE,
                encoding=encoding,
                low_memory=False,
            )

            break

        except UnicodeDecodeError as error:

            last_error = error

    else:

        raise ValueError(
            "Unable to decode source CSV."
        ) from last_error

    if df.empty:

        raise ValueError(
            "Source CSV contains no records."
        )

    # Normalize source headers before mapping.

    df.columns = [
        normalize_column_name(column)
        for column in df.columns
    ]

    normalized_map = {
        normalize_column_name(source): target
        for source, target in COLUMN_MAP.items()
    }

    df = df.rename(
        columns=normalized_map
    )

    # Handle duplicate normalized column names.

    if df.columns.duplicated().any():

        duplicates = (
            df.columns[
                df.columns.duplicated()
            ].tolist()
        )

        raise ValueError(
            f"Duplicate columns after normalization: {duplicates}"
        )

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Required source columns missing: {missing}"
        )

    return df


# ============================================================
# DATA CLEANING
# ============================================================

def clean_data(df):

    df = df.copy()

    quality = {
        "input_records": int(len(df)),
        "numeric_conversion_failures": {},
        "negative_numeric_records": {},
        "missing_values_before_cleaning": {},
        "invalid_reporting_months": 0,
    }

    # --------------------------------------------------------
    # TEXT NORMALIZATION
    # --------------------------------------------------------

    for column in TEXT_COLUMNS:

        quality[
            "missing_values_before_cleaning"
        ][column] = int(
            df[column].isna().sum()
        )

        df[column] = normalize_text(
            df[column]
        )

    # --------------------------------------------------------
    # NUMERIC NORMALIZATION
    # --------------------------------------------------------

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
            "negative_numeric_records"
        ][column] = int(
            (converted < 0).sum()
        )

        df[column] = converted

    # --------------------------------------------------------
    # REPORTING MONTH NORMALIZATION
    # --------------------------------------------------------

    original_months = df[
        "reporting_month"
    ].copy()

    parsed_months = pd.to_datetime(
        original_months,
        format="%b-%y",
        errors="coerce",
    )

    fallback_mask = (
        parsed_months.isna()
        & original_months.notna()
    )

    if fallback_mask.any():

        parsed_months.loc[
            fallback_mask
        ] = pd.to_datetime(
            original_months.loc[
                fallback_mask
            ],
            errors="coerce",
        )

    quality[
        "invalid_reporting_months"
    ] = int(
        parsed_months.isna().sum()
    )

    df["reporting_month"] = (
        parsed_months.dt.to_period("M")
        .dt.to_timestamp()
    )

    # --------------------------------------------------------
    # DUPLICATE AUDIT
    # --------------------------------------------------------

    quality[
        "exact_duplicate_records"
    ] = int(
        df.duplicated().sum()
    )

    # Remove exact duplicate records only.

    df = df.drop_duplicates().copy()

    quality[
        "exact_duplicates_removed"
    ] = (
        quality["input_records"]
        - len(df)
    )

    # --------------------------------------------------------
    # BUSINESS KEY AUDIT
    # --------------------------------------------------------

    business_key = [
        "reporting_month",
        "region_name",
        "state",
        "sector",
        "category",
        "fuel",
        "utility",
        "station",
    ]

    duplicate_key_mask = df.duplicated(
        subset=business_key,
        keep=False,
    )

    quality[
        "business_key_duplicate_records"
    ] = int(
        duplicate_key_mask.sum()
    )

    # Business-key duplicates are retained because
    # the source may contain multiple legitimate entries.

    # --------------------------------------------------------
    # DERIVED METRICS
    # --------------------------------------------------------

    df["generation_variance"] = (
        df["actual_generation"]
        - df["program_generation"]
    )

    df["generation_achievement_pct"] = safe_percentage(
        df["actual_generation"],
        df["program_generation"],
    )

    df["year"] = (
        df["reporting_month"]
        .dt.year
        .astype("Int64")
    )

    df["month"] = (
        df["reporting_month"]
        .dt.month
        .astype("Int64")
    )

    df["year_month"] = (
        df["reporting_month"]
        .dt.strftime("%Y-%m")
    )

    # --------------------------------------------------------
    # QUALITY FLAGS
    # --------------------------------------------------------

    df["negative_capacity_flag"] = (
        df["installed_capacity"] < 0
    ).fillna(False)

    df["negative_program_generation_flag"] = (
        df["program_generation"] < 0
    ).fillna(False)

    df["negative_actual_generation_flag"] = (
        df["actual_generation"] < 0
    ).fillna(False)

    df["invalid_month_flag"] = (
        df["reporting_month"].isna()
    )

    quality["retained_records"] = int(
        len(df)
    )

    quality["missing_values_after_cleaning"] = {
        column: int(value)
        for column, value in df.isna().sum().items()
    }

    quality["invalid_month_records"] = int(
        df["invalid_month_flag"].sum()
    )

    quality["negative_value_records"] = int(
        (
            df[
                [
                    "negative_capacity_flag",
                    "negative_program_generation_flag",
                    "negative_actual_generation_flag",
                ]
            ].any(axis=1)
        ).sum()
    )

    return df, quality


# ============================================================
# SUMMARY GENERATION
# ============================================================

def create_summaries(df):

    summaries = {}

    groupings = {
        "fuel_summary": "fuel",
        "state_summary": "state",
        "region_summary": "region_name",
        "sector_summary": "sector",
        "station_summary": "station",
    }

    for filename, column in groupings.items():

        summary = (
            df.groupby(
                column,
                dropna=False,
            )
            .agg(
                station_records=(
                    "station",
                    "count",
                ),
                installed_capacity=(
                    "installed_capacity",
                    safe_sum,
                ),
                program_generation=(
                    "program_generation",
                    safe_sum,
                ),
                actual_generation=(
                    "actual_generation",
                    safe_sum,
                ),
            )
            .reset_index()
        )

        summary["generation_variance"] = (
            summary["actual_generation"]
            - summary["program_generation"]
        )

        summary["generation_achievement_pct"] = safe_percentage(
            summary["actual_generation"],
            summary["program_generation"],
        )

        summaries[filename] = summary

    return summaries


# ============================================================
# QUALITY REPORT
# ============================================================

def build_quality_report(
    df,
    quality,
):

    reporting_months = sorted(
        df["reporting_month"]
        .dropna()
        .dt.strftime("%Y-%m")
        .unique()
        .tolist()
    )

    report = {
        "project": "INFRAWISE",
        "module": "India Generation Processor",
        "module_version": MODULE_VERSION,
        "generated_at": utc_timestamp(),

        "source_file": INPUT_FILE.name,
        "source_path": str(INPUT_FILE),

        "rows": int(len(df)),
        "columns": int(len(df.columns)),

        "reporting_months": reporting_months,

        "fuel_categories": sorted(
            df["fuel"].dropna().unique().tolist()
        ),

        "state_categories": sorted(
            df["state"].dropna().unique().tolist()
        ),

        "region_categories": sorted(
            df["region_name"].dropna().unique().tolist()
        ),

        "data_scope": "India",

        "historical_coverage": (
            "Single reporting month"
            if len(reporting_months) <= 1
            else "Multiple reporting months"
        ),

        "quality_audit": quality,

        "methodology": [
            "Source columns are standardized.",
            "Numeric conversion failures are audited.",
            "Reporting dates are normalized to monthly timestamps.",
            "Exact duplicate records are removed.",
            "Business-key duplicates are retained and reported.",
            "Negative values are flagged rather than silently removed.",
            "Generation variance is actual minus planned generation.",
            "Generation achievement is actual divided by planned generation.",
            "Missing numeric values are excluded from metric sums.",
        ],

        "limitations": [
            "Measurement units require source verification.",
            "Reporting-period completeness requires validation.",
            "Station-level records may contain legitimate repeated business keys.",
            "A single reporting month cannot establish historical trends.",
            "This dataset must not be interpreted as current national generation.",
        ],

        "output_files": [
            "india_generation_cleaned.csv",
            "india_generation_cleaned.parquet",
            "fuel_summary.csv",
            "state_summary.csv",
            "region_summary.csv",
            "sector_summary.csv",
            "station_summary.csv",
            "generation_quality_report.json",
        ],
    }

    return report


# ============================================================
# EXPORT
# ============================================================

def save_outputs(
    df,
    summaries,
    report,
):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    atomic_save_csv(
        df,
        OUTPUT_DIR / "india_generation_cleaned.csv",
    )

    atomic_save_parquet(
        df,
        OUTPUT_DIR / "india_generation_cleaned.parquet",
    )

    for name, summary in summaries.items():

        atomic_save_csv(
            summary,
            OUTPUT_DIR / f"{name}.csv",
        )

    atomic_save_json(
        report,
        OUTPUT_DIR / "generation_quality_report.json",
    )

    return report


# ============================================================
# MAIN
# ============================================================

def main():

    print(
        "\nINFRAWISE | INDIA GENERATION PROCESSOR V2"
    )

    print("=" * 65)

    # 1. Load

    print("\n1. LOADING RAW GENERATION DATA")

    raw_data = load_data()

    print(
        f"Source records loaded: {len(raw_data):,}"
    )

    # 2. Clean

    print("\n2. CLEANING AND STANDARDIZING")

    cleaned_data, quality = clean_data(
        raw_data
    )

    print(
        f"Records retained: {len(cleaned_data):,}"
    )

    # 3. Summaries

    print("\n3. GENERATING ANALYTICAL SUMMARIES")

    summaries = create_summaries(
        cleaned_data
    )

    # 4. Report

    print("\n4. BUILDING QUALITY REPORT")

    report = build_quality_report(
        cleaned_data,
        quality,
    )

    # 5. Export

    print("\n5. EXPORTING PROCESSED DATA")

    save_outputs(
        cleaned_data,
        summaries,
        report,
    )

    # 6. Summary

    print("\nPROCESSING COMPLETED")

    print("=" * 65)

    print(
        "Records:",
        report["rows"],
    )

    print(
        "Reporting months:",
        report["reporting_months"],
    )

    print(
        "Fuel categories:",
        len(report["fuel_categories"]),
    )

    print(
        "States:",
        len(report["state_categories"]),
    )

    print(
        "Regions:",
        len(report["region_categories"]),
    )

    print(
        "Exact duplicates removed:",
        quality["exact_duplicates_removed"],
    )

    print(
        "Business-key duplicate records:",
        quality["business_key_duplicate_records"],
    )

    print(
        "Invalid reporting months:",
        quality["invalid_month_records"],
    )

    print(
        "\nOUTPUT DIRECTORY:",
        OUTPUT_DIR,
    )

    print(
        "\nINDIA GENERATION PROCESSOR V2 READY."
    )


if __name__ == "__main__":
    main()
