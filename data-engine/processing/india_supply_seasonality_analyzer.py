
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA SUPPLY SEASONALITY ANALYTICS V2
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
    / "seasonality_analytics"
)

MODULE_VERSION = "2.0.0"

OUTPUT_FILES = [
    "india_monthly_seasonality.csv",
    "india_seasonal_supply_summary.csv",
    "india_yearly_monthly_supply_patterns.csv",
    "india_supply_seasonality_report.json",
]

NUMERIC_COLUMNS = [
    "energy_requirement",
    "energy_supplied",
    "energy_not_supplied",
    "peak_demand",
    "peak_met",
    "peak_not_met",
]

SEASON_MAP = {
    1: "WINTER",
    2: "WINTER",
    3: "SUMMER",
    4: "SUMMER",
    5: "SUMMER",
    6: "MONSOON",
    7: "MONSOON",
    8: "MONSOON",
    9: "MONSOON",
    10: "POST_MONSOON",
    11: "POST_MONSOON",
    12: "WINTER",
}

SEASON_ORDER = [
    "WINTER",
    "SUMMER",
    "MONSOON",
    "POST_MONSOON",
]


# ============================================================
# ATOMIC EXPORTS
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


def safe_float(value):

    if pd.isna(value):
        return None

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


# ============================================================
# DATA LOADING AND VALIDATION
# ============================================================

def load_data():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Input dataset not found: {INPUT_FILE}"
        )

    df = pd.read_csv(
        INPUT_FILE,
        low_memory=False,
    )

    if df.empty:

        raise ValueError(
            "Demand-supply dataset is empty."
        )

    df.columns = [
        str(column).strip().lower()
        for column in df.columns
    ]

    if df.columns.duplicated().any():

        raise ValueError(
            "Duplicate normalized column names detected."
        )

    required = [
        "date",
        "level",
        *NUMERIC_COLUMNS,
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

    df["level"] = (
        df["level"]
        .astype("string")
        .str.strip()
        .str.lower()
    )

    df = df[
        df["level"] == "all india"
    ].copy()

    if df.empty:

        raise ValueError(
            "No national All India records found."
        )

    original_count = len(df)

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
    )

    invalid_dates = int(
        df["date"].isna().sum()
    )

    df = df.dropna(
        subset=["date"]
    ).copy()

    # Normalize observations to monthly timestamps.

    df["date"] = (
        df["date"]
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    numeric_audit = {}

    for column in NUMERIC_COLUMNS:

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

    df = df.sort_values(
        "date"
    ).reset_index(
        drop=True
    )

    if df["date"].duplicated().any():

        duplicates = df.loc[
            df["date"].duplicated(keep=False),
            "date",
        ].astype(str).tolist()

        raise ValueError(
            "Duplicate national monthly records found: "
            + ", ".join(duplicates[:10])
        )

    if df.empty:

        raise ValueError(
            "No valid dated national observations remain."
        )

    audit = {

        "input_records": int(original_count),

        "national_records_after_filter": int(
            len(df) + invalid_dates
        ),

        "invalid_dates": invalid_dates,

        "analysis_records": int(len(df)),

        "numeric_conversion": numeric_audit,

        "negative_energy_requirement_records": int(
            (df["energy_requirement"] < 0).sum()
        ),

        "negative_energy_supplied_records": int(
            (df["energy_supplied"] < 0).sum()
        ),

        "negative_energy_shortage_records": int(
            (df["energy_not_supplied"] < 0).sum()
        ),

        "negative_peak_records": int(
            (
                (df["peak_demand"] < 0)
                | (df["peak_met"] < 0)
                | (df["peak_not_met"] < 0)
            ).sum()
        ),

    }

    return df, audit


# ============================================================
# FEATURE ENGINEERING
# ============================================================

def add_calendar_features(df):

    result = df.copy()

    result["month"] = (
        result["date"].dt.month
    )

    result["month_name"] = (
        result["date"].dt.strftime("%B")
    )

    result["year"] = (
        result["date"].dt.year
    )

    result["season"] = (
        result["month"].map(SEASON_MAP)
    )

    result["energy_shortage_pct"] = safe_percentage(
        result["energy_not_supplied"],
        result["energy_requirement"],
    )

    result["peak_shortage_pct"] = safe_percentage(
        result["peak_not_met"],
        result["peak_demand"],
    )

    result["energy_supply_coverage_pct"] = safe_percentage(
        result["energy_supplied"],
        result["energy_requirement"],
    )

    result["peak_supply_coverage_pct"] = safe_percentage(
        result["peak_met"],
        result["peak_demand"],
    )

    result["energy_balance_difference"] = (
        result["energy_requirement"]
        - result["energy_supplied"]
        - result["energy_not_supplied"]
    )

    result["peak_balance_difference"] = (
        result["peak_demand"]
        - result["peak_met"]
        - result["peak_not_met"]
    )

    return result


# ============================================================
# MONTHLY CLIMATOLOGY
# ============================================================

def build_monthly_seasonality(df):

    monthly = (
        df.groupby(
            ["month", "month_name"],
            as_index=False,
        )
        .agg(
            observations=("date", "count"),

            avg_energy_requirement=(
                "energy_requirement",
                "mean",
            ),

            std_energy_requirement=(
                "energy_requirement",
                "std",
            ),

            min_energy_requirement=(
                "energy_requirement",
                "min",
            ),

            max_energy_requirement=(
                "energy_requirement",
                "max",
            ),

            avg_energy_supplied=(
                "energy_supplied",
                "mean",
            ),

            avg_energy_not_supplied=(
                "energy_not_supplied",
                "mean",
            ),

            avg_energy_shortage_pct=(
                "energy_shortage_pct",
                "mean",
            ),

            avg_peak_demand=(
                "peak_demand",
                "mean",
            ),

            avg_peak_met=(
                "peak_met",
                "mean",
            ),

            avg_peak_not_met=(
                "peak_not_met",
                "mean",
            ),

            avg_peak_shortage_pct=(
                "peak_shortage_pct",
                "mean",
            ),

            avg_energy_supply_coverage_pct=(
                "energy_supply_coverage_pct",
                "mean",
            ),

            avg_peak_supply_coverage_pct=(
                "peak_supply_coverage_pct",
                "mean",
            ),

            total_energy_requirement=(
                "energy_requirement",
                lambda values: values.sum(min_count=1),
            ),

            total_energy_not_supplied=(
                "energy_not_supplied",
                lambda values: values.sum(min_count=1),
            ),

            total_peak_demand=(
                "peak_demand",
                lambda values: values.sum(min_count=1),
            ),

            total_peak_not_met=(
                "peak_not_met",
                lambda values: values.sum(min_count=1),
            ),
        )
    )

    # Weighted shortage ratios are calculated from totals.
    # They are different from the arithmetic mean of monthly rates.

    monthly["weighted_energy_shortage_pct"] = safe_percentage(
        monthly["total_energy_not_supplied"],
        monthly["total_energy_requirement"],
    )

    monthly["weighted_peak_shortage_pct"] = safe_percentage(
        monthly["total_peak_not_met"],
        monthly["total_peak_demand"],
    )

    monthly["month"] = monthly["month"].astype(int)

    return monthly.sort_values(
        "month"
    ).reset_index(
        drop=True
    )


# ============================================================
# SEASONAL SUMMARY
# ============================================================

def build_seasonal_summary(df):

    seasonal = (
        df.groupby(
            "season",
            as_index=False,
            observed=True,
        )
        .agg(
            observations=("date", "count"),

            distinct_years=("year", "nunique"),

            avg_energy_requirement=(
                "energy_requirement",
                "mean",
            ),

            std_energy_requirement=(
                "energy_requirement",
                "std",
            ),

            avg_energy_supplied=(
                "energy_supplied",
                "mean",
            ),

            avg_energy_not_supplied=(
                "energy_not_supplied",
                "mean",
            ),

            avg_energy_shortage_pct=(
                "energy_shortage_pct",
                "mean",
            ),

            avg_peak_demand=(
                "peak_demand",
                "mean",
            ),

            avg_peak_not_met=(
                "peak_not_met",
                "mean",
            ),

            avg_peak_shortage_pct=(
                "peak_shortage_pct",
                "mean",
            ),

            total_energy_requirement=(
                "energy_requirement",
                lambda values: values.sum(min_count=1),
            ),

            total_energy_not_supplied=(
                "energy_not_supplied",
                lambda values: values.sum(min_count=1),
            ),

            total_peak_demand=(
                "peak_demand",
                lambda values: values.sum(min_count=1),
            ),

            total_peak_not_met=(
                "peak_not_met",
                lambda values: values.sum(min_count=1),
            ),
        )
    )

    seasonal["weighted_energy_shortage_pct"] = safe_percentage(
        seasonal["total_energy_not_supplied"],
        seasonal["total_energy_requirement"],
    )

    seasonal["weighted_peak_shortage_pct"] = safe_percentage(
        seasonal["total_peak_not_met"],
        seasonal["total_peak_demand"],
    )

    seasonal["season"] = pd.Categorical(
        seasonal["season"],
        categories=SEASON_ORDER,
        ordered=True,
    )

    return seasonal.sort_values(
        "season"
    ).reset_index(
        drop=True
    )


# ============================================================
# YEARLY MONTHLY PATTERNS
# ============================================================

def build_yearly_monthly_patterns(df):

    columns = [
        "date",
        "year",
        "month",
        "month_name",
        "energy_requirement",
        "energy_supplied",
        "energy_not_supplied",
        "energy_shortage_pct",
        "energy_supply_coverage_pct",
        "peak_demand",
        "peak_met",
        "peak_not_met",
        "peak_shortage_pct",
        "peak_supply_coverage_pct",
        "season",
        "energy_balance_difference",
        "peak_balance_difference",
    ]

    yearly = df[columns].copy()

    yearly = yearly.sort_values(
        "date"
    ).reset_index(
        drop=True
    )

    yearly["energy_requirement_yoy_pct"] = (
        yearly["energy_requirement"]
        .pct_change(periods=12, fill_method=None)
        * 100
    )

    yearly["energy_supplied_yoy_pct"] = (
        yearly["energy_supplied"]
        .pct_change(periods=12, fill_method=None)
        * 100
    )

    yearly["energy_not_supplied_yoy_pct"] = (
        yearly["energy_not_supplied"]
        .pct_change(periods=12, fill_method=None)
        * 100
    )

    yearly["peak_demand_yoy_pct"] = (
        yearly["peak_demand"]
        .pct_change(periods=12, fill_method=None)
        * 100
    )

    return yearly


# ============================================================
# COVERAGE AUDIT
# ============================================================

def build_coverage_audit(df):

    start = df["date"].min()

    end = df["date"].max()

    expected_dates = pd.date_range(
        start=start,
        end=end,
        freq="MS",
    )

    observed_dates = pd.DatetimeIndex(
        df["date"]
    )

    missing_dates = expected_dates.difference(
        observed_dates
    )

    year_coverage = []

    for year, group in df.groupby("year"):

        observed_months = sorted(
            group["month"].unique().tolist()
        )

        year_coverage.append({

            "year": int(year),

            "observations": int(len(group)),

            "months_observed": [
                int(month)
                for month in observed_months
            ],

            "month_count": int(
                len(observed_months)
            ),

            "complete_calendar_year": (
                len(observed_months) == 12
                and observed_months == list(range(1, 13))
            ),

        })

    return {

        "start": str(start.date()),

        "end": str(end.date()),

        "observations": int(len(df)),

        "distinct_months": int(
            df["month"].nunique()
        ),

        "distinct_years": int(
            df["year"].nunique()
        ),

        "missing_month_count": int(
            len(missing_dates)
        ),

        "missing_months": [
            str(date.date())
            for date in missing_dates
        ],

        "year_coverage": year_coverage,

    }


# ============================================================
# SEASONAL FINDINGS
# ============================================================

def build_findings(monthly, seasonal):

    valid_demand = monthly.dropna(
        subset=["avg_energy_requirement"]
    )

    valid_shortage = monthly.dropna(
        subset=["weighted_energy_shortage_pct"]
    )

    valid_peak_shortage = monthly.dropna(
        subset=["weighted_peak_shortage_pct"]
    )

    if valid_demand.empty:

        highest_demand_month = None
        lowest_demand_month = None

    else:

        highest_demand_month = str(
            valid_demand.loc[
                valid_demand["avg_energy_requirement"].idxmax(),
                "month_name",
            ]
        )

        lowest_demand_month = str(
            valid_demand.loc[
                valid_demand["avg_energy_requirement"].idxmin(),
                "month_name",
            ]
        )

    if valid_shortage.empty:

        highest_shortage_month = None

    else:

        highest_shortage_month = str(
            valid_shortage.loc[
                valid_shortage["weighted_energy_shortage_pct"].idxmax(),
                "month_name",
            ]
        )

    if valid_peak_shortage.empty:

        highest_peak_shortage_month = None

    else:

        highest_peak_shortage_month = str(
            valid_peak_shortage.loc[
                valid_peak_shortage["weighted_peak_shortage_pct"].idxmax(),
                "month_name",
            ]
        )

    valid_seasons = seasonal.dropna(
        subset=["avg_energy_requirement"]
    )

    if valid_seasons.empty:

        highest_demand_season = None

    else:

        highest_demand_season = str(
            valid_seasons.loc[
                valid_seasons["avg_energy_requirement"].idxmax(),
                "season",
            ]
        )

    return {

        "highest_average_requirement_month": highest_demand_month,

        "lowest_average_requirement_month": lowest_demand_month,

        "highest_weighted_energy_shortage_month": highest_shortage_month,

        "highest_weighted_peak_shortage_month": highest_peak_shortage_month,

        "highest_average_requirement_season": highest_demand_season,

    }


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE | INDIA SUPPLY SEASONALITY ANALYTICS V2"
    )

    print("=" * 72)

    # 1. Load and validate.

    df, data_audit = load_data()

    # 2. Calendar and supply features.

    df = add_calendar_features(
        df
    )

    # 3. Monthly climatology.

    monthly = build_monthly_seasonality(
        df
    )

    # 4. Seasonal comparison.

    seasonal = build_seasonal_summary(
        df
    )

    # 5. Yearly monthly patterns.

    yearly_monthly = build_yearly_monthly_patterns(
        df
    )

    # 6. Coverage.

    coverage = build_coverage_audit(
        df
    )

    # 7. Findings.

    findings = build_findings(
        monthly,
        seasonal,
    )

    # 8. Save existing output files.

    atomic_save_csv(
        monthly,
        OUTPUT_DIR / "india_monthly_seasonality.csv",
    )

    atomic_save_csv(
        seasonal,
        OUTPUT_DIR / "india_seasonal_supply_summary.csv",
    )

    atomic_save_csv(
        yearly_monthly,
        OUTPUT_DIR / "india_yearly_monthly_supply_patterns.csv",
    )

    # 9. Research report.

    report = {

        "project": "INFRAWISE",

        "module": "India Supply Seasonality Analyzer",

        "module_version": MODULE_VERSION,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source_file": INPUT_FILE.name,

        "records_analyzed": int(len(df)),

        "date_start": str(
            df["date"].min().date()
        ),

        "date_end": str(
            df["date"].max().date()
        ),

        "months_covered": int(
            df["month"].nunique()
        ),

        "coverage": coverage,

        "data_audit": data_audit,

        "season_definitions": SEASON_MAP,

        "season_order": SEASON_ORDER,

        "findings": findings,

        "units_verified": False,

        "seasonality_method": (
            "Descriptive monthly climatology and seasonal "
            "aggregation across available observations."
        ),

        "weighted_shortage_method": (
            "Sum of reported shortage divided by sum of "
            "corresponding demand, multiplied by 100."
        ),

        "average_shortage_method": (
            "Arithmetic mean of available monthly shortage percentages. "
            "This differs from the weighted shortage percentage."
        ),

        "yoy_method": (
            "Comparison with the same calendar month twelve "
            "rows earlier. Interpret only where the series "
            "has complete monthly coverage."
        ),

        "partial_year_warning": (
            "Incomplete calendar years are identified in coverage. "
            "The 2026 source coverage is expected to end in October "
            "based on the current source inventory."
        ),

        "missing_values_preserved": True,

        "negative_source_values_modified": False,

        "causal_inference": False,

        "statistical_significance_testing": False,

        "limitations": [

            "Seasonal summaries are descriptive and do not establish causation.",

            "The source series may contain incomplete calendar years.",

            "Monthly averages can be affected by the number of observations per month.",

            "Weighted and arithmetic-average shortage percentages are different measures.",

            "Year-over-year comparisons require continuous monthly observations.",

            "Generation and demand units have not been independently verified.",

            "The analysis does not account for weather, fuel availability, outages, or policy changes.",

            "No statistical significance tests or seasonal decomposition model are applied.",

        ],

        "outputs": OUTPUT_FILES,

        "status": "SEASONALITY_ANALYTICS_GENERATED",

    }

    atomic_save_json(
        report,
        OUTPUT_DIR / "india_supply_seasonality_report.json",
    )

    # 10. Terminal summary.

    print("\nDATA COVERAGE")

    print(
        "National monthly records:",
        len(df),
    )

    print(
        "Date range:",
        df["date"].min().date(),
        "to",
        df["date"].max().date(),
    )

    print(
        "Missing months:",
        coverage["missing_month_count"],
    )

    print("\nMONTHLY SEASONALITY SUMMARY")

    print(
        monthly.round(3).to_string(
            index=False
        )
    )

    print("\nSEASONAL SUPPLY SUMMARY")

    print(
        seasonal.round(3).to_string(
            index=False
        )
    )

    print("\nKEY FINDINGS")

    print(
        json.dumps(
            findings,
            indent=2,
        )
    )

    print("\nOUTPUT DIRECTORY")

    print(OUTPUT_DIR)

    print("\nSEASONALITY ANALYTICS V2 COMPLETED")


if __name__ == "__main__":
    main()
