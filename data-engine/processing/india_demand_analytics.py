
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA DEMAND ANALYTICS ENGINE
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    BASE_DIR / "data" / "processed" / "india"
    / "demand_supply" / "india_demand_supply_cleaned.csv"
)

OUTPUT_DIR = (
    BASE_DIR / "data" / "processed" / "india"
    / "demand_analytics"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODULE_VERSION = "2.0.0"

REQUIRED_COLUMNS = [
    "date",
    "level",
    "region",
    "state_name",
    "energy_requirement",
    "energy_supplied",
    "peak_demand",
    "peak_met",
]

NUMERIC_COLUMNS = [
    "energy_requirement",
    "energy_supplied",
    "peak_demand",
    "peak_met",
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

    dataframe.to_csv(temporary_path, index=False)
    os.replace(temporary_path, output_path)


def atomic_write_json(data, output_path):
    output_path = Path(output_path)
    temporary_path = output_path.with_name(
        output_path.stem + ".tmp" + output_path.suffix
    )

    with open(temporary_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, default=str)

    os.replace(temporary_path, output_path)


def safe_percentage(numerator, denominator):
    numerator = np.asarray(numerator, dtype=float)
    denominator = np.asarray(denominator, dtype=float)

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
            np.isfinite(denominator)
            & (denominator > 0)
            & np.isfinite(numerator)
        ),
    )

    return result


def safe_float(value):
    if pd.isna(value):
        return None

    value = float(value)

    return value if np.isfinite(value) else None


def normalise_text(series):
    result = series.astype("string").str.strip()

    return result.replace(
        {
            "": pd.NA,
            "nan": pd.NA,
            "None": pd.NA,
            "NULL": pd.NA,
        }
    )


def clean_numeric(series):
    result = pd.to_numeric(series, errors="coerce")

    return result.replace(
        [np.inf, -np.inf],
        np.nan,
    )


# ============================================================
# DATA VALIDATION AND PREPARATION
# ============================================================

def validate_input_schema(dataframe):

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in dataframe.columns
    ]

    if missing:
        raise ValueError(
            f"Required columns missing: {missing}"
        )

    if dataframe.empty:
        raise ValueError(
            "Input dataset is empty."
        )


def prepare_data(dataframe):

    df = dataframe.copy()

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
    )

    df["level"] = normalise_text(
        df["level"]
    ).str.lower()

    df["region"] = normalise_text(
        df["region"]
    )

    df["state_name"] = normalise_text(
        df["state_name"]
    )

    for column in NUMERIC_COLUMNS:
        df[column] = clean_numeric(
            df[column]
        )

    invalid_dates = int(
        df["date"].isna().sum()
    )

    df = df.dropna(
        subset=["date"]
    ).copy()

    if df.empty:
        raise ValueError(
            "No valid dates remain after preparation."
        )

    df = df.sort_values(
        "date"
    ).reset_index(drop=True)

    quality = {
        "input_records": int(len(dataframe)),
        "valid_date_records": int(len(df)),
        "invalid_date_records": invalid_dates,
        "numeric_missing_values": {
            column: int(df[column].isna().sum())
            for column in NUMERIC_COLUMNS
        },
        "negative_numeric_values": {
            column: int((df[column] < 0).sum())
            for column in NUMERIC_COLUMNS
        },
    }

    return df, quality


# ============================================================
# NATIONAL DEMAND ANALYSIS
# ============================================================

def create_national_analysis(df):

    national = df[
        df["level"] == "all india"
    ].copy()

    national = national.sort_values(
        "date"
    ).reset_index(drop=True)

    if national.empty:
        raise ValueError(
            "No All India records found."
        )

    duplicate_dates = national[
        national["date"].duplicated(keep=False)
    ]

    if not duplicate_dates.empty:
        raise ValueError(
            "Duplicate national monthly records found. "
            "Resolve duplicates before calculating national trends."
        )

    national["year"] = (
        national["date"].dt.year
    )

    national["month"] = (
        national["date"].dt.month
    )

    national["month_name"] = (
        national["date"].dt.strftime("%B")
    )

    national["load_factor_pct"] = safe_percentage(
        national["energy_requirement"],
        national["peak_demand"] * 24,
    )

    national["peak_met_pct"] = safe_percentage(
        national["peak_met"],
        national["peak_demand"],
    )

    national["energy_shortage"] = (
        national["energy_requirement"]
        - national["energy_supplied"]
    )

    national["energy_shortage_pct"] = safe_percentage(
        national["energy_shortage"],
        national["energy_requirement"],
    )

    national["peak_shortage"] = (
        national["peak_demand"]
        - national["peak_met"]
    )

    national["peak_shortage_pct"] = safe_percentage(
        national["peak_shortage"],
        national["peak_demand"],
    )

    return national


# ============================================================
# MONTHLY DEMAND ANALYSIS
# ============================================================

def create_monthly_analysis(national):

    columns = [
        "date",
        "year",
        "month",
        "month_name",
        "energy_requirement",
        "energy_supplied",
        "peak_demand",
        "peak_met",
        "load_factor_pct",
        "peak_met_pct",
        "energy_shortage",
        "energy_shortage_pct",
        "peak_shortage",
        "peak_shortage_pct",
    ]

    monthly = national[
        columns
    ].copy()

    monthly["demand_change_pct"] = (
        monthly["energy_requirement"].pct_change()
        * 100
    )

    monthly["demand_yoy_pct"] = (
        monthly["energy_requirement"].pct_change(
            periods=12
        ) * 100
    )

    monthly["peak_demand_change_pct"] = (
        monthly["peak_demand"].pct_change()
        * 100
    )

    return monthly


# ============================================================
# ANNUAL DEMAND ANALYSIS
# ============================================================

def create_annual_analysis(national):

    annual = (
        national.groupby(
            "year",
            as_index=False,
        )
        .agg(
            months_reported=("date", "count"),
            annual_energy_requirement=(
                "energy_requirement",
                lambda values: values.sum(min_count=1),
            ),
            annual_energy_supplied=(
                "energy_supplied",
                lambda values: values.sum(min_count=1),
            ),
            average_monthly_demand=(
                "energy_requirement",
                "mean",
            ),
            maximum_monthly_peak_demand=(
                "peak_demand",
                "max",
            ),
            average_peak_demand=(
                "peak_demand",
                "mean",
            ),
            total_energy_shortage=(
                "energy_shortage",
                lambda values: values.sum(min_count=1),
            ),
        )
    )

    annual = annual.sort_values(
        "year"
    ).reset_index(drop=True)

    annual["annual_demand_growth_pct"] = (
        annual["annual_energy_requirement"].pct_change()
        * 100
    )

    annual["annual_supply_coverage_pct"] = safe_percentage(
        annual["annual_energy_supplied"],
        annual["annual_energy_requirement"],
    )

    annual["is_partial_year"] = (
        annual["months_reported"] < 12
    )

    return annual


# ============================================================
# STATE DEMAND ANALYSIS
# ============================================================

def create_state_analysis(df):

    state_data = df[
        df["level"] == "state"
    ].copy()

    state_data = state_data.dropna(
        subset=["state_name"]
    )

    if state_data.empty:
        return pd.DataFrame(
            columns=[
                "state_name",
                "observations",
                "total_energy_requirement",
                "average_monthly_requirement",
                "maximum_peak_demand",
                "average_peak_demand",
                "share_of_reported_state_demand_pct",
            ]
        )

    state_summary = (
        state_data.groupby(
            "state_name",
            as_index=False,
        )
        .agg(
            observations=("date", "count"),
            total_energy_requirement=(
                "energy_requirement",
                lambda values: values.sum(min_count=1),
            ),
            average_monthly_requirement=(
                "energy_requirement",
                "mean",
            ),
            maximum_peak_demand=(
                "peak_demand",
                "max",
            ),
            average_peak_demand=(
                "peak_demand",
                "mean",
            ),
        )
    )

    total_state_demand = (
        state_summary[
            "total_energy_requirement"
        ].sum(min_count=1)
    )

    state_summary[
        "share_of_reported_state_demand_pct"
    ] = safe_percentage(
        state_summary["total_energy_requirement"],
        total_state_demand,
    )

    state_summary = state_summary.sort_values(
        "total_energy_requirement",
        ascending=False,
        na_position="last",
    ).reset_index(drop=True)

    return state_summary


# ============================================================
# REGIONAL DEMAND ANALYSIS
# ============================================================

def create_regional_analysis(df):

    region_data = df[
        df["level"] == "region"
    ].copy()

    region_data = region_data.dropna(
        subset=["region"]
    )

    if region_data.empty:
        return pd.DataFrame(
            columns=[
                "region",
                "observations",
                "total_energy_requirement",
                "average_monthly_requirement",
                "maximum_peak_demand",
            ]
        )

    region_summary = (
        region_data.groupby(
            "region",
            as_index=False,
        )
        .agg(
            observations=("date", "count"),
            total_energy_requirement=(
                "energy_requirement",
                lambda values: values.sum(min_count=1),
            ),
            average_monthly_requirement=(
                "energy_requirement",
                "mean",
            ),
            maximum_peak_demand=(
                "peak_demand",
                "max",
            ),
        )
    )

    return region_summary.sort_values(
        "total_energy_requirement",
        ascending=False,
        na_position="last",
    ).reset_index(drop=True)


# ============================================================
# PEAK DEMAND ANALYSIS
# ============================================================

def create_peak_analysis(national):

    peak = national[
        [
            "date",
            "year",
            "month",
            "peak_demand",
            "peak_met",
            "peak_met_pct",
            "peak_shortage",
            "peak_shortage_pct",
        ]
    ].copy()

    peak["peak_demand_change_pct"] = (
        peak["peak_demand"].pct_change()
        * 100
    )

    peak["peak_demand_yoy_pct"] = (
        peak["peak_demand"].pct_change(
            periods=12
        ) * 100
    )

    return peak


# ============================================================
# COVERAGE AND DATA QUALITY
# ============================================================

def create_coverage_report(df, national):

    level_counts = (
        df["level"]
        .value_counts(dropna=False)
        .to_dict()
    )

    year_coverage = (
        national.groupby("year")
        .agg(
            months_reported=("date", "count"),
            first_date=("date", "min"),
            last_date=("date", "max"),
        )
        .reset_index()
    )

    year_coverage["is_partial_year"] = (
        year_coverage["months_reported"] < 12
    )

    return {
        "records_by_level": {
            str(key): int(value)
            for key, value in level_counts.items()
        },
        "national_year_coverage": (
            year_coverage.to_dict(orient="records")
        ),
        "national_months_reported": int(
            len(national)
        ),
        "expected_months_in_date_range": int(
            (
                (national["date"].max().year
                 - national["date"].min().year) * 12
            )
            + national["date"].max().month
            - national["date"].min().month
            + 1
        ),
    }


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():

    print("\nINFRAWISE | INDIA DEMAND ANALYTICS")
    print("=" * 65)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input dataset not found: {INPUT_FILE}"
        )

    print("\nLoading cleaned demand-supply dataset...")

    raw = pd.read_csv(
        INPUT_FILE,
        low_memory=False,
    )

    validate_input_schema(raw)

    df, quality = prepare_data(raw)

    print("Creating national demand analytics...")

    national = create_national_analysis(df)

    monthly = create_monthly_analysis(
        national
    )

    annual = create_annual_analysis(
        national
    )

    print("Creating state demand analytics...")

    state_summary = create_state_analysis(
        df
    )

    print("Creating regional demand analytics...")

    region_summary = create_regional_analysis(
        df
    )

    print("Creating peak demand analytics...")

    peak_analysis = create_peak_analysis(
        national
    )

    coverage = create_coverage_report(
        df,
        national,
    )

    # --------------------------------------------------------
    # EXPORT DATASETS
    # --------------------------------------------------------

    outputs = {
        "india_monthly_demand_analytics.csv": monthly,
        "india_annual_demand_analytics.csv": annual,
        "india_state_demand_summary.csv": state_summary,
        "india_regional_demand_summary.csv": region_summary,
        "india_peak_demand_analysis.csv": peak_analysis,
    }

    for filename, dataframe in outputs.items():
        atomic_write_csv(
            dataframe,
            OUTPUT_DIR / filename,
        )

    # --------------------------------------------------------
    # KEY FINDINGS
    # --------------------------------------------------------

    valid_energy = national[
        national["energy_requirement"].notna()
    ]

    valid_peak = national[
        national["peak_demand"].notna()
    ]

    highest_demand_month = (
        valid_energy.loc[
            valid_energy["energy_requirement"].idxmax()
        ]
        if not valid_energy.empty
        else None
    )

    highest_peak_month = (
        valid_peak.loc[
            valid_peak["peak_demand"].idxmax()
        ]
        if not valid_peak.empty
        else None
    )

    highest_state = (
        str(state_summary.iloc[0]["state_name"])
        if not state_summary.empty
        else None
    )

    latest_year = int(
        national["year"].max()
    )

    latest_year_records = national[
        national["year"] == latest_year
    ]

    report = {
        "project": "INFRAWISE",
        "module": "India Demand Analytics",
        "module_version": MODULE_VERSION,
        "generated_at": utc_timestamp(),
        "input_file": str(INPUT_FILE),
        "output_directory": str(OUTPUT_DIR),
        "national_observations": int(len(national)),
        "date_start": str(
            national["date"].min().date()
        ),
        "date_end": str(
            national["date"].max().date()
        ),
        "states_analyzed": int(
            state_summary["state_name"].nunique()
        ),
        "regions_analyzed": int(
            region_summary["region"].nunique()
        ),
        "latest_year": latest_year,
        "latest_year_months_reported": int(
            len(latest_year_records)
        ),
        "highest_reported_monthly_energy_requirement": (
            {
                "date": str(
                    highest_demand_month["date"].date()
                ),
                "value": safe_float(
                    highest_demand_month["energy_requirement"]
                ),
            }
            if highest_demand_month is not None
            else None
        ),
        "highest_reported_peak_demand": (
            {
                "date": str(
                    highest_peak_month["date"].date()
                ),
                "value": safe_float(
                    highest_peak_month["peak_demand"]
                ),
            }
            if highest_peak_month is not None
            else None
        ),
        "highest_state_by_aggregated_reported_requirement": (
            highest_state
        ),
        "units_verified": False,
        "load_factor_status": (
            "PROVISIONAL: requires confirmation of compatible "
            "energy and peak-demand units and interval basis."
        ),
        "state_aggregation_warning": (
            "State records are analyzed separately. Their totals "
            "are not substituted for national totals."
        ),
        "partial_year_warning": (
            "Partial years are identified using observed month "
            "counts. No missing months are imputed."
        ),
        "quality": quality,
        "coverage": coverage,
        "methodology": {
            "monthly_growth": (
                "Percentage change from the previous reported month."
            ),
            "year_over_year_growth": (
                "Percentage change against the observation "
                "12 rows earlier; assumes a complete monthly sequence."
            ),
            "annual_requirement": (
                "Sum of available monthly energy requirement values."
            ),
            "state_share": (
                "Share of aggregated reported state demand, "
                "not a national demand share."
            ),
        },
        "outputs": list(outputs.keys()) + [
            "india_demand_analytics_report.json"
        ],
    }

    atomic_write_json(
        report,
        OUTPUT_DIR / "india_demand_analytics_report.json",
    )

    # --------------------------------------------------------
    # TERMINAL SUMMARY
    # --------------------------------------------------------

    print("\nDEMAND ANALYTICS SUMMARY")
    print("-" * 65)

    print(
        f"National records: {len(national)}"
    )

    print(
        f"Date range: {national['date'].min().date()} "
        f"to {national['date'].max().date()}"
    )

    print(
        f"States analyzed: "
        f"{state_summary['state_name'].nunique()}"
    )

    print(
        f"Regions analyzed: "
        f"{region_summary['region'].nunique()}"
    )

    print("\nANNUAL DEMAND SUMMARY:")

    print(
        annual.round(3).to_string(index=False)
    )

    print("\nTOP 10 STATES BY REPORTED ENERGY REQUIREMENT:")

    print(
        state_summary.head(10).round(3).to_string(
            index=False
        )
    )

    print("\nREGIONAL DEMAND SUMMARY:")

    print(
        region_summary.round(3).to_string(index=False)
    )

    print("\nDATA QUALITY:")
    print(
        json.dumps(quality, indent=2)
    )

    print("\nOUTPUT DIRECTORY:")
    print(OUTPUT_DIR)

    print("\nINDIA DEMAND ANALYTICS COMPLETED.")


if __name__ == "__main__":
    main()
