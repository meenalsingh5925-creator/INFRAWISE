
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA SUPPLY TREND ANALYTICS V2
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

INPUT = (
    ROOT
    / "data"
    / "processed"
    / "india"
    / "demand_supply"
    / "india_demand_supply_cleaned.csv"
)

OUTPUT = (
    ROOT
    / "data"
    / "processed"
    / "india"
    / "supply_analytics"
)

MODULE_VERSION = "2.0.0"

NUMERIC_COLUMNS = [
    "energy_requirement",
    "energy_supplied",
    "energy_not_supplied",
    "peak_demand",
    "peak_met",
    "peak_not_met",
]

OUTPUT_FILES = [
    "india_monthly_national_supply_trends.csv",
    "india_annual_national_supply_summary.csv",
    "duplicate_national_months_review.csv",
    "india_supply_trend_report.json",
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

    return value if np.isfinite(value) else None


# ============================================================
# DATA LOADING
# ============================================================

def load_data():

    if not INPUT.exists():

        raise FileNotFoundError(
            f"Supply dataset not found: {INPUT}"
        )

    df = pd.read_csv(
        INPUT,
        low_memory=False,
    )

    if df.empty:

        raise ValueError(
            "Supply dataset is empty."
        )

    df.columns = [
        str(column).strip().lower()
        for column in df.columns
    ]

    if df.columns.duplicated().any():

        raise ValueError(
            "Duplicate normalized column names found."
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
            f"Required columns missing: {missing}"
        )

    national = df[
        df["level"]
        .astype("string")
        .str.strip()
        .str.lower()
        == "all india"
    ].copy()

    if national.empty:

        raise ValueError(
            "No All India reporting records found."
        )

    original_national_count = len(national)

    national["date"] = pd.to_datetime(
        national["date"],
        errors="coerce",
    )

    invalid_dates = int(
        national["date"].isna().sum()
    )

    national = national.dropna(
        subset=["date"]
    ).copy()

    national["date"] = (
        national["date"]
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    numeric_audit = {}

    for column in NUMERIC_COLUMNS:

        original_non_null = int(
            national[column].notna().sum()
        )

        national[column] = safe_numeric(
            national[column]
        )

        numeric_audit[column] = {

            "source_non_null": original_non_null,

            "valid_numeric": int(
                national[column].notna().sum()
            ),

            "invalid_numeric": int(
                original_non_null
                - national[column].notna().sum()
            ),

        }

    national = national.sort_values(
        "date"
    ).reset_index(
        drop=True
    )

    duplicates = national[
        national.duplicated(
            "date",
            keep=False,
        )
    ].copy()

    if not duplicates.empty:

        atomic_save_csv(
            duplicates,
            OUTPUT / "duplicate_national_months_review.csv",
        )

        raise ValueError(
            "Duplicate national reporting months found. "
            "Review duplicate_national_months_review.csv."
        )

    if national.empty:

        raise ValueError(
            "No valid national records remain."
        )

    audit = {

        "input_national_records": int(
            original_national_count
        ),

        "valid_national_records": int(
            len(national)
        ),

        "invalid_dates": invalid_dates,

        "numeric_conversion": numeric_audit,

        "negative_energy_requirement": int(
            (national["energy_requirement"] < 0).sum()
        ),

        "negative_energy_supplied": int(
            (national["energy_supplied"] < 0).sum()
        ),

        "negative_energy_not_supplied": int(
            (national["energy_not_supplied"] < 0).sum()
        ),

        "negative_peak_values": int(
            (
                (national["peak_demand"] < 0)
                | (national["peak_met"] < 0)
                | (national["peak_not_met"] < 0)
            ).sum()
        ),

    }

    return national, audit


# ============================================================
# MONTHLY INDICATORS
# ============================================================

def build_monthly_trends(national):

    monthly = national.copy()

    monthly["year"] = (
        monthly["date"].dt.year
    )

    monthly["month"] = (
        monthly["date"].dt.month
    )

    monthly["month_name"] = (
        monthly["date"].dt.strftime("%B")
    )

    monthly["energy_shortage_pct_calculated"] = safe_percentage(
        monthly["energy_not_supplied"],
        monthly["energy_requirement"],
    )

    monthly["peak_shortage_pct_calculated"] = safe_percentage(
        monthly["peak_not_met"],
        monthly["peak_demand"],
    )

    monthly["energy_supply_coverage_pct"] = safe_percentage(
        monthly["energy_supplied"],
        monthly["energy_requirement"],
    )

    monthly["peak_supply_coverage_pct"] = safe_percentage(
        monthly["peak_met"],
        monthly["peak_demand"],
    )

    monthly["energy_shortage_flag"] = (
        monthly["energy_not_supplied"] > 0
    )

    monthly["peak_shortage_flag"] = (
        monthly["peak_not_met"] > 0
    )

    monthly["energy_balance_difference"] = (
        monthly["energy_requirement"]
        - monthly["energy_supplied"]
        - monthly["energy_not_supplied"]
    )

    monthly["peak_balance_difference"] = (
        monthly["peak_demand"]
        - monthly["peak_met"]
        - monthly["peak_not_met"]
    )

    # Month-over-month changes.
    change_columns = [
        "energy_requirement",
        "energy_supplied",
        "energy_not_supplied",
        "peak_demand",
        "peak_met",
        "peak_not_met",
    ]

    for column in change_columns:

        monthly[f"{column}_mom_pct"] = (
            monthly[column]
            .pct_change(fill_method=None)
            * 100
        )

        monthly[f"{column}_yoy_pct"] = (
            monthly[column]
            .pct_change(periods=12, fill_method=None)
            * 100
        )

    return monthly


# ============================================================
# ANNUAL ENERGY AND PEAK SUMMARY
# ============================================================

def build_annual_summary(monthly):

    annual_energy = (
        monthly.groupby("year", as_index=False)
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

            energy_shortage_months=(
                "energy_shortage_flag",
                "sum",
            ),

            peak_shortage_months=(
                "peak_shortage_flag",
                "sum",
            ),
        )
    )

    annual_energy["complete_calendar_year"] = (
        annual_energy["months_reported"] == 12
    )

    annual_energy["energy_shortage_pct_calculated"] = safe_percentage(
        annual_energy["energy_not_supplied"],
        annual_energy["energy_requirement"],
    )

    annual_energy["energy_supply_coverage_pct"] = safe_percentage(
        annual_energy["energy_supplied"],
        annual_energy["energy_requirement"],
    )

    # Peak values represent maximum monthly observations.
    # They are not summed across months.

    annual_peak = (
        monthly.groupby("year", as_index=False)
        .agg(
            maximum_monthly_peak_demand=(
                "peak_demand",
                "max",
            ),

            maximum_monthly_peak_met=(
                "peak_met",
                "max",
            ),

            maximum_monthly_peak_not_met=(
                "peak_not_met",
                "max",
            ),

            average_monthly_peak_demand=(
                "peak_demand",
                "mean",
            ),

            average_monthly_peak_not_met=(
                "peak_not_met",
                "mean",
            ),
        )
    )

    annual = annual_energy.merge(
        annual_peak,
        on="year",
        how="left",
        validate="one_to_one",
    )

    annual["maximum_peak_shortage_pct"] = safe_percentage(
        annual["maximum_monthly_peak_not_met"],
        annual["maximum_monthly_peak_demand"],
    )

    annual["annual_energy_requirement_yoy_pct"] = (
        annual["energy_requirement"]
        .pct_change(fill_method=None)
        * 100
    )

    annual["annual_energy_supplied_yoy_pct"] = (
        annual["energy_supplied"]
        .pct_change(fill_method=None)
        * 100
    )

    annual["annual_energy_shortage_yoy_pct"] = (
        annual["energy_not_supplied"]
        .pct_change(fill_method=None)
        * 100
    )

    return annual


# ============================================================
# MONTHLY COVERAGE AUDIT
# ============================================================

def build_coverage_audit(monthly):

    expected = pd.date_range(
        start=monthly["date"].min(),
        end=monthly["date"].max(),
        freq="MS",
    )

    observed = pd.DatetimeIndex(
        monthly["date"]
    )

    missing = expected.difference(
        observed
    )

    year_coverage = []

    for year, group in monthly.groupby("year"):

        months = sorted(
            group["month"].astype(int).unique().tolist()
        )

        year_coverage.append({

            "year": int(year),

            "observations": int(len(group)),

            "months_observed": months,

            "complete_calendar_year": (
                months == list(range(1, 13))
            ),

        })

    return {

        "first_month": str(
            monthly["date"].min().date()
        ),

        "last_month": str(
            monthly["date"].max().date()
        ),

        "observations": int(len(monthly)),

        "expected_months": int(len(expected)),

        "missing_month_count": int(len(missing)),

        "missing_months": [
            str(date.date())
            for date in missing
        ],

        "year_coverage": year_coverage,

    }


# ============================================================
# TREND FINDINGS
# ============================================================

def build_findings(monthly, annual):

    highest_demand = monthly.dropna(
        subset=["energy_requirement"]
    )

    highest_shortage = monthly.dropna(
        subset=["energy_shortage_pct_calculated"]
    )

    if highest_demand.empty:

        peak_demand_month = None

    else:

        row = highest_demand.loc[
            highest_demand["energy_requirement"].idxmax()
        ]

        peak_demand_month = str(
            row["date"].date()
        )

    if highest_shortage.empty:

        highest_shortage_month = None

    else:

        row = highest_shortage.loc[
            highest_shortage["energy_shortage_pct_calculated"].idxmax()
        ]

        highest_shortage_month = str(
            row["date"].date()
        )

    complete_years = annual[
        annual["complete_calendar_year"]
    ].copy()

    if complete_years.empty:

        highest_annual_demand_year = None
        lowest_annual_demand_year = None

    else:

        highest_annual_demand_year = int(
            complete_years.loc[
                complete_years["energy_requirement"].idxmax(),
                "year",
            ]
        )

        lowest_annual_demand_year = int(
            complete_years.loc[
                complete_years["energy_requirement"].idxmin(),
                "year",
            ]
        )

    return {

        "highest_monthly_energy_requirement_date": peak_demand_month,

        "highest_monthly_energy_shortage_date": highest_shortage_month,

        "highest_complete_year_energy_requirement": (
            highest_annual_demand_year
        ),

        "lowest_complete_year_energy_requirement": (
            lowest_annual_demand_year
        ),

    }


# ============================================================
# MAIN
# ============================================================

def main():

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\nINFRAWISE | INDIA SUPPLY TREND ANALYTICS V2"
    )

    print("=" * 65)

    # 1. Load and validate national data.

    national, data_audit = load_data()

    # 2. Monthly trend indicators.

    monthly = build_monthly_trends(
        national
    )

    # 3. Annual summary.

    annual = build_annual_summary(
        monthly
    )

    # 4. Coverage.

    coverage = build_coverage_audit(
        monthly
    )

    # 5. Findings.

    findings = build_findings(
        monthly,
        annual,
    )

    # 6. Export existing outputs.

    atomic_save_csv(
        monthly,
        OUTPUT / "india_monthly_national_supply_trends.csv",
    )

    atomic_save_csv(
        annual,
        OUTPUT / "india_annual_national_supply_summary.csv",
    )

    # 7. Research report.

    report = {

        "project": "INFRAWISE",

        "dataset": "India Power Supply Position",

        "module": "India Supply Trend Analyzer",

        "module_version": MODULE_VERSION,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "scope": "All India records only",

        "monthly_records": int(len(monthly)),

        "annual_periods": int(len(annual)),

        "coverage": coverage,

        "data_audit": data_audit,

        "findings": findings,

        "energy_shortage_calculated_from_totals": True,

        "peak_shortage_calculated_from_monthly_values": True,

        "annual_peak_values_are_monthly_maxima": True,

        "state_records_mixed_into_national_analysis": False,

        "negative_source_values_modified": False,

        "source_units_verified": False,

        "methodology": {

            "monthly_energy": (
                "Monthly energy requirement, supplied energy, "
                "and reported energy shortage are preserved."
            ),

            "annual_energy": (
                "Monthly energy quantities are summed by calendar year."
            ),

            "annual_peak": (
                "Annual peak indicators use maximum monthly observations, "
                "not sums of monthly peak demand."
            ),

            "growth_rates": (
                "Month-over-month changes compare adjacent observed rows. "
                "Year-over-year changes compare twelve rows earlier."
            ),

            "shortage_percentage": (
                "Calculated shortage percentage is shortage divided "
                "by corresponding requirement or peak demand."
            ),

        },

        "limitations": [

            "Incomplete calendar years are identified separately.",

            "Growth rates assume continuous monthly observations.",

            "Annual peak maxima may not represent coincident demand and supply.",

            "Source units have not been independently verified.",

            "Negative source values are retained for audit rather than silently changed.",

            "No causal attribution is performed.",

            "The analysis does not establish outage-level reliability.",

        ],

        "outputs": OUTPUT_FILES,

        "status": "NATIONAL_TREND_ANALYSIS_COMPLETED",

    }

    atomic_save_json(
        report,
        OUTPUT / "india_supply_trend_report.json",
    )

    # 8. Terminal summary.

    print("\nNATIONAL DATA COVERAGE")

    print(
        "Monthly records:",
        len(monthly),
    )

    print(
        "Annual periods:",
        len(annual),
    )

    print(
        "Missing months:",
        coverage["missing_month_count"],
    )

    print(
        "Date range:",
        coverage["first_month"],
        "to",
        coverage["last_month"],
    )

    print("\nANNUAL ENERGY AND PEAK SUMMARY")

    print(
        annual.round(3).to_string(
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

    print(OUTPUT)

    print("\nSUPPLY TREND ANALYTICS V2 COMPLETED")


if __name__ == "__main__":
    main()
