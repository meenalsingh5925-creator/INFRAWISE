
from pathlib import Path
import json
import os
import tempfile
from datetime import datetime, timezone

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | GLOBAL ELECTRICITY ANALYTICS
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
    / "electricity_analytics"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODULE_NAME = "INFRAWISE Global Electricity Analytics"
MODULE_VERSION = "2.0"

FUEL_SOURCES = [
    "Coal",
    "Gas",
    "Other fossil",
    "Hydro",
    "Bioenergy",
    "Other renewables",
    "Nuclear",
    "Wind",
    "Solar",
]

INDICATOR_SOURCES = [
    "Total generation",
    "Demand",
    "Renewables",
    "Clean",
    "Fossil",
    "Net imports",
]

REQUIRED_COLUMNS = [
    "area",
    "area_type",
    "year",
    "electricity_source",
    "is_aggregated_source",
    "generation_twh",
    "capacity_gw",
    "emissions_mtco2e",
    "share_of_generation_pct",
    "emissions_intensity_gco2e/kwh",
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


def normalise_boolean(series):
    mapping = {
        "true": True,
        "false": False,
        "1": True,
        "0": False,
        "yes": True,
        "no": False,
    }

    def convert(value):
        if pd.isna(value):
            return pd.NA

        if isinstance(value, (bool, np.bool_)):
            return bool(value)

        return mapping.get(
            str(value).strip().lower(),
            pd.NA,
        )

    return series.map(convert).astype("boolean")


def safe_int(value):
    if pd.isna(value):
        return None

    return int(value)


# ============================================================
# 2. LOAD AND PREPARE DATA
# ============================================================

def load_dataset():
    print(
        "\nINFRAWISE | GLOBAL ELECTRICITY ANALYTICS"
    )
    print("=" * 65)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input dataset not found: {INPUT_FILE}"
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

    numeric_columns = [
        "year",
        "generation_twh",
        "capacity_gw",
        "emissions_mtco2e",
        "share_of_generation_pct",
        "emissions_intensity_gco2e/kwh",
    ]

    for col in numeric_columns:
        result[col] = pd.to_numeric(
            result[col],
            errors="coerce",
        )

        result.loc[
            ~np.isfinite(result[col]),
            col,
        ] = np.nan

    result["is_aggregated_source"] = (
        normalise_boolean(
            result["is_aggregated_source"]
        )
    )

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

    invalid_area_type = (
        result["area_type"].isna()
        | result["area_type"].eq("").fillna(True)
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

    result.loc[
        invalid_area_type,
        "validation_issue",
    ] += "MISSING_AREA_TYPE;"

    return result


# ============================================================
# 3. COUNTRY AND REGIONAL DATA SEPARATION
# ============================================================

def separate_geographies(df):
    valid = df[
        df["validation_issue"] == ""
    ].copy()

    countries = valid[
        valid["area_type"] == "Country or economy"
    ].copy()

    regions = valid[
        valid["area_type"] == "Region"
    ].copy()

    countries["year"] = countries["year"].astype(int)
    regions["year"] = regions["year"].astype(int)

    return countries, regions


# ============================================================
# 4. COUNTRY TOTAL GENERATION TRENDS
# ============================================================

def create_total_generation_trends(countries):
    total_generation = countries[
        countries["electricity_source"]
        == "Total generation"
    ].copy()

    total_generation = total_generation.sort_values(
        ["area", "year"]
    ).reset_index(drop=True)

    save_csv(
        total_generation,
        "global_country_generation_trends.csv",
    )

    return total_generation


# ============================================================
# 5. LATEST COUNTRY GENERATION COMPARISON
# ============================================================

def create_latest_country_generation(total_generation):
    latest = (
        total_generation.sort_values(
            ["area", "year"]
        )
        .groupby(
            "area",
            as_index=False,
            sort=False,
        )
        .tail(1)
        .sort_values(
            "generation_twh",
            ascending=False,
            na_position="last",
        )
        .reset_index(drop=True)
    )

    save_csv(
        latest,
        "global_latest_country_generation.csv",
    )

    return latest


# ============================================================
# 6. COUNTRY ELECTRICITY INDICATORS
# ============================================================

def create_country_indicators(countries):
    indicators = countries[
        countries["electricity_source"].isin(
            INDICATOR_SOURCES
        )
    ].copy()

    indicators = indicators.sort_values(
        [
            "area",
            "year",
            "electricity_source",
        ]
    )

    save_csv(
        indicators,
        "global_country_electricity_indicators.csv",
    )

    return indicators


# ============================================================
# 7. DETAILED FUEL MIX
# ============================================================

def create_detailed_fuel_mix(countries):
    # Only detailed, non-aggregated source categories.
    fuel_mix = countries[
        countries["electricity_source"].isin(
            FUEL_SOURCES
        )
        & (
            countries["is_aggregated_source"]
            == False
        )
    ].copy()

    fuel_mix = fuel_mix.sort_values(
        [
            "area",
            "year",
            "electricity_source",
        ]
    )

    save_csv(
        fuel_mix,
        "global_country_detailed_fuel_mix.csv",
    )

    return fuel_mix


# ============================================================
# 8. COUNTRY EMISSIONS INDICATORS
# ============================================================

def create_country_emissions_trends(countries):
    columns = [
        "area",
        "iso_3_code",
        "year",
        "emissions_mtco2e",
        "emissions_yoy_change_mtco2e",
        "emissions_yoy_change_pct",
        "emissions_intensity_gco2e/kwh",
    ]

    missing = [
        col
        for col in columns
        if col not in countries.columns
    ]

    if missing:
        raise ValueError(
            f"Missing emissions columns: {missing}"
        )

    emissions = countries[
        countries["electricity_source"]
        == "Total generation"
    ][columns].copy()

    save_csv(
        emissions,
        "global_country_emissions_trends.csv",
    )

    return emissions


# ============================================================
# 9. INDIA GENERATION TRENDS
# ============================================================

def create_india_generation(total_generation):
    india = total_generation[
        total_generation["area"].str.upper()
        == "INDIA"
    ].copy()

    save_csv(
        india,
        "india_ember_generation_trends.csv",
    )

    return india


# ============================================================
# 10. INDIA ELECTRICITY INDICATORS
# ============================================================

def create_india_indicators(indicators):
    india = indicators[
        indicators["area"].str.upper()
        == "INDIA"
    ].copy()

    save_csv(
        india,
        "india_ember_electricity_indicators.csv",
    )

    return india


# ============================================================
# 11. INDIA DETAILED FUEL MIX
# ============================================================

def create_india_fuel_mix(fuel_mix):
    india = fuel_mix[
        fuel_mix["area"].str.upper()
        == "INDIA"
    ].copy()

    save_csv(
        india,
        "india_ember_detailed_fuel_mix.csv",
    )

    return india


# ============================================================
# 12. DATA COVERAGE AND DUPLICATE AUDIT
# ============================================================

def create_data_coverage(countries):
    duplicate_key_count = int(
        countries.duplicated(
            subset=[
                "area",
                "year",
                "electricity_source",
            ]
        ).sum()
    )

    coverage = (
        countries.groupby("area")
        .agg(
            first_year=("year", "min"),
            last_year=("year", "max"),
            records=("year", "size"),
            source_categories=(
                "electricity_source",
                "nunique",
            ),
        )
        .reset_index()
    )

    save_csv(
        coverage,
        "global_country_data_coverage.csv",
    )

    return coverage, duplicate_key_count


# ============================================================
# 13. DATA QUALITY REPORT
# ============================================================

def create_quality_report(df, countries, duplicate_count):
    quality = {
        "module": MODULE_NAME,
        "module_version": MODULE_VERSION,
        "generated_at": timestamp_utc(),
        "input_records": int(len(df)),
        "country_records": int(len(countries)),
        "invalid_records": int(
            (df["validation_issue"] != "").sum()
        ),
        "duplicate_country_year_source_keys": int(
            duplicate_count
        ),
        "unique_countries_or_economies": int(
            countries["area"].nunique()
        ),
        "missing_generation_values": int(
            countries["generation_twh"].isna().sum()
        ),
        "missing_capacity_values": int(
            countries["capacity_gw"].isna().sum()
        ),
        "missing_emissions_values": int(
            countries["emissions_mtco2e"].isna().sum()
        ),
        "missing_intensity_values": int(
            countries[
                "emissions_intensity_gco2e/kwh"
            ].isna().sum()
        ),
        "missing_aggregation_flags": int(
            countries["is_aggregated_source"].isna().sum()
        ),
        "limitations": [
            "Country/economy records are analysed separately from regional records.",
            "Fuel mix uses detailed non-aggregated source categories.",
            "Demand and net imports are not domestic generation.",
            "Overlapping aggregate source categories are not added together.",
            "Missing values are preserved and not replaced with zero.",
            "No country values are summed to construct a global total.",
            "Duplicate keys are reported and retained for audit.",
        ],
    }

    atomic_write_json(
        quality,
        OUTPUT_DIR / "global_electricity_quality_report.json",
    )

    return quality


# ============================================================
# 14. PROCESSING REPORT
# ============================================================

def create_processing_report(
    df,
    countries,
    regions,
    india_generation,
    india_indicators,
    india_fuel_mix,
    duplicate_key_count,
):
    year_start = (
        safe_int(countries["year"].min())
        if not countries.empty else None
    )

    year_end = (
        safe_int(countries["year"].max())
        if not countries.empty else None
    )

    report = {
        "module": MODULE_NAME,
        "module_version": MODULE_VERSION,
        "status": "SUCCESS",
        "generated_at": timestamp_utc(),
        "input_records": int(len(df)),
        "country_records": int(len(countries)),
        "regional_records_excluded": int(len(regions)),
        "unique_countries_or_economies": int(
            countries["area"].nunique()
        ),
        "year_start": year_start,
        "year_end": year_end,
        "india_generation_records": int(
            len(india_generation)
        ),
        "india_indicator_records": int(
            len(india_indicators)
        ),
        "india_fuel_mix_records": int(
            len(india_fuel_mix)
        ),
        "duplicate_country_year_source_keys": int(
            duplicate_key_count
        ),
        "methodology": [
            "Country/economy records are analysed separately from regional records.",
            "Generation trends use the exact Total generation category.",
            "Fuel mix uses detailed non-aggregated source categories.",
            "Demand and net imports are not treated as domestic generation.",
            "Overlapping aggregate source categories are not added together.",
            "Latest country values use each area's latest available year.",
            "No missing values are replaced with zero.",
            "No country values are summed to construct a global total.",
        ],
        "output_directory": str(OUTPUT_DIR),
    }

    atomic_write_json(
        report,
        OUTPUT_DIR / "global_electricity_analytics_report.json",
    )

    return report


# ============================================================
# 15. MAIN EXECUTION
# ============================================================

def main():
    original = load_dataset()

    df = prepare_dataset(original)

    countries, regions = separate_geographies(
        df
    )

    if countries.empty:
        raise ValueError(
            "No valid country/economy records found."
        )

    total_generation = create_total_generation_trends(
        countries
    )

    latest = create_latest_country_generation(
        total_generation
    )

    indicators = create_country_indicators(
        countries
    )

    fuel_mix = create_detailed_fuel_mix(
        countries
    )

    emissions = create_country_emissions_trends(
        countries
    )

    india_generation = create_india_generation(
        total_generation
    )

    india_indicators = create_india_indicators(
        indicators
    )

    india_fuel_mix = create_india_fuel_mix(
        fuel_mix
    )

    coverage, duplicate_key_count = (
        create_data_coverage(countries)
    )

    quality = create_quality_report(
        df,
        countries,
        duplicate_key_count,
    )

    create_processing_report(
        df,
        countries,
        regions,
        india_generation,
        india_indicators,
        india_fuel_mix,
        duplicate_key_count,
    )

    print("\nANALYTICS SUMMARY")
    print("=" * 65)

    print(
        "Country/economy records:",
        f"{len(countries):,}",
    )

    print(
        "Country/economies:",
        countries["area"].nunique(),
    )

    print(
        "Regional records excluded:",
        len(regions),
    )

    print(
        "India generation records:",
        len(india_generation),
    )

    print(
        "India fuel-mix records:",
        len(india_fuel_mix),
    )

    print(
        "Duplicate country-year-source keys:",
        duplicate_key_count,
    )

    print(
        "Invalid input records:",
        quality["invalid_records"],
    )

    print(
        "\nGLOBAL ELECTRICITY ANALYTICS COMPLETED"
    )
    print("=" * 65)


if __name__ == "__main__":
    main()
