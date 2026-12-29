
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA DEMAND & SUPPLY PROCESSOR
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

RAW_FILE = (
    ROOT / "data" / "raw" / "india"
    / "india_power_supply_position.csv"
)

OUTPUT_DIR = (
    ROOT / "data" / "processed" / "india"
    / "demand_supply"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

MODULE_VERSION = "2.0.0"

REQUIRED_COLUMNS = [
    "id",
    "date",
    "region",
    "state_name",
    "state_code",
    "level",
    "energy_requirement",
    "energy_supplied",
    "energy_not_supplied",
    "energy_not_supplied_pct",
    "peak_demand",
    "peak_met",
    "peak_not_met",
    "peak_not_met_pct",
]

TEXT_COLUMNS = [
    "region",
    "state_name",
    "level",
]

NUMERIC_COLUMNS = [
    "id",
    "state_code",
    "energy_requirement",
    "energy_supplied",
    "energy_not_supplied",
    "energy_not_supplied_pct",
    "peak_demand",
    "peak_met",
    "peak_not_met",
    "peak_not_met_pct",
]

ENERGY_COLUMNS = [
    "energy_requirement",
    "energy_supplied",
    "energy_not_supplied",
]

PEAK_COLUMNS = [
    "peak_demand",
    "peak_met",
    "peak_not_met",
]

MEASUREMENT_COLUMNS = (
    ENERGY_COLUMNS + PEAK_COLUMNS
)


# ============================================================
# GENERAL UTILITIES
# ============================================================

def utc_timestamp():
    return datetime.now(timezone.utc).isoformat()


def safe_percentage(numerator, denominator):

    numerator = np.asarray(
        numerator,
        dtype=float,
    )

    denominator = np.asarray(
        denominator,
        dtype=float,
    )

    result = np.full(
        np.broadcast_shapes(
            numerator.shape,
            denominator.shape,
        ),
        np.nan,
        dtype=float,
    )

    np.divide(
        numerator * 100,
        denominator,
        out=result,
        where=(
            np.isfinite(numerator)
            & np.isfinite(denominator)
            & (denominator > 0)
        ),
    )

    return result


def atomic_write_csv(dataframe, output_path):

    output_path = Path(output_path)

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


def atomic_write_parquet(dataframe, output_path):

    output_path = Path(output_path)

    temporary_path = output_path.with_name(
        output_path.stem + ".tmp" + output_path.suffix
    )

    dataframe.to_parquet(
        temporary_path,
        index=False,
    )

    os.replace(
        temporary_path,
        output_path,
    )


def atomic_write_json(data, output_path):

    output_path = Path(output_path)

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


def safe_date(value):

    if pd.isna(value):
        return None

    return pd.Timestamp(value).strftime(
        "%Y-%m-%d"
    )


# ============================================================
# SOURCE VALIDATION
# ============================================================

def validate_source_file():

    if not RAW_FILE.exists():
        raise FileNotFoundError(
            f"Source dataset not found: {RAW_FILE}"
        )

    if RAW_FILE.stat().st_size == 0:
        raise ValueError(
            "Source dataset is empty."
        )


def load_source_data():

    dataframe = pd.read_csv(
        RAW_FILE,
        encoding="utf-8-sig",
        low_memory=False,
    )

    if dataframe.empty:
        raise ValueError(
            "Source CSV contains no records."
        )

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            "Required columns missing from dataset: "
            f"{missing_columns}"
        )

    return dataframe


# ============================================================
# DATA STANDARDISATION
# ============================================================

def standardise_data(dataframe):

    df = dataframe.copy()

    for column in TEXT_COLUMNS:

        df[column] = (
            df[column]
            .astype("string")
            .str.strip()
        )

        df[column] = df[column].replace(
            {
                "": pd.NA,
                "nan": pd.NA,
                "None": pd.NA,
                "NULL": pd.NA,
            }
        )

    df["level"] = (
        df["level"]
        .str.lower()
        .str.strip()
    )

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
    )

    for column in NUMERIC_COLUMNS:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        df[column] = df[column].replace(
            [np.inf, -np.inf],
            np.nan,
        )

    return df


# ============================================================
# DUPLICATE MANAGEMENT
# ============================================================

def remove_exact_duplicates(dataframe):

    duplicate_count = int(
        dataframe.duplicated().sum()
    )

    cleaned = dataframe.drop_duplicates(
        keep="first"
    ).copy()

    return cleaned, duplicate_count


def identify_business_key_duplicates(dataframe):

    key_columns = [
        "date",
        "level",
        "region",
        "state_name",
        "state_code",
    ]

    valid_keys = dataframe.dropna(
        subset=[
            "date",
            "level",
        ]
    )

    duplicate_mask = valid_keys.duplicated(
        subset=key_columns,
        keep=False,
    )

    duplicates = valid_keys.loc[
        duplicate_mask
    ].copy()

    return {
        "business_key_columns": key_columns,
        "duplicate_record_count": int(
            len(duplicates)
        ),
        "duplicate_groups": int(
            duplicates.groupby(
                key_columns,
                dropna=False,
            ).ngroups
        ) if not duplicates.empty else 0,
        "records": duplicates,
    }


# ============================================================
# DATE DIMENSIONS
# ============================================================

def add_date_dimensions(dataframe):

    df = dataframe.copy()

    df["year"] = (
        df["date"].dt.year.astype("Int64")
    )

    df["month"] = (
        df["date"].dt.month.astype("Int64")
    )

    df["year_month"] = (
        df["date"]
        .dt.to_period("M")
        .astype("string")
    )

    return df


# ============================================================
# DATA QUALITY ASSESSMENT
# ============================================================

def build_quality_report(
    dataframe,
    original_count,
    exact_duplicates,
):

    level_counts = (
        dataframe["level"]
        .value_counts(dropna=False)
        .to_dict()
    )

    missing_values = {
        column: int(count)
        for column, count
        in dataframe.isna().sum().items()
    }

    negative_values = {
        column: int(
            (dataframe[column] < 0).sum()
        )
        for column in MEASUREMENT_COLUMNS
    }

    invalid_dates = int(
        dataframe["date"].isna().sum()
    )

    invalid_ids = int(
        dataframe["id"].isna().sum()
    )

    invalid_levels = int(
        dataframe["level"].isna().sum()
    )

    energy_balance_difference = (
        dataframe["energy_requirement"]
        - dataframe["energy_supplied"]
        - dataframe["energy_not_supplied"]
    )

    peak_balance_difference = (
        dataframe["peak_demand"]
        - dataframe["peak_met"]
        - dataframe["peak_not_met"]
    )

    energy_balance_flags = int(
        (
            energy_balance_difference.abs() > 1
        ).fillna(False).sum()
    )

    peak_balance_flags = int(
        (
            peak_balance_difference.abs() > 1
        ).fillna(False).sum()
    )

    date_valid = dataframe["date"].notna()

    date_start = (
        safe_date(dataframe.loc[date_valid, "date"].min())
        if date_valid.any()
        else None
    )

    date_end = (
        safe_date(dataframe.loc[date_valid, "date"].max())
        if date_valid.any()
        else None
    )

    return {
        "dataset": "India Power Supply Position",
        "module": "INFRAWISE India Demand and Supply Processor",
        "module_version": MODULE_VERSION,
        "generated_at": utc_timestamp(),
        "source_file": RAW_FILE.name,
        "original_records": int(original_count),
        "records_after_exact_deduplication": int(
            len(dataframe)
        ),
        "exact_duplicate_rows_removed": int(
            exact_duplicates
        ),
        "date_start": date_start,
        "date_end": date_end,
        "reporting_levels": {
            str(key): int(value)
            for key, value in level_counts.items()
        },
        "missing_values": missing_values,
        "invalid_dates": invalid_dates,
        "invalid_ids": invalid_ids,
        "invalid_reporting_levels": invalid_levels,
        "negative_measurement_counts": negative_values,
        "energy_balance_flags": energy_balance_flags,
        "peak_balance_flags": peak_balance_flags,
        "balance_tolerance": 1,
        "energy_and_peak_metrics_kept_separate": True,
        "missing_values_filled": False,
        "reporting_levels_aggregated_separately": True,
        "unit_conversion_performed": False,
        "business_key_duplicate_audit": (
            identify_business_key_duplicates(dataframe)
        ),
    }


# ============================================================
# SUMMARY AGGREGATION
# ============================================================

def build_summary(data, group_columns):
    """
    Aggregate energy and peak-demand measures separately.

    Reporting levels remain distinct. Percentages are calculated
    from aggregated numerators and denominators rather than
    averaging source percentages.
    """

    if data.empty:
        return pd.DataFrame(
            columns=(
                group_columns
                + ENERGY_COLUMNS
                + PEAK_COLUMNS
                + [
                    "energy_shortage_pct_calculated",
                    "peak_shortage_pct_calculated",
                ]
            )
        )

    result = (
        data.groupby(
            group_columns,
            dropna=False,
            observed=True,
        )[ENERGY_COLUMNS + PEAK_COLUMNS]
        .sum(min_count=1)
        .reset_index()
    )

    result["energy_shortage_pct_calculated"] = (
        safe_percentage(
            result["energy_not_supplied"],
            result["energy_requirement"],
        )
    )

    result["peak_shortage_pct_calculated"] = (
        safe_percentage(
            result["peak_not_met"],
            result["peak_demand"],
        )
    )

    return result


# ============================================================
# REPORTING-LEVEL INTEGRITY
# ============================================================

def build_reporting_level_summaries(data):

    # State and region outputs intentionally retain their
    # original reporting-level labels.

    state_summary = build_summary(
        data,
        [
            "date",
            "year",
            "month",
            "region",
            "state_name",
            "level",
        ],
    )

    region_summary = build_summary(
        data,
        [
            "date",
            "year",
            "month",
            "region",
            "level",
        ],
    )

    level_summary = build_summary(
        data,
        [
            "date",
            "year",
            "month",
            "level",
        ],
    )

    return (
        state_summary,
        region_summary,
        level_summary,
    )


# ============================================================
# PROCESSING AUDIT
# ============================================================

def build_processing_audit(
    dataframe,
    original_count,
    exact_duplicates,
    quality_report,
):

    level_summary = (
        dataframe["level"]
        .value_counts(dropna=False)
        .to_dict()
    )

    return {
        "project": "INFRAWISE",
        "module": "India Demand and Supply Processor",
        "module_version": MODULE_VERSION,
        "generated_at": utc_timestamp(),
        "source": {
            "file": str(RAW_FILE),
            "format": "CSV",
            "encoding": "utf-8-sig",
        },
        "processing": {
            "original_records": int(original_count),
            "records_after_exact_deduplication": int(
                len(dataframe)
            ),
            "exact_duplicates_removed": int(
                exact_duplicates
            ),
            "date_dimensions_added": [
                "year",
                "month",
                "year_month",
            ],
            "numeric_columns_processed": NUMERIC_COLUMNS,
            "text_columns_standardised": TEXT_COLUMNS,
        },
        "reporting_level_counts": {
            str(key): int(value)
            for key, value in level_summary.items()
        },
        "quality_summary": {
            "invalid_dates": quality_report["invalid_dates"],
            "negative_measurements": (
                quality_report["negative_measurement_counts"]
            ),
            "energy_balance_flags": (
                quality_report["energy_balance_flags"]
            ),
            "peak_balance_flags": (
                quality_report["peak_balance_flags"]
            ),
        },
        "integrity_controls": {
            "energy_metrics_separate_from_peak_metrics": True,
            "reporting_levels_preserved": True,
            "missing_values_imputed": False,
            "unit_conversion_performed": False,
            "weighted_shortage_percentages": True,
            "exact_duplicates_removed": True,
            "business_key_duplicates_deleted": False,
        },
        "limitations": [
            "Source units have not been independently verified.",
            "Business-key duplicates are flagged but not automatically removed.",
            "Balance checks use a tolerance of one source unit.",
            "Different reporting levels are not combined into national totals.",
            "No missing observations are imputed.",
        ],
    }


# ============================================================
# MAIN PROCESSING PIPELINE
# ============================================================

def main():

    print(
        "\nINFRAWISE | INDIA DEMAND & SUPPLY PROCESSOR"
    )

    print("=" * 65)

    validate_source_file()

    print("\nLoading source dataset...")

    raw = load_source_data()

    original_count = len(raw)

    print(
        f"Original records: {original_count:,}"
    )

    print("\nStandardising source fields...")

    df = standardise_data(raw)

    print("\nRemoving exact duplicate rows...")

    df, exact_duplicates = remove_exact_duplicates(
        df
    )

    print(
        f"Exact duplicates removed: {exact_duplicates:,}"
    )

    print("\nAdding date dimensions...")

    df = add_date_dimensions(df)

    print("\nBuilding data quality report...")

    quality_report = build_quality_report(
        df,
        original_count,
        exact_duplicates,
    )

    print("\nBuilding reporting-level summaries...")

    (
        state_summary,
        region_summary,
        level_summary,
    ) = build_reporting_level_summaries(df)

    # --------------------------------------------------------
    # EXPORT CLEANED DATA
    # --------------------------------------------------------

    print("\nExporting cleaned datasets...")

    clean_csv = (
        OUTPUT_DIR / "india_demand_supply_cleaned.csv"
    )

    clean_parquet = (
        OUTPUT_DIR / "india_demand_supply_cleaned.parquet"
    )

    atomic_write_csv(
        df,
        clean_csv,
    )

    atomic_write_parquet(
        df,
        clean_parquet,
    )

    # --------------------------------------------------------
    # EXPORT AGGREGATIONS
    # --------------------------------------------------------

    atomic_write_csv(
        state_summary,
        OUTPUT_DIR / "monthly_state_demand_supply.csv",
    )

    atomic_write_csv(
        region_summary,
        OUTPUT_DIR / "monthly_region_demand_supply.csv",
    )

    atomic_write_csv(
        level_summary,
        OUTPUT_DIR / "monthly_reporting_level_summary.csv",
    )

    # --------------------------------------------------------
    # EXPORT QUALITY REPORT
    # --------------------------------------------------------

    # The business-key duplicate dataframe is kept out of the
    # JSON report; only its numerical audit summary is included.

    business_key_audit = (
        quality_report.pop(
            "business_key_duplicate_audit"
        )
    )

    quality_report[
        "business_key_duplicate_audit"
    ] = {
        "business_key_columns": (
            business_key_audit["business_key_columns"]
        ),
        "duplicate_record_count": (
            business_key_audit["duplicate_record_count"]
        ),
        "duplicate_groups": (
            business_key_audit["duplicate_groups"]
        ),
        "automatic_removal_performed": False,
    }

    atomic_write_json(
        quality_report,
        OUTPUT_DIR / "demand_supply_quality_report.json",
    )

    # --------------------------------------------------------
    # EXPORT PROCESSING AUDIT
    # --------------------------------------------------------

    processing_audit = build_processing_audit(
        df,
        original_count,
        exact_duplicates,
        quality_report,
    )

    atomic_write_json(
        processing_audit,
        OUTPUT_DIR / "demand_supply_processing_audit.json",
    )

    # --------------------------------------------------------
    # TERMINAL SUMMARY
    # --------------------------------------------------------

    print("\nPROCESSING COMPLETED")
    print("=" * 65)

    print(
        f"Records processed: {len(df):,}"
    )

    print(
        f"Exact duplicates removed: {exact_duplicates:,}"
    )

    print(
        f"Date range: {quality_report['date_start']} "
        f"to {quality_report['date_end']}"
    )

    print("\nREPORTING LEVELS:")

    for level, count in (
        quality_report["reporting_levels"].items()
    ):
        print(
            f"  {level}: {count:,}"
        )

    print("\nDATA QUALITY:")

    print(
        f"Invalid dates: {quality_report['invalid_dates']}"
    )

    print(
        f"Energy balance flags: "
        f"{quality_report['energy_balance_flags']}"
    )

    print(
        f"Peak balance flags: "
        f"{quality_report['peak_balance_flags']}"
    )

    print(
        f"Business-key duplicate records: "
        f"{quality_report['business_key_duplicate_audit']['duplicate_record_count']}"
    )

    print("\nOUTPUT FILES:")

    output_files = [
        clean_csv,
        clean_parquet,
        OUTPUT_DIR / "monthly_state_demand_supply.csv",
        OUTPUT_DIR / "monthly_region_demand_supply.csv",
        OUTPUT_DIR / "monthly_reporting_level_summary.csv",
        OUTPUT_DIR / "demand_supply_quality_report.json",
        OUTPUT_DIR / "demand_supply_processing_audit.json",
    ]

    for path in output_files:
        print(
            f"  {path.name}"
        )

    print("\nIMPORTANT CONTROLS:")
    print("- Missing values have been preserved.")
    print("- Energy and peak-demand metrics remain separate.")
    print("- Reporting levels are not mixed.")
    print("- Business-key duplicates are flagged, not silently removed.")
    print("- Source units have not been assumed.")
    print("- Shortage percentages are calculated from aggregated totals.")

    print(
        "\nINFRAWISE DEMAND-AND-SUPPLY PROCESSING FINISHED."
    )


if __name__ == "__main__":
    main()
