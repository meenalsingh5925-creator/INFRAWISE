
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA DEMAND-SUPPLY RISK ENGINE
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR / "data" / "processed" / "india"
    / "demand_supply" / "india_demand_supply_cleaned.csv"
)

OUTPUT_DIR = (
    BASE_DIR / "data" / "processed" / "india"
    / "risk_engine"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

MODULE_VERSION = "2.0.0"

# Provisional research weights, not calibrated parameters.
ENERGY_SHORTAGE_WEIGHT = 0.60
PEAK_SHORTAGE_WEIGHT = 0.40

# Provisional thresholds, not official regulatory standards.
RISK_THRESHOLDS = {
    "LOW": 0.10,
    "MODERATE": 0.50,
    "HIGH": 1.50,
}

BALANCE_TOLERANCE = 0.01

REQUIRED_COLUMNS = [
    "date",
    "level",
    "region",
    "state_name",
    "energy_requirement",
    "energy_supplied",
    "energy_not_supplied",
    "peak_demand",
    "peak_met",
    "peak_not_met",
]

NUMERIC_COLUMNS = [
    "energy_requirement",
    "energy_supplied",
    "energy_not_supplied",
    "peak_demand",
    "peak_met",
    "peak_not_met",
]


# ============================================================
# GENERAL UTILITIES
# ============================================================

def utc_timestamp():
    return datetime.now(timezone.utc).isoformat()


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


def safe_ratio(numerator, denominator):

    numerator = pd.Series(
        numerator,
        dtype="float64",
    )

    denominator = pd.Series(
        denominator,
        dtype="float64",
    )

    numerator = numerator.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    denominator = denominator.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    result = (
        numerator.div(denominator)
        .where(denominator > 0)
        * 100
    )

    return result


def safe_float(value):

    if pd.isna(value):
        return None

    value = float(value)

    return value if np.isfinite(value) else None


def safe_integer(value):
    return int(value)


# ============================================================
# RISK CLASSIFICATION
# ============================================================

def classify_risk(shortage_pct):

    if pd.isna(shortage_pct):
        return "INSUFFICIENT DATA"

    if shortage_pct < 0:
        return "DATA REVIEW REQUIRED"

    if shortage_pct <= RISK_THRESHOLDS["LOW"]:
        return "LOW"

    if shortage_pct <= RISK_THRESHOLDS["MODERATE"]:
        return "MODERATE"

    if shortage_pct <= RISK_THRESHOLDS["HIGH"]:
        return "HIGH"

    return "CRITICAL"


def relative_percentile(series):

    values = pd.to_numeric(
        series,
        errors="coerce",
    )

    values = values.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    valid = values.notna()

    result = pd.Series(
        np.nan,
        index=values.index,
        dtype=float,
    )

    if valid.sum() > 1:

        result.loc[valid] = (
            values.loc[valid]
            .rank(
                pct=True,
                method="average",
            )
            * 100
        )

    elif valid.sum() == 1:

        result.loc[valid] = 50.0

    return result


# ============================================================
# INPUT VALIDATION
# ============================================================

def load_input_data():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input dataset not found: {INPUT_FILE}"
        )

    if INPUT_FILE.stat().st_size == 0:
        raise ValueError(
            "Input dataset is empty."
        )

    dataframe = pd.read_csv(
        INPUT_FILE,
        low_memory=False,
    )

    if dataframe.empty:
        raise ValueError(
            "Input dataset contains no records."
        )

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in dataframe.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    return dataframe


# ============================================================
# DATA PREPARATION
# ============================================================

def prepare_data(dataframe):

    df = dataframe.copy()

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
    )

    df["level_normalized"] = (
        df["level"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    df["state_normalized"] = (
        df["state_name"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    df["region_normalized"] = (
        df["region"]
        .astype("string")
        .str.strip()
        .str.upper()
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

    invalid_dates = int(
        df["date"].isna().sum()
    )

    df = df.dropna(
        subset=["date"]
    ).copy()

    if df.empty:
        raise ValueError(
            "No valid dates remain in the input dataset."
        )

    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month

    return df, invalid_dates


# ============================================================
# DATA QUALITY FLAGS
# ============================================================

def create_quality_flags(df):

    result = df.copy()

    result["negative_energy_shortage_flag"] = (
        result["energy_not_supplied"] < 0
    ).fillna(False)

    result["negative_peak_shortage_flag"] = (
        result["peak_not_met"] < 0
    ).fillna(False)

    energy_complete = result[
        [
            "energy_requirement",
            "energy_supplied",
            "energy_not_supplied",
        ]
    ].notna().all(axis=1)

    energy_difference = (
        result["energy_requirement"]
        - result["energy_supplied"]
        - result["energy_not_supplied"]
    )

    result["energy_balance_flag"] = (
        energy_complete
        & energy_difference.abs().gt(
            BALANCE_TOLERANCE
        )
    )

    peak_complete = result[
        [
            "peak_demand",
            "peak_met",
            "peak_not_met",
        ]
    ].notna().all(axis=1)

    peak_difference = (
        result["peak_demand"]
        - result["peak_met"]
        - result["peak_not_met"]
    )

    result["peak_balance_flag"] = (
        peak_complete
        & peak_difference.abs().gt(
            BALANCE_TOLERANCE
        )
    )

    # Negative peak shortage observations are preserved in the
    # original data but excluded from peak risk calculations.

    result["valid_peak_shortage"] = (
        result["peak_not_met"].where(
            result["peak_not_met"] >= 0
        )
    )

    result["energy_shortage_pct"] = safe_ratio(
        result["energy_not_supplied"],
        result["energy_requirement"],
    )

    result["peak_shortage_pct"] = safe_ratio(
        result["valid_peak_shortage"],
        result["peak_demand"],
    )

    return result


# ============================================================
# NATIONAL MONTHLY RISK
# ============================================================

def create_national_risk(df):

    national = df[
        df["level_normalized"] == "ALL INDIA"
    ].copy()

    national = national.sort_values(
        "date"
    ).reset_index(drop=True)

    if national.empty:
        raise ValueError(
            "No All India records found."
        )

    if national["date"].duplicated().any():
        raise ValueError(
            "Duplicate All India monthly records found."
        )

    national["risk_class"] = (
        national["energy_shortage_pct"]
        .apply(classify_risk)
    )

    national["energy_shortage_change"] = (
        national["energy_shortage_pct"].diff()
    )

    national["energy_shortage_yoy_change"] = (
        national["energy_shortage_pct"].diff(12)
    )

    national["peak_shortage_change"] = (
        national["peak_shortage_pct"].diff()
    )

    return national


# ============================================================
# GEOGRAPHICAL RISK AGGREGATION
# ============================================================

def calculate_geographical_risk(
    source,
    group_column,
    output_name,
):

    source = source.dropna(
        subset=[group_column]
    ).copy()

    rows = []

    for location, group in source.groupby(
        group_column,
        dropna=True,
        sort=True,
    ):

        valid_energy = group[
            group["energy_requirement"].gt(0)
            & group["energy_not_supplied"].notna()
        ]

        energy_requirement = (
            valid_energy["energy_requirement"]
            .sum(min_count=1)
        )

        energy_not_supplied = (
            valid_energy["energy_not_supplied"]
            .sum(min_count=1)
        )

        energy_shortage_pct = (
            safe_float(
                energy_not_supplied
                / energy_requirement
                * 100
            )
            if (
                pd.notna(energy_requirement)
                and energy_requirement > 0
                and pd.notna(energy_not_supplied)
            )
            else np.nan
        )

        valid_peak = group[
            group["peak_demand"].gt(0)
            & group["valid_peak_shortage"].notna()
        ]

        peak_demand_total = (
            valid_peak["peak_demand"]
            .sum(min_count=1)
        )

        peak_shortage_total = (
            valid_peak["valid_peak_shortage"]
            .sum(min_count=1)
        )

        peak_shortage_pct = (
            safe_float(
                peak_shortage_total
                / peak_demand_total
                * 100
            )
            if (
                pd.notna(peak_demand_total)
                and peak_demand_total > 0
                and pd.notna(peak_shortage_total)
            )
            else np.nan
        )

        rows.append({
            group_column: location,
            "observations": int(len(group)),
            "energy_observations": int(len(valid_energy)),
            "peak_observations": int(len(valid_peak)),
            "energy_requirement": safe_float(
                energy_requirement
            ),
            "energy_not_supplied": safe_float(
                energy_not_supplied
            ),
            "energy_shortage_pct": energy_shortage_pct,
            "peak_demand": safe_float(
                peak_demand_total
            ),
            "peak_not_met": safe_float(
                peak_shortage_total
            ),
            "average_monthly_peak_shortage_pct": (
                peak_shortage_pct
            ),
            "negative_peak_records_excluded": int(
                group["negative_peak_shortage_flag"].sum()
            ),
            "energy_balance_flags": int(
                group["energy_balance_flag"].sum()
            ),
            "peak_balance_flags": int(
                group["peak_balance_flag"].sum()
            ),
        })

    result = pd.DataFrame(rows)

    if result.empty:
        atomic_write_csv(
            result,
            OUTPUT_DIR / output_name,
        )
        return result

    # Relative percentiles are computed separately for the
    # observed energy and peak dimensions.

    result["energy_risk_percentile"] = (
        relative_percentile(
            result["energy_shortage_pct"]
        )
    )

    result["peak_risk_percentile"] = (
        relative_percentile(
            result["average_monthly_peak_shortage_pct"]
        )
    )

    # Do not manufacture a score when either risk dimension
    # is unavailable.

    both_dimensions_available = (
        result["energy_risk_percentile"].notna()
        & result["peak_risk_percentile"].notna()
    )

    result["risk_score"] = np.nan

    result.loc[
        both_dimensions_available,
        "risk_score",
    ] = (
        result.loc[
            both_dimensions_available,
            "energy_risk_percentile",
        ] * ENERGY_SHORTAGE_WEIGHT
        +
        result.loc[
            both_dimensions_available,
            "peak_risk_percentile",
        ] * PEAK_SHORTAGE_WEIGHT
    )

    result["risk_class"] = (
        result["energy_shortage_pct"]
        .apply(classify_risk)
    )

    result["risk_priority"] = (
        result["risk_score"]
        .rank(
            ascending=False,
            method="min",
        )
    )

    result["risk_interpretation"] = np.select(
        [
            result["risk_score"].ge(80),
            result["risk_score"].ge(60),
            result["risk_score"].ge(40),
            result["risk_score"].notna(),
        ],
        [
            "RELATIVELY HIGHER PRIORITY",
            "ELEVATED RELATIVE PRIORITY",
            "MODERATE RELATIVE PRIORITY",
            "RELATIVELY LOWER PRIORITY",
        ],
        default="INSUFFICIENT DATA",
    )

    result = result.sort_values(
        "risk_score",
        ascending=False,
        na_position="last",
    ).reset_index(drop=True)

    atomic_write_csv(
        result,
        OUTPUT_DIR / output_name,
    )

    return result


# ============================================================
# ANNUAL NATIONAL RISK
# ============================================================

def create_annual_risk(national):

    annual = (
        national.groupby(
            "year",
            as_index=False,
        )
        .agg(
            months_reported=("date", "count"),
            energy_requirement=(
                "energy_requirement",
                lambda values: values.sum(min_count=1),
            ),
            energy_not_supplied=(
                "energy_not_supplied",
                lambda values: values.sum(min_count=1),
            ),
            peak_demand=(
                "peak_demand",
                lambda values: values.sum(min_count=1),
            ),
            peak_not_met=(
                "valid_peak_shortage",
                lambda values: values.sum(min_count=1),
            ),
        )
    )

    annual = annual.sort_values(
        "year"
    ).reset_index(drop=True)

    annual["energy_shortage_pct"] = safe_ratio(
        annual["energy_not_supplied"],
        annual["energy_requirement"],
    )

    annual["peak_shortage_pct"] = safe_ratio(
        annual["peak_not_met"],
        annual["peak_demand"],
    )

    annual["risk_class"] = (
        annual["energy_shortage_pct"]
        .apply(classify_risk)
    )

    annual["coverage_status"] = np.where(
        annual["months_reported"] == 12,
        "FULL YEAR",
        "PARTIAL YEAR",
    )

    return annual


# ============================================================
# MONTHLY RISK PRIORITY REGISTER
# ============================================================

def create_monthly_priority(national):

    monthly = national[
        [
            "date",
            "energy_shortage_pct",
            "peak_shortage_pct",
            "risk_class",
            "energy_shortage_change",
            "energy_shortage_yoy_change",
            "peak_shortage_change",
        ]
    ].copy()

    monthly["risk_note"] = np.select(
        [
            monthly["energy_shortage_pct"].gt(1.5),
            monthly["energy_shortage_pct"].gt(0.5),
            monthly["energy_shortage_pct"].ge(0),
        ],
        [
            "HIGH REPORTED ENERGY SHORTAGE",
            "ELEVATED REPORTED ENERGY SHORTAGE",
            "LOWER REPORTED ENERGY SHORTAGE",
        ],
        default="INSUFFICIENT DATA",
    )

    return monthly


# ============================================================
# QUALITY REGISTER
# ============================================================

def create_quality_register(df):

    flags = [
        "negative_energy_shortage_flag",
        "negative_peak_shortage_flag",
        "energy_balance_flag",
        "peak_balance_flag",
    ]

    flagged = df[
        df[flags].any(axis=1)
    ].copy()

    return flagged


# ============================================================
# RISK ENGINE REPORT
# ============================================================

def build_report(
    df,
    national,
    state_risk,
    region_risk,
    annual,
    flagged,
    invalid_dates,
):

    valid_national = national[
        national["energy_shortage_pct"].notna()
    ]

    worst_month = (
        valid_national.loc[
            valid_national["energy_shortage_pct"].idxmax()
        ]
        if not valid_national.empty
        else None
    )

    highest_state = (
        state_risk.iloc[0]["state_normalized"]
        if not state_risk.empty
        else None
    )

    highest_region = (
        region_risk.iloc[0]["region_normalized"]
        if not region_risk.empty
        else None
    )

    return {
        "project": "INFRAWISE",
        "module": "India Demand-Supply Risk Engine",
        "module_version": MODULE_VERSION,
        "generated_at": utc_timestamp(),
        "source_file": str(INPUT_FILE),
        "source_records": int(len(df)),
        "invalid_dates_removed": int(invalid_dates),
        "national_monthly_records": int(len(national)),
        "date_start": str(
            national["date"].min().date()
        ),
        "date_end": str(
            national["date"].max().date()
        ),
        "states_analyzed": int(
            state_risk["state_normalized"].nunique()
        ) if not state_risk.empty else 0,
        "regions_analyzed": int(
            region_risk["region_normalized"].nunique()
        ) if not region_risk.empty else 0,
        "annual_records": int(len(annual)),
        "highest_relative_state_priority": (
            str(highest_state)
            if highest_state is not None
            else None
        ),
        "highest_relative_region_priority": (
            str(highest_region)
            if highest_region is not None
            else None
        ),
        "highest_national_shortage_month": (
            {
                "date": str(
                    worst_month["date"].date()
                ),
                "energy_shortage_pct": safe_float(
                    worst_month["energy_shortage_pct"]
                ),
            }
            if worst_month is not None
            else None
        ),
        "risk_model": {
            "method": "Relative percentile composite",
            "energy_shortage_weight": ENERGY_SHORTAGE_WEIGHT,
            "peak_shortage_weight": PEAK_SHORTAGE_WEIGHT,
            "score_range": "0 to 100",
            "calibrated_probability": False,
            "official_regulatory_model": False,
            "classification_basis": (
                "Provisional energy shortage thresholds"
            ),
            "score_requires_both_dimensions": True,
            "geographical_comparison_scope": (
                "Within the observed state or regional sample"
            ),
        },
        "thresholds": RISK_THRESHOLDS,
        "data_quality": {
            "flagged_records": int(len(flagged)),
            "negative_energy_shortage_records": int(
                df["negative_energy_shortage_flag"].sum()
            ),
            "negative_peak_shortage_records": int(
                df["negative_peak_shortage_flag"].sum()
            ),
            "energy_balance_flags": int(
                df["energy_balance_flag"].sum()
            ),
            "peak_balance_flags": int(
                df["peak_balance_flag"].sum()
            ),
            "balance_tolerance": BALANCE_TOLERANCE,
            "original_source_values_modified": False,
        },
        "limitations": [
            "Risk scores are relative to the observed state or regional sample.",
            "Scores are not blackout probabilities.",
            "Weights are provisional and not empirically calibrated.",
            "Units have not been independently verified.",
            "Monthly data cannot establish real-time grid risk.",
            "Customer-level interruption data is unavailable.",
            "Partial-year coverage can affect annual comparisons.",
            "Negative peak-not-met records are excluded from peak risk calculations.",
            "The composite score is unavailable when either risk dimension is missing.",
        ],
        "outputs": [
            "india_national_monthly_risk.csv",
            "india_state_risk_ranking.csv",
            "india_regional_risk_ranking.csv",
            "india_annual_risk_summary.csv",
            "india_monthly_risk_priority.csv",
            "india_risk_data_quality_register.csv",
            "india_demand_supply_risk_report.json",
        ],
    }


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():

    print(
        "\nINFRAWISE | INDIA DEMAND-SUPPLY RISK ENGINE"
    )

    print("=" * 70)

    print("\nLoading data...")

    raw = load_input_data()

    print(
        f"Source records: {len(raw):,}"
    )

    print("\nPreparing data...")

    df, invalid_dates = prepare_data(raw)

    print("\nCalculating quality flags...")

    df = create_quality_flags(df)

    print("\nCalculating national monthly risk...")

    national = create_national_risk(df)

    atomic_write_csv(
        national,
        OUTPUT_DIR / "india_national_monthly_risk.csv",
    )

    print("\nCalculating state risk...")

    state_data = df[
        df["level_normalized"] == "STATE"
    ].copy()

    state_risk = calculate_geographical_risk(
        state_data,
        "state_normalized",
        "india_state_risk_ranking.csv",
    )

    print("\nCalculating regional risk...")

    region_data = df[
        df["level_normalized"] == "REGION"
    ].copy()

    region_risk = calculate_geographical_risk(
        region_data,
        "region_normalized",
        "india_regional_risk_ranking.csv",
    )

    print("\nCalculating annual risk...")

    annual = create_annual_risk(
        national
    )

    atomic_write_csv(
        annual,
        OUTPUT_DIR / "india_annual_risk_summary.csv",
    )

    print("\nCreating monthly risk priority register...")

    monthly_priority = create_monthly_priority(
        national
    )

    atomic_write_csv(
        monthly_priority,
        OUTPUT_DIR / "india_monthly_risk_priority.csv",
    )

    print("\nCreating data quality register...")

    flagged = create_quality_register(
        df
    )

    atomic_write_csv(
        flagged,
        OUTPUT_DIR / "india_risk_data_quality_register.csv",
    )

    print("\nGenerating risk report...")

    report = build_report(
        df,
        national,
        state_risk,
        region_risk,
        annual,
        flagged,
        invalid_dates,
    )

    atomic_write_json(
        report,
        OUTPUT_DIR / "india_demand_supply_risk_report.json",
    )

    # --------------------------------------------------------
    # TERMINAL SUMMARY
    # --------------------------------------------------------

    print("\nNATIONAL RISK — LAST 12 OBSERVATIONS")

    print(
        national[
            [
                "date",
                "energy_shortage_pct",
                "peak_shortage_pct",
                "risk_class",
            ]
        ].tail(12).round(3).to_string(index=False)
    )

    print("\nTOP 10 STATE RISK PRIORITIES")

    if not state_risk.empty:

        print(
            state_risk[
                [
                    "state_normalized",
                    "energy_shortage_pct",
                    "average_monthly_peak_shortage_pct",
                    "risk_score",
                    "risk_class",
                ]
            ].head(10).round(3).to_string(index=False)
        )

    else:
        print("No state risk records available.")

    print("\nREGIONAL RISK")

    if not region_risk.empty:

        print(
            region_risk[
                [
                    "region_normalized",
                    "energy_shortage_pct",
                    "risk_score",
                    "risk_class",
                ]
            ].round(3).to_string(index=False)
        )

    else:
        print("No regional risk records available.")

    print(
        f"\nFlagged data records: {len(flagged):,}"
    )

    print(
        f"Invalid dates removed: {invalid_dates:,}"
    )

    print("\nOUTPUT DIRECTORY:")
    print(OUTPUT_DIR)

    print(
        "\nINDIA DEMAND-SUPPLY RISK ENGINE COMPLETED."
    )


if __name__ == "__main__":
    main()
