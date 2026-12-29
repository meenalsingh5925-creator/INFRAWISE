
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA RELIABILITY ANALYTICS V2
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
    / "demand_supply"
    / "india_demand_supply_cleaned.csv"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
    / "reliability_analytics"
)

MODULE_VERSION = "2.0.0"

OUTPUT_FILES = [
    "india_national_reliability_monthly.csv",
    "india_annual_reliability_summary.csv",
    "india_state_reliability_summary.csv",
    "india_regional_reliability_summary.csv",
    "india_monthly_reliability_trends.csv",
    "india_seasonal_reliability_summary.csv",
    "india_reliability_anomaly_register.csv",
    "india_reliability_analytics_report.json",
]


# ============================================================
# EXPORT UTILITIES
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
# SAFE NUMERIC UTILITIES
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


def safe_pct(numerator, denominator):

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


def safe_float(value):

    if pd.isna(value):
        return None

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


def safe_int(value):

    if pd.isna(value):
        return None

    return int(value)


# ============================================================
# RELIABILITY CLASSIFICATION
# ============================================================

def classify_reliability(shortage_pct):

    if pd.isna(shortage_pct):
        return "INSUFFICIENT DATA"

    if shortage_pct < 0:
        return "DATA REVIEW REQUIRED"

    if shortage_pct <= 0.10:
        return "VERY HIGH"

    if shortage_pct <= 0.50:
        return "HIGH"

    if shortage_pct <= 1.50:
        return "MODERATE"

    if shortage_pct <= 3.00:
        return "LOW"

    return "VERY LOW"


# ============================================================
# DATA PREPARATION
# ============================================================

def load_and_prepare_data():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Dataset not found: {INPUT_FILE}"
        )

    df = pd.read_csv(
        INPUT_FILE,
        low_memory=False,
    )

    if df.empty:

        raise ValueError(
            "Input dataset is empty."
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

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
    )

    invalid_date_count = int(
        df["date"].isna().sum()
    )

    df = df.dropna(
        subset=["date"]
    ).copy()

    if df.empty:

        raise ValueError(
            "No records contain valid dates."
        )

    text_columns = [
        "level",
        "region",
        "state_name",
    ]

    for column in text_columns:

        df[column] = (
            df[column]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    numeric_columns = [
        "energy_requirement",
        "energy_supplied",
        "energy_not_supplied",
        "peak_demand",
        "peak_met",
        "peak_not_met",
    ]

    numeric_conversion_audit = {}

    for column in numeric_columns:

        original_non_null = int(
            df[column].notna().sum()
        )

        df[column] = safe_numeric(
            df[column]
        )

        numeric_conversion_audit[column] = {
            "source_non_null_values": original_non_null,
            "valid_numeric_values": int(
                df[column].notna().sum()
            ),
            "invalid_or_non_finite_values": int(
                original_non_null
                - df[column].notna().sum()
            ),
        }

    df["year"] = df["date"].dt.year

    df["month"] = df["date"].dt.month

    df["year_month"] = (
        df["date"].dt.to_period("M").astype(str)
    )

    df["level_normalized"] = (
        df["level"]
        .astype("string")
        .str.strip()
        .str.lower()
    )

    audit = {
        "input_records": original_count,
        "valid_date_records": len(df),
        "invalid_date_records": invalid_date_count,
        "numeric_conversion": numeric_conversion_audit,
    }

    return df, audit


# ============================================================
# AGGREGATION UTILITIES
# ============================================================

def aggregate_energy(grouped):

    return grouped.agg(
        observations=("date", "count"),
        energy_requirement=(
            "energy_requirement",
            lambda values: values.sum(min_count=1),
        ),
        energy_supplied=(
            "energy_supplied",
            lambda values: values.sum(min_count=1),
        ),
        energy_not_supplied=(
            "energy_not_supplied",
            lambda values: values.sum(min_count=1),
        ),
    )


def add_energy_reliability_columns(dataframe):

    dataframe["energy_shortage_pct"] = safe_pct(
        dataframe["energy_not_supplied"],
        dataframe["energy_requirement"],
    )

    dataframe["energy_supply_coverage_pct"] = safe_pct(
        dataframe["energy_supplied"],
        dataframe["energy_requirement"],
    )

    dataframe["reliability_class"] = (
        dataframe["energy_shortage_pct"]
        .apply(classify_reliability)
    )

    return dataframe


def add_peak_ratio_columns(dataframe):

    dataframe["peak_unmet_pct"] = safe_pct(
        dataframe["peak_not_met"],
        dataframe["peak_demand"],
    )

    return dataframe


# ============================================================
# NATIONAL RELIABILITY
# ============================================================

def build_national_reliability(df):

    national = df[
        df["level_normalized"] == "all india"
    ].copy()

    national = national.sort_values(
        "date"
    ).reset_index(drop=True)

    if national.empty:

        raise ValueError(
            "No All India records found."
        )

    if national["date"].duplicated().any():

        duplicates = national.loc[
            national["date"].duplicated(keep=False),
            "date",
        ].astype(str).tolist()

        raise ValueError(
            "Duplicate All India monthly records found: "
            f"{duplicates[:10]}"
        )

    national["energy_shortage_pct"] = safe_pct(
        national["energy_not_supplied"],
        national["energy_requirement"],
    )

    national["peak_unmet_pct"] = safe_pct(
        national["peak_not_met"],
        national["peak_demand"],
    )

    national["energy_supply_coverage_pct"] = safe_pct(
        national["energy_supplied"],
        national["energy_requirement"],
    )

    national["reliability_class"] = (
        national["energy_shortage_pct"]
        .apply(classify_reliability)
    )

    return national


# ============================================================
# ANNUAL RELIABILITY
# ============================================================

def build_annual_reliability(national):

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
            energy_supplied=(
                "energy_supplied",
                lambda values: values.sum(min_count=1),
            ),
            energy_not_supplied=(
                "energy_not_supplied",
                lambda values: values.sum(min_count=1),
            ),
            maximum_peak_demand=(
                "peak_demand",
                "max",
            ),
            maximum_peak_not_met=(
                "peak_not_met",
                "max",
            ),
        )
    )

    annual["energy_shortage_pct"] = safe_pct(
        annual["energy_not_supplied"],
        annual["energy_requirement"],
    )

    annual["reliability_class"] = (
        annual["energy_shortage_pct"]
        .apply(classify_reliability)
    )

    annual["year_coverage"] = np.where(
        annual["months_reported"] == 12,
        "FULL YEAR",
        "PARTIAL YEAR",
    )

    annual["peak_ratio_method"] = (
        "Ratio of annual maximum reported values; "
        "not a time-weighted reliability measure."
    )

    annual["peak_unmet_pct"] = safe_pct(
        annual["maximum_peak_not_met"],
        annual["maximum_peak_demand"],
    )

    return annual.sort_values(
        "year"
    ).reset_index(drop=True)


# ============================================================
# STATE RELIABILITY
# ============================================================

def build_state_reliability(df):

    state = df[
        df["level_normalized"] == "state"
    ].copy()

    state = state.dropna(
        subset=["state_name"]
    )

    if state.empty:

        return pd.DataFrame(
            columns=[
                "state_name",
                "observations",
                "energy_requirement",
                "energy_supplied",
                "energy_not_supplied",
                "peak_demand",
                "peak_not_met",
                "energy_shortage_pct",
                "peak_unmet_pct",
                "reliability_class",
            ]
        )

    state_summary = (
        state.groupby(
            "state_name",
            as_index=False,
        )
        .agg(
            observations=("date", "count"),
            energy_requirement=(
                "energy_requirement",
                lambda values: values.sum(min_count=1),
            ),
            energy_supplied=(
                "energy_supplied",
                lambda values: values.sum(min_count=1),
            ),
            energy_not_supplied=(
                "energy_not_supplied",
                lambda values: values.sum(min_count=1),
            ),
            peak_demand=(
                "peak_demand",
                "max",
            ),
            peak_not_met=(
                "peak_not_met",
                "max",
            ),
        )
    )

    state_summary = add_energy_reliability_columns(
        state_summary
    )

    state_summary = add_peak_ratio_columns(
        state_summary
    )

    state_summary["peak_ratio_method"] = (
        "Ratio of separately aggregated maximum values; "
        "not necessarily coincident in time."
    )

    return state_summary.sort_values(
        "energy_shortage_pct",
        ascending=False,
        na_position="last",
    ).reset_index(drop=True)


# ============================================================
# REGIONAL RELIABILITY
# ============================================================

def build_regional_reliability(df):

    region = df[
        df["level_normalized"] == "region"
    ].copy()

    region = region.dropna(
        subset=["region"]
    )

    if region.empty:

        return pd.DataFrame(
            columns=[
                "region",
                "observations",
                "energy_requirement",
                "energy_supplied",
                "energy_not_supplied",
                "peak_demand",
                "peak_not_met",
                "energy_shortage_pct",
                "reliability_class",
            ]
        )

    region_summary = (
        region.groupby(
            "region",
            as_index=False,
        )
        .agg(
            observations=("date", "count"),
            energy_requirement=(
                "energy_requirement",
                lambda values: values.sum(min_count=1),
            ),
            energy_supplied=(
                "energy_supplied",
                lambda values: values.sum(min_count=1),
            ),
            energy_not_supplied=(
                "energy_not_supplied",
                lambda values: values.sum(min_count=1),
            ),
            peak_demand=(
                "peak_demand",
                "max",
            ),
            peak_not_met=(
                "peak_not_met",
                "max",
            ),
        )
    )

    region_summary = add_energy_reliability_columns(
        region_summary
    )

    region_summary = add_peak_ratio_columns(
        region_summary
    )

    region_summary["peak_ratio_method"] = (
        "Ratio of separately aggregated maximum values; "
        "not necessarily coincident in time."
    )

    return region_summary.sort_values(
        "energy_shortage_pct",
        ascending=False,
        na_position="last",
    ).reset_index(drop=True)


# ============================================================
# MONTHLY RELIABILITY TRENDS
# ============================================================

def build_monthly_trends(national):

    columns = [
        "date",
        "year",
        "month",
        "energy_requirement",
        "energy_supplied",
        "energy_not_supplied",
        "energy_shortage_pct",
        "peak_demand",
        "peak_not_met",
        "peak_unmet_pct",
        "reliability_class",
    ]

    monthly = national[
        columns
    ].copy()

    monthly["month_period"] = (
        monthly["date"].dt.to_period("M")
    )

    monthly["previous_observation_shortage_change_pp"] = (
        monthly["energy_shortage_pct"].diff()
    )

    monthly_lookup = (
        monthly.set_index("month_period")[
            "energy_shortage_pct"
        ]
    )

    previous_month = (
        monthly["month_period"] - 1
    )

    previous_year = (
        monthly["month_period"] - 12
    )

    monthly["shortage_change_percentage_points"] = (
        monthly["energy_shortage_pct"].to_numpy()
        - previous_month.map(monthly_lookup).to_numpy()
    )

    monthly["shortage_yoy_change_percentage_points"] = (
        monthly["energy_shortage_pct"].to_numpy()
        - previous_year.map(monthly_lookup).to_numpy()
    )

    monthly["shortage_change_method"] = (
        "Calendar-month comparison; missing comparison "
        "periods remain null."
    )

    monthly = monthly.drop(
        columns=["month_period"]
    )

    return monthly


# ============================================================
# SEASONAL RELIABILITY
# ============================================================

def build_seasonal_reliability(national):

    month_to_season = {
        12: "WINTER",
        1: "WINTER",
        2: "WINTER",
        3: "SUMMER",
        4: "SUMMER",
        5: "SUMMER",
        6: "MONSOON",
        7: "MONSOON",
        8: "MONSOON",
        9: "MONSOON",
        10: "POST-MONSOON",
        11: "POST-MONSOON",
    }

    season_order = {
        "WINTER": 1,
        "SUMMER": 2,
        "MONSOON": 3,
        "POST-MONSOON": 4,
    }

    data = national.copy()

    data["season"] = data["month"].map(
        month_to_season
    )

    seasonal = (
        data.groupby(
            "season",
            as_index=False,
        )
        .agg(
            observations=("date", "count"),
            total_energy_requirement=(
                "energy_requirement",
                lambda values: values.sum(min_count=1),
            ),
            total_energy_supplied=(
                "energy_supplied",
                lambda values: values.sum(min_count=1),
            ),
            total_energy_not_supplied=(
                "energy_not_supplied",
                lambda values: values.sum(min_count=1),
            ),
            average_peak_demand=(
                "peak_demand",
                "mean",
            ),
        )
    )

    seasonal["energy_shortage_pct"] = safe_pct(
        seasonal["total_energy_not_supplied"],
        seasonal["total_energy_requirement"],
    )

    seasonal["season_order"] = seasonal[
        "season"
    ].map(season_order)

    seasonal = seasonal.sort_values(
        "season_order"
    ).drop(
        columns=["season_order"]
    )

    return seasonal.reset_index(
        drop=True
    )


# ============================================================
# ANOMALY REGISTER
# ============================================================

def build_anomaly_register(df):

    anomalies = df.copy()

    anomalies["negative_energy_shortage"] = (
        anomalies["energy_not_supplied"].notna()
        & (anomalies["energy_not_supplied"] < 0)
    )

    anomalies["negative_peak_shortage"] = (
        anomalies["peak_not_met"].notna()
        & (anomalies["peak_not_met"] < 0)
    )

    anomalies["energy_supply_exceeds_requirement"] = (
        anomalies["energy_requirement"].notna()
        & anomalies["energy_supplied"].notna()
        & (
            anomalies["energy_supplied"]
            > anomalies["energy_requirement"]
        )
    )

    anomalies["positive_shortage_with_supply_excess"] = (
        anomalies["energy_supply_exceeds_requirement"]
        & anomalies["energy_not_supplied"].notna()
        & (anomalies["energy_not_supplied"] > 0)
    )

    anomalies["peak_met_exceeds_peak_demand"] = (
        anomalies["peak_demand"].notna()
        & anomalies["peak_met"].notna()
        & (
            anomalies["peak_met"]
            > anomalies["peak_demand"]
        )
    )

    anomaly_flags = [
        "negative_energy_shortage",
        "negative_peak_shortage",
        "energy_supply_exceeds_requirement",
        "positive_shortage_with_supply_excess",
        "peak_met_exceeds_peak_demand",
    ]

    mask = anomalies[
        anomaly_flags
    ].any(axis=1)

    result = anomalies.loc[
        mask
    ].copy()

    result["anomaly_types"] = result[
        anomaly_flags
    ].apply(
        lambda row: ", ".join(
            flag
            for flag, active in row.items()
            if active
        ),
        axis=1,
    )

    return result


# ============================================================
# KEY FINDINGS
# ============================================================

def build_key_findings(
    national,
    state_summary,
    region_summary,
    annual,
    anomalies,
):

    valid_months = national.dropna(
        subset=["energy_shortage_pct"]
    )

    best_month = None
    worst_month = None

    if not valid_months.empty:

        best_month = valid_months.loc[
            valid_months["energy_shortage_pct"].idxmin()
        ]

        worst_month = valid_months.loc[
            valid_months["energy_shortage_pct"].idxmax()
        ]

    valid_states = state_summary.dropna(
        subset=["energy_shortage_pct"]
    )

    highest_state = (
        valid_states.iloc[0]["state_name"]
        if not valid_states.empty
        else None
    )

    lowest_state = (
        valid_states.iloc[-1]["state_name"]
        if not valid_states.empty
        else None
    )

    return {

        "best_observed_month": (
            {
                "date": str(best_month["date"].date()),
                "shortage_pct": safe_float(
                    best_month["energy_shortage_pct"]
                ),
            }
            if best_month is not None
            else None
        ),

        "worst_observed_month": (
            {
                "date": str(worst_month["date"].date()),
                "shortage_pct": safe_float(
                    worst_month["energy_shortage_pct"]
                ),
            }
            if worst_month is not None
            else None
        ),

        "highest_shortage_state": (
            str(highest_state)
            if highest_state is not None
            else None
        ),

        "lowest_shortage_state": (
            str(lowest_state)
            if lowest_state is not None
            else None
        ),

        "states_analyzed": int(
            state_summary["state_name"].nunique()
        ),

        "regions_analyzed": int(
            region_summary["region"].nunique()
        ),

        "annual_records": int(len(annual)),

        "anomaly_records": int(len(anomalies)),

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
        "\nINFRAWISE | INDIA RELIABILITY ANALYTICS V2"
    )

    print("=" * 68)

    # 1. Load and prepare

    df, data_audit = load_and_prepare_data()

    # 2. National

    national = build_national_reliability(
        df
    )

    # 3. Annual

    annual = build_annual_reliability(
        national
    )

    # 4. State

    state_summary = build_state_reliability(
        df
    )

    # 5. Regional

    region_summary = build_regional_reliability(
        df
    )

    # 6. Monthly

    monthly = build_monthly_trends(
        national
    )

    # 7. Seasonal

    seasonal = build_seasonal_reliability(
        national
    )

    # 8. Anomalies

    anomalies = build_anomaly_register(
        df
    )

    # 9. Key findings

    findings = build_key_findings(
        national,
        state_summary,
        region_summary,
        annual,
        anomalies,
    )

    # 10. Export CSV files

    exports = {
        "india_national_reliability_monthly.csv": national,
        "india_annual_reliability_summary.csv": annual,
        "india_state_reliability_summary.csv": state_summary,
        "india_regional_reliability_summary.csv": region_summary,
        "india_monthly_reliability_trends.csv": monthly,
        "india_seasonal_reliability_summary.csv": seasonal,
        "india_reliability_anomaly_register.csv": anomalies,
    }

    for filename, dataframe in exports.items():

        atomic_save_csv(
            dataframe,
            OUTPUT_DIR / filename,
        )

    # 11. Build report

    report = {

        "project": "INFRAWISE",

        "module": "India Reliability Analytics",

        "module_version": MODULE_VERSION,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "input_file": str(INPUT_FILE),

        "output_directory": str(OUTPUT_DIR),

        "data_audit": data_audit,

        "national_observations": int(
            len(national)
        ),

        "date_start": str(
            national["date"].min().date()
        ),

        "date_end": str(
            national["date"].max().date()
        ),

        "findings": findings,

        "units_verified": False,

        "classification_note": (
            "Reliability thresholds are provisional analytical "
            "bands and are not official regulatory standards."
        ),

        "methodology": {

            "energy_shortage_pct": (
                "Reported energy_not_supplied divided by "
                "reported energy_requirement multiplied by 100."
            ),

            "energy_supply_coverage_pct": (
                "Reported energy_supplied divided by "
                "reported energy_requirement multiplied by 100."
            ),

            "annual_aggregation": (
                "Annual energy totals use available non-null "
                "monthly values. Partial years remain identified."
            ),

            "peak_aggregation": (
                "Annual, state and regional peak indicators use "
                "maximum reported values. Ratios of separately "
                "aggregated maxima are not coincident-period measures."
            ),

            "monthly_change": (
                "Calendar-month comparison. Missing periods "
                "remain null rather than being treated as zero."
            ),

            "seasonal_aggregation": (
                "Records are grouped by calendar season and "
                "shortage percentage is calculated from seasonal totals."
            ),

        },

        "limitations": [

            "Monthly aggregate data cannot establish customer-level interruption reliability.",

            "SAIDI and SAIFI cannot be calculated from this dataset alone.",

            "2026 contains only ten reported months in the current extract.",

            "Source units and reporting definitions remain unverified.",

            "Negative reported values are preserved and flagged.",

            "State and regional records are analyzed separately from national records.",

            "Peak demand and unmet peak values may not be temporally coincident.",

            "Reliability classifications are provisional and not calibrated regulatory ratings.",

        ],

        "outputs": OUTPUT_FILES,

        "status": "RELIABILITY_ANALYTICS_GENERATED",

    }

    report_path = (
        OUTPUT_DIR
        / "india_reliability_analytics_report.json"
    )

    atomic_save_json(
        report,
        report_path,
    )

    # 12. Terminal summary

    print("\nDATA COVERAGE")

    print(
        "Valid input records:",
        len(df),
    )

    print(
        "National observations:",
        len(national),
    )

    print(
        "Date range:",
        national["date"].min().date(),
        "to",
        national["date"].max().date(),
    )

    print("\nANNUAL RELIABILITY")

    print(
        annual.round(3).to_string(index=False)
    )

    print("\nSTATE RELIABILITY — TOP 10")

    print(
        state_summary.head(10)
        .round(3)
        .to_string(index=False)
    )

    print("\nREGIONAL RELIABILITY")

    print(
        region_summary.round(3)
        .to_string(index=False)
    )

    print("\nSEASONAL RELIABILITY")

    print(
        seasonal.round(3)
        .to_string(index=False)
    )

    print(
        "\nAnomaly records:",
        len(anomalies),
    )

    print("\nOUTPUT FILES")

    for filename in OUTPUT_FILES:

        print(
            OUTPUT_DIR / filename
        )

    print("\nSTATUS: SUCCESS")


if __name__ == "__main__":
    main()
