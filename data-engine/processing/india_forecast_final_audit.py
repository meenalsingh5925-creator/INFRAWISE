
from pathlib import Path
from datetime import datetime, timezone
import json
import os

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA GENERATION FORECAST V3 FINAL AUDIT
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

FOLDER = (
    BASE_DIR
    / "data"
    / "processed"
    / "india"
    / "generation_forecasting"
)

REPORT_FILE = (
    FOLDER / "india_generation_forecast_final_audit.json"
)

AUDIT_VERSION = "2.0.0"

EXPECTED_FUELS = 8
EXPECTED_FORECAST_ROWS = 40
EXPECTED_SCENARIO_ROWS = 120
EXPECTED_SUMMARY_ROWS = 15

SHARE_TOLERANCE = 0.02
TOTAL_ABSOLUTE_TOLERANCE = 0.01
TOTAL_RELATIVE_TOLERANCE = 1e-5

REQUIRED_FILES = {
    "Baseline": "india_generation_baseline_forecast.csv",
    "Selected models": "india_generation_selected_models.csv",
    "Scenario detail": "india_generation_scenario_fuel_detail.csv",
    "Scenario shares": "india_generation_scenario_fuel_shares.csv",
    "Scenario summary": "india_generation_scenario_summary.csv",
    "Rolling validation": "india_generation_rolling_validation.csv",
}

checks = []


# ============================================================
# UTILITIES
# ============================================================

def utc_timestamp():
    return datetime.now(timezone.utc).isoformat()


def record_check(name, condition, details=None):

    passed = bool(condition)

    result = {
        "check": name,
        "status": "PASS" if passed else "FAIL",
        "passed": passed,
        "details": details,
    }

    checks.append(result)

    status = "PASS" if passed else "FAIL"

    print(f"[{status}] {name}")

    if details:
        print(f"       {details}")

    return passed


def load(filename):

    path = FOLDER / filename

    if not path.exists():
        raise FileNotFoundError(
            f"Missing forecast artifact: {path}"
        )

    if path.stat().st_size == 0:
        raise ValueError(
            f"Forecast artifact is empty: {path}"
        )

    dataframe = pd.read_csv(
        path,
        low_memory=False,
    )

    if dataframe.empty:
        raise ValueError(
            f"Forecast artifact contains no records: {path}"
        )

    return dataframe


def atomic_write_json(data, path):

    temporary_path = path.with_name(
        path.stem + ".tmp" + path.suffix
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
        path,
    )


def numeric_columns_valid(dataframe, columns):

    for column in columns:

        if column not in dataframe.columns:
            return False

        values = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        )

        if values.isna().any():
            return False

        if not np.isfinite(values).all():
            return False

    return True


def keys_unique(dataframe, columns):

    if not all(
        column in dataframe.columns
        for column in columns
    ):
        return False

    return not dataframe.duplicated(
        columns
    ).any()


# ============================================================
# LOAD ALL FORECAST ARTIFACTS
# ============================================================

def load_datasets():

    print("\nLOADING FORECAST ARTIFACTS")
    print("-" * 70)

    datasets = {}

    for name, filename in REQUIRED_FILES.items():

        datasets[name] = load(filename)

        print(
            f"{name}: {len(datasets[name]):,} records"
        )

    return datasets


# ============================================================
# 1. FILE AND DATA QUALITY AUDIT
# ============================================================

def audit_data_quality(datasets):

    print("\n1. FILE AND DATA QUALITY")
    print("-" * 70)

    for name, dataframe in datasets.items():

        record_check(
            f"{name}: dataset not empty",
            not dataframe.empty,
        )

        record_check(
            f"{name}: no duplicate column names",
            dataframe.columns.is_unique,
        )

        record_check(
            f"{name}: no completely empty columns",
            not dataframe.isna().all().any(),
        )

        record_check(
            f"{name}: no completely empty rows",
            not dataframe.isna().all(axis=1).any(),
        )

    baseline = datasets["Baseline"]
    selected = datasets["Selected models"]
    detail = datasets["Scenario detail"]
    shares = datasets["Scenario shares"]
    summary = datasets["Scenario summary"]
    rolling = datasets["Rolling validation"]

    record_check(
        "Baseline required columns available",
        set([
            "year",
            "electricity_source",
            "forecast_generation_twh",
            "heuristic_lower_twh",
            "heuristic_upper_twh",
            "selected_model",
            "validation_wape_pct",
            "forecast_confidence",
        ]).issubset(baseline.columns),
    )

    record_check(
        "Selected model required columns available",
        set([
            "electricity_source",
            "selected_model",
            "validation_wape_pct",
            "confidence",
        ]).issubset(selected.columns),
    )

    record_check(
        "Scenario detail required columns available",
        set([
            "scenario",
            "year",
            "electricity_source",
            "scenario_generation_twh",
        ]).issubset(detail.columns),
    )

    record_check(
        "Scenario share required columns available",
        set([
            "scenario",
            "year",
            "electricity_source",
            "generation_share_pct",
        ]).issubset(shares.columns),
    )

    record_check(
        "Scenario summary required columns available",
        set([
            "scenario",
            "year",
            "total_generation_twh",
        ]).issubset(summary.columns),
    )

    record_check(
        "Rolling validation artifact has records",
        len(rolling) > 0,
    )


# ============================================================
# 2. KEY UNIQUENESS
# ============================================================

def audit_key_uniqueness(datasets):

    print("\n2. KEY UNIQUENESS")
    print("-" * 70)

    baseline = datasets["Baseline"]
    selected = datasets["Selected models"]
    detail = datasets["Scenario detail"]
    shares = datasets["Scenario shares"]
    summary = datasets["Scenario summary"]

    record_check(
        "Baseline year/fuel keys unique",
        keys_unique(
            baseline,
            ["year", "electricity_source"],
        ),
    )

    record_check(
        "Selected model fuel keys unique",
        keys_unique(
            selected,
            ["electricity_source"],
        ),
    )

    record_check(
        "Scenario detail keys unique",
        keys_unique(
            detail,
            [
                "scenario",
                "year",
                "electricity_source",
            ],
        ),
    )

    record_check(
        "Scenario share keys unique",
        keys_unique(
            shares,
            [
                "scenario",
                "year",
                "electricity_source",
            ],
        ),
    )

    record_check(
        "Scenario summary keys unique",
        keys_unique(
            summary,
            [
                "scenario",
                "year",
            ],
        ),
    )


# ============================================================
# 3. FORECAST VALIDITY
# ============================================================

def audit_forecast_validity(datasets):

    print("\n3. FORECAST VALIDITY")
    print("-" * 70)

    baseline = datasets["Baseline"]
    selected = datasets["Selected models"]

    record_check(
        "Eight selected fuel models",
        selected["electricity_source"].nunique() == EXPECTED_FUELS,
    )

    record_check(
        "40 baseline forecast rows",
        len(baseline) == EXPECTED_FORECAST_ROWS,
    )

    record_check(
        "Five forecast years per fuel",
        (
            baseline.groupby("electricity_source")["year"]
            .nunique()
            .eq(5)
            .all()
        ),
    )

    record_check(
        "Forecast generation numeric and finite",
        numeric_columns_valid(
            baseline,
            ["forecast_generation_twh"],
        ),
    )

    record_check(
        "Forecast values nonnegative",
        (
            pd.to_numeric(
                baseline["forecast_generation_twh"],
                errors="coerce",
            ) >= 0
        ).all(),
    )

    record_check(
        "Heuristic intervals numeric and finite",
        numeric_columns_valid(
            baseline,
            [
                "heuristic_lower_twh",
                "heuristic_upper_twh",
            ],
        ),
    )

    lower = pd.to_numeric(
        baseline["heuristic_lower_twh"],
        errors="coerce",
    )

    forecast = pd.to_numeric(
        baseline["forecast_generation_twh"],
        errors="coerce",
    )

    upper = pd.to_numeric(
        baseline["heuristic_upper_twh"],
        errors="coerce",
    )

    record_check(
        "Heuristic intervals correctly ordered",
        (
            (lower <= forecast)
            & (forecast <= upper)
        ).all(),
    )

    record_check(
        "Forecast years are valid integers",
        (
            pd.to_numeric(
                baseline["year"],
                errors="coerce",
            ).notna().all()
            and
            (
                pd.to_numeric(
                    baseline["year"],
                    errors="coerce",
                ) % 1 == 0
            ).all()
        ),
    )

    record_check(
        "Validation WAPE values numeric and finite",
        numeric_columns_valid(
            baseline,
            ["validation_wape_pct"],
        ),
    )

    record_check(
        "Validation WAPE values nonnegative",
        (
            pd.to_numeric(
                baseline["validation_wape_pct"],
                errors="coerce",
            ) >= 0
        ).all(),
    )


# ============================================================
# 4. MODEL METADATA CONSISTENCY
# ============================================================

def audit_model_metadata(datasets):

    print("\n4. MODEL METADATA CONSISTENCY")
    print("-" * 70)

    baseline = datasets["Baseline"]
    selected = datasets["Selected models"]

    merged = baseline.merge(
        selected,
        on="electricity_source",
        suffixes=("_forecast", "_selected"),
        how="outer",
        indicator=True,
    )

    record_check(
        "All baseline fuels have selected model records",
        (merged["_merge"] == "both").all(),
    )

    matched = merged[
        merged["_merge"] == "both"
    ].copy()

    record_check(
        "Selected model names consistent",
        (
            matched["selected_model_forecast"].astype(str)
            ==
            matched["selected_model_selected"].astype(str)
        ).all(),
    )

    forecast_wape = pd.to_numeric(
        matched["validation_wape_pct_forecast"],
        errors="coerce",
    )

    selected_wape = pd.to_numeric(
        matched["validation_wape_pct_selected"],
        errors="coerce",
    )

    record_check(
        "Validation WAPE consistent",
        np.allclose(
            forecast_wape,
            selected_wape,
            rtol=1e-7,
            atol=1e-9,
            equal_nan=False,
        ),
    )

    record_check(
        "Confidence labels consistent",
        (
            matched["forecast_confidence"].astype(str)
            ==
            matched["confidence"].astype(str)
        ).all(),
    )


# ============================================================
# 5. SCENARIO RECONCILIATION
# ============================================================

def audit_scenarios(datasets):

    print("\n5. SCENARIO RECONCILIATION")
    print("-" * 70)

    detail = datasets["Scenario detail"]
    shares = datasets["Scenario shares"]
    summary = datasets["Scenario summary"]

    detail_keys = set(
        map(
            tuple,
            detail[
                [
                    "scenario",
                    "year",
                    "electricity_source",
                ]
            ].astype(str).values,
        )
    )

    share_keys = set(
        map(
            tuple,
            shares[
                [
                    "scenario",
                    "year",
                    "electricity_source",
                ]
            ].astype(str).values,
        )
    )

    record_check(
        "Scenario detail/share keys match",
        detail_keys == share_keys,
    )

    record_check(
        "120 scenario fuel rows",
        len(detail) == EXPECTED_SCENARIO_ROWS,
    )

    record_check(
        "15 scenario summary rows",
        len(summary) == EXPECTED_SUMMARY_ROWS,
    )

    record_check(
        "Three scenarios available",
        detail["scenario"].nunique() == 3,
    )

    record_check(
        "Five scenario years available",
        detail["year"].nunique() == 5,
    )

    record_check(
        "Eight fuels per scenario-year",
        (
            detail.groupby(
                ["scenario", "year"]
            )["electricity_source"]
            .nunique()
            .eq(EXPECTED_FUELS)
            .all()
        ),
    )

    record_check(
        "Scenario generation numeric and finite",
        numeric_columns_valid(
            detail,
            ["scenario_generation_twh"],
        ),
    )

    record_check(
        "Scenario generation nonnegative",
        (
            pd.to_numeric(
                detail["scenario_generation_twh"],
                errors="coerce",
            ) >= 0
        ).all(),
    )

    record_check(
        "Scenario shares numeric and finite",
        numeric_columns_valid(
            shares,
            ["generation_share_pct"],
        ),
    )

    share_sums = (
        shares.groupby(
            ["scenario", "year"]
        )["generation_share_pct"]
        .sum()
    )

    record_check(
        "Fuel shares sum to 100%",
        np.allclose(
            share_sums.values,
            100.0,
            atol=SHARE_TOLERANCE,
        ),
    )

    detail_totals = (
        detail.groupby(
            ["scenario", "year"]
        )["scenario_generation_twh"]
        .sum()
        .sort_index()
    )

    summary_totals = (
        summary.set_index(
            ["scenario", "year"]
        )["total_generation_twh"]
        .sort_index()
    )

    matching_total_keys = (
        detail_totals.index.equals(
            summary_totals.index
        )
    )

    record_check(
        "Scenario detail/summary keys match",
        matching_total_keys,
    )

    if matching_total_keys:

        totals_reconcile = np.allclose(
            detail_totals.values,
            summary_totals.values,
            rtol=TOTAL_RELATIVE_TOLERANCE,
            atol=TOTAL_ABSOLUTE_TOLERANCE,
        )

    else:
        totals_reconcile = False

    record_check(
        "Scenario totals reconcile",
        totals_reconcile,
    )


# ============================================================
# 6. ROLLING VALIDATION AUDIT
# ============================================================

def audit_rolling_validation(datasets):

    print("\n6. ROLLING VALIDATION")
    print("-" * 70)

    rolling = datasets["Rolling validation"]

    record_check(
        "Rolling validation has no duplicate complete rows",
        not rolling.duplicated().any(),
    )

    numeric = rolling.select_dtypes(
        include=[np.number]
    )

    record_check(
        "Rolling validation numeric values are finite",
        (
            np.isfinite(numeric.to_numpy()).all()
            if not numeric.empty
            else False
        ),
    )

    record_check(
        "Rolling validation has at least one numeric metric",
        not numeric.empty,
    )

    record_check(
        "Rolling validation has no negative WAPE",
        (
            (
                pd.to_numeric(
                    rolling["wape_pct"],
                    errors="coerce",
                ) >= 0
            ).all()
            if "wape_pct" in rolling.columns
            else True
        ),
    )


# ============================================================
# 7. GENERATE AUDIT REPORT
# ============================================================

def build_report(datasets):

    passed = sum(
        item["passed"]
        for item in checks
    )

    total = len(checks)

    failed = total - passed

    return {
        "project": "INFRAWISE",
        "module": "India Generation Forecast V3 Final Audit",
        "audit_version": AUDIT_VERSION,
        "generated_at": utc_timestamp(),
        "audit_status": (
            "PASSED"
            if failed == 0
            else "INVESTIGATION REQUIRED"
        ),
        "checks": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "pass_rate_pct": (
                round(passed / total * 100, 2)
                if total
                else 0
            ),
        },
        "artifacts": {
            name: {
                "file": filename,
                "records": int(len(datasets[name])),
                "columns": int(len(datasets[name].columns)),
            }
            for name, filename in REQUIRED_FILES.items()
        },
        "check_results": checks,
        "methodology": {
            "scenario_share_tolerance_pct": SHARE_TOLERANCE,
            "scenario_total_relative_tolerance": (
                TOTAL_RELATIVE_TOLERANCE
            ),
            "scenario_total_absolute_tolerance_twh": (
                TOTAL_ABSOLUTE_TOLERANCE
            ),
            "forecast_values_interpreted_as_twh": True,
            "audit_is_not_a_forecast_accuracy_certificate": True,
        },
        "limitations": [
            "Passing structural checks does not establish forecast accuracy.",
            "Rolling validation results require separate methodological review.",
            "Heuristic forecast intervals are not necessarily statistical prediction intervals.",
            "Scenario reconciliation verifies arithmetic consistency, not scenario realism.",
            "Forecast quality depends on source data quality and model validation design.",
        ],
    }


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 70)
    print("INFRAWISE — GENERATION FORECAST V3 FINAL AUDIT")
    print("=" * 70)

    if not FOLDER.exists():
        raise FileNotFoundError(
            f"Forecast output directory not found: {FOLDER}"
        )

    datasets = load_datasets()

    audit_data_quality(datasets)

    audit_key_uniqueness(datasets)

    audit_forecast_validity(datasets)

    audit_model_metadata(datasets)

    audit_scenarios(datasets)

    audit_rolling_validation(datasets)

    report = build_report(datasets)

    atomic_write_json(
        report,
        REPORT_FILE,
    )

    passed = sum(
        item["passed"]
        for item in checks
    )

    total = len(checks)

    failed = total - passed

    print("\n" + "=" * 70)
    print("FINAL AUDIT RESULT")
    print("=" * 70)

    print(f"Total checks: {total}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    print(
        f"Pass rate: {passed / total * 100:.2f}%"
        if total
        else "Pass rate: 0%"
    )

    if failed == 0:
        print("\nALL CHECKS PASSED")

    else:
        print("\nINVESTIGATION REQUIRED")

        print("\nFAILED CHECKS:")

        for item in checks:

            if not item["passed"]:
                print(f"- {item['check']}")

    print("\nAUDIT REPORT:")
    print(REPORT_FILE)

    print("\nGENERATION FORECAST FINAL AUDIT COMPLETED.")


if __name__ == "__main__":
    main()
