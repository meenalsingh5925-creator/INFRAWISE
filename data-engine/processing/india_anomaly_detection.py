
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import tempfile

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA ANOMALY DETECTION ENGINE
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
    / "anomaly_detection"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODULE_NAME = "India Anomaly Detection Engine"
MODULE_VERSION = "2.0"

ZSCORE_THRESHOLD = 3.0
ROBUST_Z_THRESHOLD = 3.5
PERCENT_CHANGE_THRESHOLD = 50.0

ENERGY_BALANCE_TOLERANCE = 1.0
PEAK_BALANCE_TOLERANCE = 1.0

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

PHYSICAL_FLAGS = [
    "negative_energy_shortage",
    "negative_peak_shortage",
    "peak_met_exceeds_demand",
    "energy_balance_anomaly",
    "peak_balance_anomaly",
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


def calculate_robust_zscore(series):
    values = pd.to_numeric(
        series,
        errors="coerce",
    )

    median = values.median()

    mad = (
        values - median
    ).abs().median()

    if pd.isna(mad) or mad == 0:
        return pd.Series(
            np.nan,
            index=series.index,
            dtype=float,
        )

    return (
        0.6745 * (values - median) / mad
    )


def calculate_standard_zscore(series):
    values = pd.to_numeric(
        series,
        errors="coerce",
    )

    standard_deviation = values.std(
        ddof=1
    )

    if (
        pd.isna(standard_deviation)
        or standard_deviation == 0
    ):
        return pd.Series(
            np.nan,
            index=series.index,
            dtype=float,
        )

    return (
        values - values.mean()
    ) / standard_deviation


def safe_count(series):
    return int(
        series.fillna(False).sum()
    )


def safe_date(value):
    if pd.isna(value):
        return None

    return str(
        pd.Timestamp(value).date()
    )


# ============================================================
# 2. LOAD AND VALIDATE INPUT
# ============================================================

def load_dataset():
    print(
        "\nINFRAWISE | INDIA ANOMALY DETECTION ENGINE"
    )
    print("=" * 70)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found: {INPUT_FILE}"
        )

    df = pd.read_csv(INPUT_FILE)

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

    print(
        "Input records:",
        f"{len(df):,}",
    )

    return df


# ============================================================
# 3. DATA PREPARATION
# ============================================================

def prepare_dataset(df):
    result = df.copy()

    result["date"] = pd.to_datetime(
        result["date"],
        errors="coerce",
    )

    result["level"] = (
        result["level"]
        .astype("string")
        .str.strip()
    )

    result["region"] = (
        result["region"]
        .astype("string")
        .str.strip()
    )

    result["state_name"] = (
        result["state_name"]
        .astype("string")
        .str.strip()
    )

    for col in NUMERIC_COLUMNS:
        result[col] = pd.to_numeric(
            result[col],
            errors="coerce",
        )

        result.loc[
            ~np.isfinite(result[col]),
            col,
        ] = np.nan

    result["level_normalized"] = (
        result["level"]
        .str.upper()
    )

    result["year"] = (
        result["date"].dt.year
    )

    result["month"] = (
        result["date"].dt.month
    )

    result["validation_issue"] = ""

    invalid_date = result["date"].isna()

    result.loc[
        invalid_date,
        "validation_issue",
    ] += "INVALID_DATE;"

    invalid_level = (
        result["level_normalized"].isna()
        | result["level_normalized"].eq("").fillna(True)
    )

    result.loc[
        invalid_level,
        "validation_issue",
    ] += "MISSING_LEVEL;"

    return result


# ============================================================
# 4. PHYSICAL AND BALANCE ANOMALIES
# ============================================================

def calculate_physical_anomalies(df):
    result = df.copy()

    result["negative_energy_shortage"] = (
        result["energy_not_supplied"] < 0
    ).fillna(False)

    result["negative_peak_shortage"] = (
        result["peak_not_met"] < 0
    ).fillna(False)

    result["peak_met_exceeds_demand"] = (
        result["peak_met"]
        > result["peak_demand"]
    ).fillna(False)

    result["energy_balance_difference"] = (
        result["energy_requirement"]
        - result["energy_supplied"]
        - result["energy_not_supplied"]
    )

    result["energy_balance_anomaly"] = (
        result["energy_balance_difference"].abs()
        > ENERGY_BALANCE_TOLERANCE
    ).fillna(False)

    result["peak_balance_difference"] = (
        result["peak_demand"]
        - result["peak_met"]
        - result["peak_not_met"]
    )

    result["peak_balance_anomaly"] = (
        result["peak_balance_difference"].abs()
        > PEAK_BALANCE_TOLERANCE
    ).fillna(False)

    result["physical_anomaly_count"] = (
        result[PHYSICAL_FLAGS]
        .astype(int)
        .sum(axis=1)
    )

    result["physical_anomaly_status"] = np.where(
        result["physical_anomaly_count"] > 0,
        "FLAGGED",
        "NORMAL",
    )

    return result


# ============================================================
# 5. DERIVED SHORTAGE INDICATORS
# ============================================================

def calculate_shortage_indicators(df):
    result = df.copy()

    result["energy_shortage_pct"] = np.where(
        result["energy_requirement"] > 0,
        (
            result["energy_not_supplied"]
            / result["energy_requirement"]
        ) * 100,
        np.nan,
    )

    result["peak_shortage_pct"] = np.where(
        result["peak_demand"] > 0,
        (
            result["peak_not_met"]
            / result["peak_demand"]
        ) * 100,
        np.nan,
    )

    return result


# ============================================================
# 6. NATIONAL TIME-SERIES ANOMALIES
# ============================================================

def create_national_anomalies(df):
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
        duplicates = int(
            national["date"].duplicated().sum()
        )

        raise ValueError(
            "Duplicate national monthly dates found: "
            f"{duplicates}"
        )

    national["shortage_change_pct"] = (
        national["energy_shortage_pct"]
        .pct_change(fill_method=None)
        * 100
    )

    national["shortage_zscore"] = (
        calculate_standard_zscore(
            national["energy_shortage_pct"]
        )
    )

    national["shortage_robust_zscore"] = (
        calculate_robust_zscore(
            national["energy_shortage_pct"]
        )
    )

    national["demand_change_pct"] = (
        national["energy_requirement"]
        .pct_change(fill_method=None)
        * 100
    )

    national["peak_change_pct"] = (
        national["peak_demand"]
        .pct_change(fill_method=None)
        * 100
    )

    national["statistical_anomaly"] = (
        national["shortage_zscore"].abs()
        >= ZSCORE_THRESHOLD
    ).fillna(False)

    national["robust_statistical_anomaly"] = (
        national["shortage_robust_zscore"].abs()
        >= ROBUST_Z_THRESHOLD
    ).fillna(False)

    national["sudden_shortage_change"] = (
        national["shortage_change_pct"].abs()
        >= PERCENT_CHANGE_THRESHOLD
    ).fillna(False)

    national["anomaly_count"] = (
        national["statistical_anomaly"].astype(int)
        + national["robust_statistical_anomaly"].astype(int)
        + national["sudden_shortage_change"].astype(int)
    )

    national["anomaly_status"] = np.where(
        national["anomaly_count"] > 0,
        "FLAGGED",
        "NORMAL",
    )

    national["anomaly_severity"] = np.select(
        [
            national["anomaly_count"] >= 3,
            national["anomaly_count"] == 2,
            national["anomaly_count"] == 1,
        ],
        [
            "HIGH",
            "MODERATE",
            "REVIEW",
        ],
        default="NORMAL",
    )

    save_csv(
        national,
        "india_national_time_series_anomalies.csv",
    )

    return national


# ============================================================
# 7. STATE-LEVEL STATISTICAL ANOMALIES
# ============================================================

def create_state_anomalies(df):
    state = df[
        df["level_normalized"] == "STATE"
    ].copy()

    state = state.dropna(
        subset=[
            "state_name",
        ]
    )

    state = state.sort_values(
        [
            "state_name",
            "date",
        ]
    )

    state["state_robust_zscore"] = (
        state.groupby(
            "state_name",
            group_keys=False,
        )["energy_shortage_pct"]
        .transform(calculate_robust_zscore)
    )

    state["state_anomaly"] = (
        state["state_robust_zscore"].abs()
        >= ROBUST_Z_THRESHOLD
    ).fillna(False)

    state["state_anomaly_status"] = np.where(
        state["state_anomaly"],
        "FLAGGED",
        "NORMAL",
    )

    state_anomalies = state[
        state["state_anomaly"]
    ].copy()

    save_csv(
        state_anomalies,
        "india_state_statistical_anomalies.csv",
    )

    return state, state_anomalies


# ============================================================
# 8. PEAK DEMAND ANOMALIES
# ============================================================

def create_peak_anomalies(national):
    columns = [
        "date",
        "peak_demand",
        "peak_met",
        "peak_not_met",
        "peak_shortage_pct",
    ]

    peak = national[
        columns
    ].copy()

    peak["peak_demand_robust_zscore"] = (
        calculate_robust_zscore(
            peak["peak_demand"]
        )
    )

    peak["peak_anomaly"] = (
        peak["peak_demand_robust_zscore"].abs()
        >= ROBUST_Z_THRESHOLD
    ).fillna(False)

    peak["peak_anomaly_status"] = np.where(
        peak["peak_anomaly"],
        "FLAGGED",
        "NORMAL",
    )

    save_csv(
        peak,
        "india_peak_demand_anomalies.csv",
    )

    return peak


# ============================================================
# 9. DATA QUALITY ANOMALY REGISTER
# ============================================================

def create_quality_anomalies(df):
    quality_anomalies = df[
        df[PHYSICAL_FLAGS].any(axis=1)
    ].copy()

    save_csv(
        quality_anomalies,
        "india_data_quality_anomalies.csv",
    )

    return quality_anomalies


# ============================================================
# 10. ANOMALY SUMMARY
# ============================================================

def create_anomaly_summary(
    df,
    national,
    state_anomalies,
    peak,
):
    summary_rows = []

    for flag in PHYSICAL_FLAGS:
        summary_rows.append({
            "anomaly_type": flag,
            "flagged_records": safe_count(
                df[flag]
            ),
        })

    summary_rows.extend([
        {
            "anomaly_type": "national_statistical_anomalies",
            "flagged_records": safe_count(
                national["statistical_anomaly"]
            ),
        },
        {
            "anomaly_type": "national_robust_anomalies",
            "flagged_records": safe_count(
                national["robust_statistical_anomaly"]
            ),
        },
        {
            "anomaly_type": "sudden_shortage_changes",
            "flagged_records": safe_count(
                national["sudden_shortage_change"]
            ),
        },
        {
            "anomaly_type": "state_statistical_anomalies",
            "flagged_records": int(
                len(state_anomalies)
            ),
        },
        {
            "anomaly_type": "peak_demand_anomalies",
            "flagged_records": safe_count(
                peak["peak_anomaly"]
            ),
        },
    ])

    summary = pd.DataFrame(
        summary_rows
    )

    save_csv(
        summary,
        "india_anomaly_detection_summary.csv",
    )

    return summary


# ============================================================
# 11. RESEARCH REPORT
# ============================================================

def create_research_report(
    df,
    national,
    state,
    summary,
    quality_anomalies,
):
    anomaly_counts = {
        row["anomaly_type"]: int(
            row["flagged_records"]
        )
        for row in summary.to_dict("records")
    }

    report = {
        "project": "INFRAWISE",
        "module": MODULE_NAME,
        "module_version": MODULE_VERSION,
        "generated_at": timestamp_utc(),
        "status": "SUCCESS",

        "source_records": int(len(df)),
        "national_records": int(len(national)),
        "state_records": int(len(state)),
        "physical_quality_anomaly_records": int(
            len(quality_anomalies)
        ),

        "date_start": safe_date(
            national["date"].min()
        ),
        "date_end": safe_date(
            national["date"].max()
        ),

        "anomaly_counts": anomaly_counts,

        "methodology": {
            "standard_zscore_threshold": ZSCORE_THRESHOLD,
            "robust_zscore_threshold": ROBUST_Z_THRESHOLD,
            "sudden_change_threshold_pct": (
                PERCENT_CHANGE_THRESHOLD
            ),
            "energy_balance_tolerance": (
                ENERGY_BALANCE_TOLERANCE
            ),
            "peak_balance_tolerance": (
                PEAK_BALANCE_TOLERANCE
            ),
            "methods": [
                "Energy and peak balance consistency checks",
                "Negative shortage checks",
                "Peak met exceeding peak demand check",
                "Standard Z-score",
                "Median absolute deviation robust Z-score",
                "Month-to-month percentage change",
                "State-wise robust statistical screening",
                "Peak demand robust statistical screening",
            ],
        },

        "limitations": [
            "Statistical anomalies are investigation signals, not confirmed grid failures.",
            "A large percentage change can occur when the previous month's shortage is close to zero.",
            "The historical time series is relatively short for advanced seasonal anomaly modelling.",
            "State-level robust scores require sufficient nonconstant observations.",
            "The dataset is monthly and cannot detect real-time operational events.",
            "Source units have not been independently verified.",
            "The one-unit balance tolerance is a screening choice and does not establish the source's rounding rule.",
            "The analysis does not establish causal relationships.",
            "Missing numeric observations are not imputed.",
        ],

        "source_values_modified": False,

        "outputs": [
            "india_national_time_series_anomalies.csv",
            "india_state_statistical_anomalies.csv",
            "india_peak_demand_anomalies.csv",
            "india_data_quality_anomalies.csv",
            "india_anomaly_detection_summary.csv",
            "india_anomaly_detection_report.json",
        ],
    }

    atomic_write_json(
        report,
        OUTPUT_DIR / "india_anomaly_detection_report.json",
    )

    return report


# ============================================================
# 12. MAIN EXECUTION
# ============================================================

def main():
    original = load_dataset()

    df = prepare_dataset(
        original
    )

    df = calculate_physical_anomalies(
        df
    )

    df = calculate_shortage_indicators(
        df
    )

    national = create_national_anomalies(
        df
    )

    state, state_anomalies = create_state_anomalies(
        df
    )

    peak = create_peak_anomalies(
        national
    )

    quality_anomalies = create_quality_anomalies(
        df
    )

    summary = create_anomaly_summary(
        df,
        national,
        state_anomalies,
        peak,
    )

    create_research_report(
        df,
        national,
        state,
        summary,
        quality_anomalies,
    )

    # --------------------------------------------------------
    # TERMINAL SUMMARY
    # --------------------------------------------------------

    print("\nANOMALY DETECTION SUMMARY")
    print("=" * 70)

    print(
        "Total records:",
        f"{len(df):,}",
    )

    print(
        "National records:",
        len(national),
    )

    print(
        "State records:",
        len(state),
    )

    print(
        "Physical quality anomaly records:",
        len(quality_anomalies),
    )

    print("\nANOMALY COUNTS:")
    print(
        summary.to_string(
            index=False
        )
    )

    print("\nFLAGGED NATIONAL MONTHS:")

    flagged = national[
        national["anomaly_status"] == "FLAGGED"
    ]

    display_columns = [
        "date",
        "energy_shortage_pct",
        "shortage_zscore",
        "shortage_robust_zscore",
        "shortage_change_pct",
        "anomaly_severity",
    ]

    print(
        flagged[display_columns]
        .round(3)
        .to_string(index=False)
    )

    print("\nOUTPUT DIRECTORY:")
    print(OUTPUT_DIR)

    print(
        "\nINDIA ANOMALY DETECTION COMPLETED"
    )
    print("=" * 70)


if __name__ == "__main__":
    main()
