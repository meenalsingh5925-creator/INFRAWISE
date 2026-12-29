
from pathlib import Path
import json
import os
import tempfile
from datetime import datetime, timezone

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | GLOBAL ELECTRICITY CARBON INTENSITY ANALYZER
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
    / "carbon_intensity"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODULE_NAME = "INFRAWISE Global Electricity Carbon Intensity Analyzer"
MODULE_VERSION = "2.0"

TOTAL_GENERATION_LABEL = "Total generation"
INDIA_NAME = "INDIA"

INTENSITY_COLUMN = "emissions_intensity_gco2e/kwh"

REQUIRED_COLUMNS = [
    "area",
    "iso_3_code",
    "area_type",
    "year",
    "electricity_source",
    "emissions_mtco2e",
    INTENSITY_COLUMN,
]


# ============================================================
# 1. COMMON HELPERS
# ============================================================

def timestamp_utc():
    return datetime.now(timezone.utc).isoformat()


def atomic_write_dataframe(df, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{path.stem}_",
        suffix=path.suffix,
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

    atomic_write_dataframe(
        df,
        path,
    )

    print(
        f"Saved: {filename} | Rows: {len(df):,}"
    )


def safe_int(value):
    if pd.isna(value):
        return None

    return int(value)


def safe_count_negative(series):
    numeric = pd.to_numeric(
        series,
        errors="coerce",
    )

    return int(
        (numeric < 0).sum()
    )


def validate_input_schema(df):
    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Input must be a pandas DataFrame."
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


# ============================================================
# 2. LOAD AND NORMALISE INPUT
# ============================================================

def load_dataset():
    print(
        "\nINFRAWISE | GLOBAL ELECTRICITY CARBON INTENSITY ANALYZER"
    )
    print("=" * 72)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    df = pd.read_parquet(INPUT_FILE)

    validate_input_schema(df)

    print(
        "Input records:",
        f"{len(df):,}",
    )

    return df


def prepare_dataset(df):
    validate_input_schema(df)

    result = df.copy()

    for col in [
        "area",
        "iso_3_code",
        "area_type",
        "electricity_source",
    ]:
        result[col] = (
            result[col]
            .astype("string")
            .str.strip()
        )

    result["year"] = pd.to_numeric(
        result["year"],
        errors="coerce",
    )

    result["emissions_mtco2e"] = pd.to_numeric(
        result["emissions_mtco2e"],
        errors="coerce",
    )

    result[INTENSITY_COLUMN] = pd.to_numeric(
        result[INTENSITY_COLUMN],
        errors="coerce",
    )

    # Reject non-finite numerical observations.
    for col in [
        "year",
        "emissions_mtco2e",
        INTENSITY_COLUMN,
    ]:
        result.loc[
            ~np.isfinite(result[col]),
            col,
        ] = np.nan

    # Preserve invalid records for quality reporting.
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
# 3. COUNTRY-LEVEL TOTAL GENERATION RECORDS
# ============================================================

def create_country_carbon_history(df):
    country_data = df[
        df["area_type"] == "Country or economy"
    ].copy()

    country_data = country_data[
        country_data["validation_issue"] == ""
    ].copy()

    country_data["year"] = (
        country_data["year"].astype(int)
    )

    carbon = country_data[
        country_data["electricity_source"]
        == TOTAL_GENERATION_LABEL
    ].copy()

    carbon = carbon[
        [
            "area",
            "iso_3_code",
            "year",
            "emissions_mtco2e",
            INTENSITY_COLUMN,
        ]
    ].copy()

    carbon = carbon.rename(
        columns={
            INTENSITY_COLUMN:
                "emissions_intensity_gco2e_kwh"
        }
    )

    carbon = carbon.sort_values(
        ["area", "year"]
    ).reset_index(drop=True)

    duplicate_keys = int(
        carbon.duplicated(
            subset=["area", "year"]
        ).sum()
    )

    if duplicate_keys:
        raise ValueError(
            "Duplicate country-year records detected: "
            f"{duplicate_keys}"
        )

    if carbon.empty:
        raise ValueError(
            "No valid country-level Total generation records found."
        )

    save_csv(
        carbon,
        "global_country_carbon_history.csv",
    )

    return carbon, duplicate_keys


# ============================================================
# 4. YEAR-ON-YEAR CARBON METRIC CHANGES
# ============================================================

def create_carbon_trends(carbon):
    trends = carbon.copy()

    grouped = trends.groupby(
        "area",
        sort=False,
    )

    trends["emissions_change_mtco2e"] = (
        grouped["emissions_mtco2e"].diff()
    )

    trends["intensity_change_gco2e_kwh"] = (
        grouped[
            "emissions_intensity_gco2e_kwh"
        ].diff()
    )

    trends["emissions_change_pct"] = (
        grouped["emissions_mtco2e"]
        .pct_change(fill_method=None)
        * 100
    )

    trends["intensity_change_pct"] = (
        grouped[
            "emissions_intensity_gco2e_kwh"
        ]
        .pct_change(fill_method=None)
        * 100
    )

    save_csv(
        trends,
        "global_country_carbon_trends.csv",
    )

    return trends


# ============================================================
# 5. LATEST COUNTRY OBSERVATIONS
# ============================================================

def create_latest_country_metrics(carbon):
    latest = (
        carbon.sort_values(
            ["area", "year"]
        )
        .groupby(
            "area",
            as_index=False,
            sort=False,
        )
        .tail(1)
        .sort_values("area")
        .reset_index(drop=True)
    )

    save_csv(
        latest,
        "global_latest_country_carbon_metrics.csv",
    )

    return latest


# ============================================================
# 6. CARBON INTENSITY RANKING
# ============================================================

def create_intensity_ranking(latest):
    ranking = latest.dropna(
        subset=[
            "emissions_intensity_gco2e_kwh"
        ]
    ).copy()

    ranking = ranking.sort_values(
        "emissions_intensity_gco2e_kwh",
        ascending=False,
    )

    ranking["intensity_rank"] = (
        ranking[
            "emissions_intensity_gco2e_kwh"
        ]
        .rank(
            method="min",
            ascending=False,
        )
        .astype(int)
    )

    save_csv(
        ranking,
        "global_carbon_intensity_ranking.csv",
    )

    return ranking


# ============================================================
# 7. TOTAL EMISSIONS RANKING
# ============================================================

def create_emissions_ranking(latest):
    ranking = latest.dropna(
        subset=["emissions_mtco2e"]
    ).copy()

    ranking = ranking.sort_values(
        "emissions_mtco2e",
        ascending=False,
    )

    ranking["emissions_rank"] = (
        ranking["emissions_mtco2e"]
        .rank(
            method="min",
            ascending=False,
        )
        .astype(int)
    )

    save_csv(
        ranking,
        "global_electricity_emissions_ranking.csv",
    )

    return ranking


# ============================================================
# 8. INDIA HISTORICAL CARBON ANALYSIS
# ============================================================

def create_india_carbon_history(carbon):
    india = carbon[
        carbon["area"].str.upper() == INDIA_NAME
    ].copy()

    india = india.sort_values(
        "year"
    ).reset_index(drop=True)

    save_csv(
        india,
        "india_electricity_carbon_history.csv",
    )

    return india


# ============================================================
# 9. INDIA CARBON TRENDS
# ============================================================

def create_india_carbon_trends(india):
    trends = india.copy()

    trends["emissions_change_mtco2e"] = (
        trends["emissions_mtco2e"].diff()
    )

    trends["intensity_change_gco2e_kwh"] = (
        trends[
            "emissions_intensity_gco2e_kwh"
        ].diff()
    )

    trends["emissions_change_pct"] = (
        trends["emissions_mtco2e"]
        .pct_change(fill_method=None)
        * 100
    )

    trends["intensity_change_pct"] = (
        trends[
            "emissions_intensity_gco2e_kwh"
        ]
        .pct_change(fill_method=None)
        * 100
    )

    save_csv(
        trends,
        "india_electricity_carbon_trends.csv",
    )

    return trends


# ============================================================
# 10. GLOBAL YEARLY DESCRIPTIVE STATISTICS
# ============================================================

def create_global_annual_statistics(carbon):
    summary = (
        carbon.groupby("year")
        .agg(
            countries_reporting=("area", "nunique"),
            mean_intensity=(
                "emissions_intensity_gco2e_kwh",
                "mean",
            ),
            median_intensity=(
                "emissions_intensity_gco2e_kwh",
                "median",
            ),
            mean_emissions_mtco2e=(
                "emissions_mtco2e",
                "mean",
            ),
            median_emissions_mtco2e=(
                "emissions_mtco2e",
                "median",
            ),
            intensity_observations=(
                "emissions_intensity_gco2e_kwh",
                "count",
            ),
            emissions_observations=(
                "emissions_mtco2e",
                "count",
            ),
        )
        .reset_index()
    )

    save_csv(
        summary,
        "global_annual_carbon_statistics.csv",
    )

    return summary


# ============================================================
# 11. COUNTRY DATA COVERAGE
# ============================================================

def create_country_coverage(carbon):
    coverage = (
        carbon.groupby("area")
        .agg(
            first_year=("year", "min"),
            last_year=("year", "max"),
            observations=("year", "count"),
            available_emissions=(
                "emissions_mtco2e",
                "count",
            ),
            available_intensity=(
                "emissions_intensity_gco2e_kwh",
                "count",
            ),
        )
        .reset_index()
    )

    save_csv(
        coverage,
        "global_carbon_data_coverage.csv",
    )

    return coverage


# ============================================================
# 12. DATA QUALITY SUMMARY
# ============================================================

def create_quality_report(df, carbon, duplicate_keys):
    quality = {
        "module": MODULE_NAME,
        "module_version": MODULE_VERSION,
        "generated_at": timestamp_utc(),
        "input_records": int(len(df)),
        "total_country_year_records": int(len(carbon)),
        "unique_countries": int(
            carbon["area"].nunique()
        ),
        "duplicate_country_year_keys": int(
            duplicate_keys
        ),
        "invalid_source_records": int(
            (df["validation_issue"] != "").sum()
        ),
        "missing_emissions_values": int(
            carbon["emissions_mtco2e"].isna().sum()
        ),
        "missing_intensity_values": int(
            carbon[
                "emissions_intensity_gco2e_kwh"
            ].isna().sum()
        ),
        "negative_emissions_values": safe_count_negative(
            carbon["emissions_mtco2e"]
        ),
        "negative_intensity_values": safe_count_negative(
            carbon[
                "emissions_intensity_gco2e_kwh"
            ]
        ),
        "first_year": (
            safe_int(carbon["year"].min())
            if not carbon.empty else None
        ),
        "last_year": (
            safe_int(carbon["year"].max())
            if not carbon.empty else None
        ),
        "limitations": [
            "Only Total generation records are used.",
            "Country/economy observations are separated from regional aggregates.",
            "Missing emissions and intensity values are preserved.",
            "Negative values are reported rather than silently changed.",
            "Latest observations can refer to different years across countries.",
            "Annual global statistics are unweighted descriptive country averages.",
        ],
    }

    atomic_write_json(
        quality,
        OUTPUT_DIR / "global_carbon_quality_report.json",
    )

    return quality


# ============================================================
# 13. PROCESSING REPORT
# ============================================================

def create_processing_report(
    carbon,
    india,
    duplicate_keys,
):
    india_years = sorted(
        india["year"].dropna().unique().tolist()
    )

    report = {
        "module": MODULE_NAME,
        "module_version": MODULE_VERSION,
        "status": "SUCCESS",
        "generated_at": timestamp_utc(),
        "source": "Ember global yearly electricity dataset",
        "source_filter": {
            "area_type": "Country or economy",
            "electricity_source": TOTAL_GENERATION_LABEL,
        },
        "records_processed": int(len(carbon)),
        "countries_or_economies": int(
            carbon["area"].nunique()
        ),
        "duplicate_country_year_keys": int(
            duplicate_keys
        ),
        "india": {
            "records": int(len(india)),
            "first_year": (
                int(min(india_years))
                if india_years else None
            ),
            "last_year": (
                int(max(india_years))
                if india_years else None
            ),
        },
        "methodology": [
            "Uses Ember Total generation records only.",
            "Does not sum emissions across individual fuel categories.",
            "Total emissions are measured in MtCO2e.",
            "Emissions intensity is measured in gCO2e/kWh.",
            "Country/economy records are kept separate from regional aggregates.",
            "Latest observations may refer to different years across countries.",
            "Annual global statistics are unweighted descriptive country averages.",
            "Missing values are not replaced with zero.",
            "Percentage changes are undefined when the previous value is zero or missing.",
            "Emissions and intensity rankings are descriptive, not causal assessments.",
        ],
        "output_directory": str(OUTPUT_DIR),
    }

    atomic_write_json(
        report,
        OUTPUT_DIR / "global_carbon_intensity_report.json",
    )

    return report


# ============================================================
# 14. MAIN PIPELINE
# ============================================================

def main():
    original = load_dataset()

    df = prepare_dataset(original)

    carbon, duplicate_keys = (
        create_country_carbon_history(df)
    )

    create_carbon_trends(carbon)

    latest = create_latest_country_metrics(
        carbon
    )

    create_intensity_ranking(latest)

    create_emissions_ranking(latest)

    india = create_india_carbon_history(
        carbon
    )

    create_india_carbon_trends(india)

    create_global_annual_statistics(
        carbon
    )

    create_country_coverage(
        carbon
    )

    quality = create_quality_report(
        df,
        carbon,
        duplicate_keys,
    )

    create_processing_report(
        carbon,
        india,
        duplicate_keys,
    )

    # --------------------------------------------------------
    # TERMINAL SUMMARY
    # --------------------------------------------------------

    india_years = sorted(
        india["year"].dropna().unique().tolist()
    )

    print("\nCARBON ANALYTICS SUMMARY")
    print("=" * 72)

    print(
        "Country-year records:",
        f"{len(carbon):,}",
    )

    print(
        "Countries/economies:",
        carbon["area"].nunique(),
    )

    print(
        "Duplicate keys:",
        duplicate_keys,
    )

    print(
        "India records:",
        len(india),
    )

    if india_years:
        print(
            "India coverage:",
            min(india_years),
            "-",
            max(india_years),
        )

    print(
        "Missing intensity values:",
        quality["missing_intensity_values"],
    )

    print(
        "Missing emissions values:",
        quality["missing_emissions_values"],
    )

    print(
        "\nGLOBAL CARBON INTENSITY ANALYSIS COMPLETED"
    )
    print("=" * 72)


if __name__ == "__main__":
    main()
