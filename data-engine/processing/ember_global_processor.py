
from pathlib import Path
import json
import os
import tempfile
from datetime import datetime, timezone

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | GLOBAL EMBER ELECTRICITY DATA PROCESSOR
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR
    / "data"
    / "raw"
    / "global"
    / "ember_global_yearly_electricity.csv"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "global"
    / "ember_analytics"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DATASET_NAME = "Ember Global Yearly Electricity Data"
PROCESSOR_VERSION = "2.0"


REQUIRED_COLUMNS = [
    "Area",
    "ISO 3 code",
    "Year",
    "Area type",
    "Electricity source",
    "Is aggregated source",
    "Generation (TWh)",
    "Generation YoY change (TWh)",
    "Generation YoY change (%)",
    "Share of generation (%)",
    "Share of generation YoY change (% points)",
    "Capacity (GW)",
    "Emissions (MtCO2e)",
    "Emissions YoY change (MtCO2e)",
    "Emissions YoY change (%)",
    "Share of emissions (%)",
    "Emissions intensity (gCO2e/kWh)",
    "Continent",
    "Ember region",
    "EU member",
    "OECD member",
    "G20 member",
    "G7 member",
    "ASEAN member",
]

NUMERIC_COLUMNS = [
    "Year",
    "Generation (TWh)",
    "Generation YoY change (TWh)",
    "Generation YoY change (%)",
    "Share of generation (%)",
    "Share of generation YoY change (% points)",
    "Capacity (GW)",
    "Emissions (MtCO2e)",
    "Emissions YoY change (MtCO2e)",
    "Emissions YoY change (%)",
    "Share of emissions (%)",
    "Emissions intensity (gCO2e/kWh)",
]

BOOLEAN_COLUMNS = [
    "Is aggregated source",
    "EU member",
    "OECD member",
    "G20 member",
    "G7 member",
    "ASEAN member",
]

TEXT_COLUMNS = [
    "area",
    "iso_3_code",
    "area_type",
    "electricity_source",
    "continent",
    "ember_region",
]


# ============================================================
# 1. COMMON HELPERS
# ============================================================

def timestamp_utc():
    return datetime.now(timezone.utc).isoformat()


def standardise_column_name(name):
    return (
        str(name)
        .strip()
        .lower()
        .replace("%", "pct")
        .replace("(", "")
        .replace(")", "")
        .replace("-", "_")
        .replace(".", "")
        .replace(" ", "_")
    )


def atomic_write_dataframe(df, path, file_format):
    """Write a dataset to a temporary file before replacing the target."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    suffix = path.suffix or f".{file_format}"

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{path.stem}_",
        suffix=suffix,
        dir=path.parent,
    )
    os.close(fd)

    temporary_path = Path(temporary_name)

    try:
        if file_format == "csv":
            df.to_csv(temporary_path, index=False)

        elif file_format == "parquet":
            df.to_parquet(temporary_path, index=False)

        else:
            raise ValueError(
                f"Unsupported output format: {file_format}"
            )

        os.replace(temporary_path, path)

    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def atomic_write_json(data, path):
    """Write JSON atomically."""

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

        os.replace(temporary_path, path)

    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def save_csv(df, filename):
    path = OUTPUT_DIR / filename

    atomic_write_dataframe(
        df,
        path,
        "csv",
    )

    print(
        f"Saved: {path.name} | Rows: {len(df):,}"
    )


def normalise_boolean(series):
    """Convert common source boolean representations safely."""

    mapping = {
        "true": True,
        "false": False,
        "1": True,
        "0": False,
        "yes": True,
        "no": False,
        "y": True,
        "n": False,
    }

    def convert(value):
        if pd.isna(value):
            return pd.NA

        if isinstance(value, (bool, np.bool_)):
            return bool(value)

        text = str(value).strip().lower()

        if text in mapping:
            return mapping[text]

        return pd.NA

    return series.map(convert).astype("boolean")


def safe_min(series):
    value = series.min()

    if pd.isna(value):
        return None

    return int(value)


def safe_max(series):
    value = series.max()

    if pd.isna(value):
        return None

    return int(value)


# ============================================================
# 2. LOAD AND INSPECT
# ============================================================

def load_dataset():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Ember dataset not found: {INPUT_FILE}"
        )

    print("\nINFRAWISE | EMBER GLOBAL DATA PROCESSOR")
    print("=" * 65)

    df = pd.read_csv(
        INPUT_FILE,
        low_memory=False,
    )

    if df.empty:
        raise ValueError(
            "The Ember input dataset is empty."
        )

    print(f"Original records: {len(df):,}")
    print(f"Original columns: {len(df.columns)}")

    missing_columns = [
        col
        for col in REQUIRED_COLUMNS
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Required columns missing: {missing_columns}"
        )

    return df


# ============================================================
# 3. STANDARDISE AND VALIDATE
# ============================================================

def standardise_dataset(df):
    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Expected a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Cannot process an empty Ember dataset."
        )

    result = df.copy()

    original_names = list(result.columns)
    standard_names = [
        standardise_column_name(col)
        for col in original_names
    ]

    if len(standard_names) != len(set(standard_names)):
        raise ValueError(
            "Column-name standardisation produced duplicate columns."
        )

    result.columns = standard_names

    # Numeric conversion.
    for original_name in NUMERIC_COLUMNS:
        name = standardise_column_name(original_name)

        if name not in result.columns:
            continue

        result[name] = pd.to_numeric(
            result[name],
            errors="coerce",
        )

    # Boolean conversion.
    for original_name in BOOLEAN_COLUMNS:
        name = standardise_column_name(original_name)

        if name not in result.columns:
            continue

        result[name] = normalise_boolean(
            result[name]
        )

    # Text normalisation.
    for name in TEXT_COLUMNS:
        if name not in result.columns:
            continue

        result[name] = (
            result[name]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    # Preserve invalid records for audit rather than silently deleting.
    result["validation_issue"] = ""

    invalid_area = (
        result["area"].isna()
        | result["area"].eq("").fillna(True)
    )

    invalid_year = (
        result["year"].isna()
        | ~result["year"].between(
            1900,
            2100,
        ).fillna(False)
    )

    invalid_source = (
        result["electricity_source"].isna()
        | result["electricity_source"].eq("").fillna(True)
    )

    result.loc[
        invalid_area,
        "validation_issue",
    ] += "MISSING_AREA;"

    result.loc[
        invalid_year,
        "validation_issue",
    ] += "INVALID_YEAR;"

    result.loc[
        invalid_source,
        "validation_issue",
    ] += "MISSING_ELECTRICITY_SOURCE;"

    return result


# ============================================================
# 4. DATA QUALITY REGISTER
# ============================================================

def create_quality_report(df, original):
    if len(df) == 0:
        raise ValueError(
            "Cannot create a quality report for an empty dataset."
        )

    duplicate_rows = int(
        original.duplicated().sum()
    )

    missing_values = df.isna().sum()

    missing_report = pd.DataFrame({
        "column": missing_values.index,
        "missing_records": missing_values.values,
        "missing_pct": (
            missing_values.values
            / len(df)
            * 100
        ).round(3),
    })

    missing_report = missing_report.sort_values(
        "missing_records",
        ascending=False,
    )

    save_csv(
        missing_report,
        "ember_missing_values_report.csv",
    )

    invalid_records = df[
        df["validation_issue"] != ""
    ].copy()

    save_csv(
        invalid_records,
        "ember_invalid_records.csv",
    )

    area_type_counts = (
        df["area_type"]
        .value_counts(dropna=False)
    )

    report = {
        "dataset": DATASET_NAME,
        "processor_version": PROCESSOR_VERSION,
        "generated_at": timestamp_utc(),
        "source_file": INPUT_FILE.name,
        "total_records": int(len(df)),
        "total_columns": int(len(df.columns)),
        "duplicate_rows": duplicate_rows,
        "year_start": safe_min(df["year"]),
        "year_end": safe_max(df["year"]),
        "area_types": {
            str(key): int(value)
            for key, value in area_type_counts.items()
        },
        "unique_areas": int(
            df["area"].nunique()
        ),
        "unique_electricity_sources": int(
            df["electricity_source"].nunique()
        ),
        "aggregated_source_records": int(
            (df["is_aggregated_source"] == True).sum()
        ),
        "disaggregated_source_records": int(
            (df["is_aggregated_source"] == False).sum()
        ),
        "invalid_records": int(
            len(invalid_records)
        ),
        "missing_values": {
            str(key): int(value)
            for key, value in missing_values.items()
            if value > 0
        },
        "limitations": [
            "Aggregated and disaggregated source records must remain separate.",
            "Generation, demand and net imports are distinct measures.",
            "Category totals must not be added to their component categories.",
            "Missing values are preserved and are not replaced with zero.",
            "Regional and country/economy records are kept separate.",
            "No unit conversions or estimated values are introduced.",
            "The dataset ends in 2025; no 2026 data is included.",
            "Source definitions should be checked before interpreting metrics.",
        ],
    }

    atomic_write_json(
        report,
        OUTPUT_DIR / "ember_data_quality_report.json",
    )

    print("\nDATA QUALITY SUMMARY")
    print("-" * 50)
    print("Duplicate rows:", duplicate_rows)
    print("Invalid records:", len(invalid_records))
    print("Unique areas:", df["area"].nunique())
    print(
        "Unique sources:",
        df["electricity_source"].nunique(),
    )

    return report


# ============================================================
# 5. GEOGRAPHIC AND SOURCE SUMMARIES
# ============================================================

def create_dimension_summaries(df):
    area_summary = (
        df.groupby(
            ["area_type", "area"],
            dropna=False,
        )
        .agg(
            record_count=("year", "size"),
            first_year=("year", "min"),
            last_year=("year", "max"),
            source_count=("electricity_source", "nunique"),
        )
        .reset_index()
    )

    save_csv(
        area_summary,
        "ember_area_coverage.csv",
    )

    source_summary = (
        df.groupby(
            [
                "electricity_source",
                "is_aggregated_source",
            ],
            dropna=False,
        )
        .agg(
            record_count=("year", "size"),
            first_year=("year", "min"),
            last_year=("year", "max"),
            area_count=("area", "nunique"),
        )
        .reset_index()
    )

    save_csv(
        source_summary,
        "ember_electricity_source_coverage.csv",
    )

    annual_coverage = (
        df.groupby(
            ["year", "area_type"],
            dropna=False,
        )
        .agg(
            record_count=("area", "size"),
            area_count=("area", "nunique"),
            source_count=("electricity_source", "nunique"),
        )
        .reset_index()
    )

    save_csv(
        annual_coverage,
        "ember_annual_data_coverage.csv",
    )

    # Keep aggregated and disaggregated rows separate.
    for flag, label in [
        (True, "aggregated"),
        (False, "disaggregated"),
    ]:
        subset = df[
            df["is_aggregated_source"] == flag
        ].copy()

        save_csv(
            subset,
            f"ember_{label}_records.csv",
        )


# ============================================================
# 6. TOTAL GENERATION ANALYTICS
# ============================================================

def create_generation_analytics(df):
    total_generation = df[
        (
            df["electricity_source"]
            == "Total generation"
        )
        & (
            df["area_type"]
            == "Country or economy"
        )
    ].copy()

    total_generation = total_generation.sort_values(
        ["area", "year"]
    )

    save_csv(
        total_generation,
        "ember_country_total_generation.csv",
    )

    # Regional records remain separate from country records.
    regional_generation = df[
        (
            df["electricity_source"]
            == "Total generation"
        )
        & (
            df["area_type"]
            == "Region"
        )
    ].copy()

    regional_generation = regional_generation.sort_values(
        ["area", "year"]
    )

    save_csv(
        regional_generation,
        "ember_regional_total_generation.csv",
    )

    # Extract selected indicators without adding categories together.
    key_sources = [
        "Total generation",
        "Demand",
        "Renewables",
        "Clean",
        "Fossil",
        "Net imports",
    ]

    key_metrics = df[
        (
            df["area_type"]
            == "Country or economy"
        )
        & (
            df["electricity_source"].isin(key_sources)
        )
    ].copy()

    save_csv(
        key_metrics,
        "ember_country_key_electricity_metrics.csv",
    )


# ============================================================
# 7. GLOBAL PROCESSING SUMMARY
# ============================================================

def create_processing_summary(df):
    summary = {
        "dataset": "INFRAWISE Global Ember Analytics",
        "status": "SUCCESS",
        "processor_version": PROCESSOR_VERSION,
        "generated_at": timestamp_utc(),
        "records_processed": int(len(df)),
        "years": {
            "start": safe_min(df["year"]),
            "end": safe_max(df["year"]),
        },
        "geography": {
            "country_or_economy_records": int(
                (
                    df["area_type"]
                    == "Country or economy"
                ).sum()
            ),
            "regional_records": int(
                (
                    df["area_type"]
                    == "Region"
                ).sum()
            ),
            "unique_areas": int(
                df["area"].nunique()
            ),
        },
        "source_categories": sorted(
            df["electricity_source"]
            .dropna()
            .unique()
            .tolist()
        ),
        "outputs_directory": str(OUTPUT_DIR),
        "analytical_policy": [
            "No double counting of aggregated and disaggregated sources.",
            "No summation of overlapping electricity source categories.",
            "No mixing of regional and country/economy records.",
            "No conversion of missing values to zero.",
            "Invalid records are retained in the cleaned dataset and separately reported.",
        ],
    }

    atomic_write_json(
        summary,
        OUTPUT_DIR / "ember_processing_summary.json",
    )

    print("\nPROCESSING SUMMARY")
    print("=" * 65)
    print(
        "Records processed:",
        f"{len(df):,}",
    )
    print(
        "Years:",
        df["year"].min(),
        "-",
        df["year"].max(),
    )
    print(
        "Unique areas:",
        df["area"].nunique(),
    )
    print(
        "Source categories:",
        df["electricity_source"].nunique(),
    )

    return summary


# ============================================================
# 8. MAIN EXECUTION
# ============================================================

def main():
    original = load_dataset()

    df = standardise_dataset(original)

    # Save complete standardised dataset.
    parquet_path = (
        OUTPUT_DIR
        / "ember_global_cleaned.parquet"
    )

    csv_path = (
        OUTPUT_DIR
        / "ember_global_cleaned.csv"
    )

    atomic_write_dataframe(
        df,
        parquet_path,
        "parquet",
    )

    atomic_write_dataframe(
        df,
        csv_path,
        "csv",
    )

    print("\nCLEANED DATASET SAVED")
    print("Parquet:", parquet_path.name)
    print("CSV:", csv_path.name)

    create_quality_report(
        df,
        original,
    )

    create_dimension_summaries(df)

    create_generation_analytics(df)

    create_processing_summary(df)

    print("\n" + "=" * 65)
    print("EMBER GLOBAL PROCESSING COMPLETED SUCCESSFULLY")
    print("=" * 65)


if __name__ == "__main__":
    main()
