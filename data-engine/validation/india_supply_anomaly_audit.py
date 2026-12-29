
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import tempfile

import numpy as np
import pandas as pd


# ============================================================
# INFRAWISE | INDIA SUPPLY ANOMALY AUDIT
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

OUTPUT_DIR = ROOT / "data" / "processed" / "india" / "demand_supply"

ANOMALY_OUTPUT = OUTPUT_DIR / "india_supply_anomaly_register.csv"
REPORT_OUTPUT = OUTPUT_DIR / "india_supply_anomaly_audit.json"

MODULE_VERSION = "2.0.0"

REQUIRED_COLUMNS = [
    "energy_requirement",
    "energy_supplied",
    "energy_not_supplied",
    "peak_demand",
    "peak_met",
    "peak_not_met",
]

RECONCILIATION_TOLERANCE = 1.0


# ============================================================
# ATOMIC EXPORT HELPERS
# ============================================================

def atomic_write_csv(dataframe, output_path):
    output_path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".tmp",
            prefix=f".{output_path.stem}_",
            dir=output_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)

            dataframe.to_csv(
                temporary_file,
                index=False,
            )

        os.replace(temporary_path, output_path)

    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def atomic_write_json(data, output_path):
    output_path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".tmp",
            prefix=f".{output_path.stem}_",
            dir=output_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)

            json.dump(
                data,
                temporary_file,
                indent=4,
                ensure_ascii=False,
                allow_nan=False,
            )

        os.replace(temporary_path, output_path)

    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


# ============================================================
# DATA VALIDATION
# ============================================================

def load_data():
    if not INPUT.exists():
        raise FileNotFoundError(
            f"Required input dataset not found: {INPUT}"
        )

    if INPUT.stat().st_size == 0:
        raise ValueError("Input dataset is empty.")

    dataframe = pd.read_csv(INPUT)

    if dataframe.empty:
        raise ValueError("Input dataset contains no records.")

    dataframe.columns = (
        dataframe.columns.astype(str)
        .str.strip()
        .str.lower()
    )

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    return dataframe


def prepare_data(dataframe):
    result = dataframe.copy()

    conversion_audit = {}

    for column in REQUIRED_COLUMNS:
        original = result[column]

        converted = pd.to_numeric(
            original,
            errors="coerce",
        )

        conversion_audit[column] = {
            "invalid_numeric_values": int(
                (original.notna() & converted.isna()).sum()
            ),
            "missing_values": int(
                original.isna().sum()
            ),
            "infinite_values": int(
                np.isinf(converted.to_numpy(dtype=float, na_value=np.nan))
                .sum()
            ),
        }

        converted = converted.replace(
            [np.inf, -np.inf],
            np.nan,
        )

        result[column] = converted

    return result, conversion_audit


# ============================================================
# ANOMALY DETECTION
# ============================================================

def detect_anomalies(dataframe):
    result = dataframe.copy()

    result["peak_not_met_negative_flag"] = (
        result["peak_not_met"] < 0
    ).fillna(False)

    result["peak_met_exceeds_demand_flag"] = (
        result["peak_met"] > result["peak_demand"]
    ).fillna(False)

    result["energy_not_supplied_negative_flag"] = (
        result["energy_not_supplied"] < 0
    ).fillna(False)

    result["energy_supplied_exceeds_requirement_flag"] = (
        result["energy_supplied"] > result["energy_requirement"]
    ).fillna(False)

    result["peak_demand_negative_flag"] = (
        result["peak_demand"] < 0
    ).fillna(False)

    result["energy_requirement_negative_flag"] = (
        result["energy_requirement"] < 0
    ).fillna(False)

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

    result["energy_balance_outside_tolerance_flag"] = (
        result["energy_balance_difference"].abs()
        > RECONCILIATION_TOLERANCE
    ).fillna(False)

    result["peak_balance_outside_tolerance_flag"] = (
        result["peak_balance_difference"].abs()
        > RECONCILIATION_TOLERANCE
    ).fillna(False)

    result["missing_required_metric_flag"] = (
        result[REQUIRED_COLUMNS].isna().any(axis=1)
    )

    flag_columns = [
        column
        for column in result.columns
        if column.endswith("_flag")
    ]

    result["anomaly_count"] = (
        result[flag_columns].sum(axis=1)
    )

    result["anomaly_types"] = result.apply(
        lambda row: "; ".join(
            column.replace("_flag", "").upper()
            for column in flag_columns
            if bool(row[column])
        ),
        axis=1,
    )

    result["investigation_status"] = np.where(
        result["anomaly_count"] > 0,
        "REQUIRES_SOURCE_VERIFICATION",
        "NO_FLAGGED_ISSUES",
    )

    return result


# ============================================================
# REPORT GENERATION
# ============================================================

def build_report(
    original,
    audited,
    conversion_audit,
):
    flag_columns = [
        column
        for column in audited.columns
        if column.endswith("_flag")
    ]

    flag_counts = {
        column: int(audited[column].sum())
        for column in flag_columns
    }

    anomaly_mask = audited["anomaly_count"] > 0

    complete_energy = (
        audited[
            [
                "energy_requirement",
                "energy_supplied",
                "energy_not_supplied",
            ]
        ].notna().all(axis=1)
    )

    complete_peak = (
        audited[
            [
                "peak_demand",
                "peak_met",
                "peak_not_met",
            ]
        ].notna().all(axis=1)
    )

    return {
        "project": "INFRAWISE",
        "module": "INDIA_SUPPLY_ANOMALY_AUDIT",
        "module_version": MODULE_VERSION,
        "dataset": "India Power Supply Position",
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "input_file": str(INPUT.relative_to(ROOT)),
        "records_scanned": int(len(original)),

        "anomaly_records": int(anomaly_mask.sum()),
        "records_without_flagged_issues": int(
            (~anomaly_mask).sum()
        ),

        "anomaly_flag_counts": flag_counts,

        "reconciliation": {
            "tolerance": RECONCILIATION_TOLERANCE,
            "energy_records_evaluable": int(
                complete_energy.sum()
            ),
            "peak_records_evaluable": int(
                complete_peak.sum()
            ),
            "energy_balance_outside_tolerance": int(
                audited[
                    "energy_balance_outside_tolerance_flag"
                ].sum()
            ),
            "peak_balance_outside_tolerance": int(
                audited[
                    "peak_balance_outside_tolerance_flag"
                ].sum()
            ),
        },

        "numeric_conversion_audit": conversion_audit,

        "data_quality": {
            "records_with_missing_required_metrics": int(
                audited["missing_required_metric_flag"].sum()
            ),
            "original_rows_preserved": True,
            "original_values_modified": False,
        },

        "methodology": {
            "energy_balance": (
                "Energy requirement minus energy supplied "
                "minus energy not supplied."
            ),
            "peak_balance": (
                "Peak demand minus peak met "
                "minus peak not met."
            ),
            "tolerance": RECONCILIATION_TOLERANCE,
            "automatic_corrections": False,
            "negative_values_are_retained": True,
        },

        "limitations": [
            "An anomaly flag indicates a value requiring investigation, not confirmed error.",
            "Reconciliation tolerance is a provisional absolute threshold.",
            "Source units and aggregation conventions must be verified.",
            "Missing values are not automatically imputed.",
            "No original observations are automatically corrected or deleted.",
        ],

        "outputs": [
            ANOMALY_OUTPUT.name,
            REPORT_OUTPUT.name,
        ],

        "status": "INVESTIGATION_REGISTER_CREATED",
    }


# ============================================================
# MAIN
# ============================================================

def main():
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("\nINFRAWISE | INDIA SUPPLY ANOMALY AUDIT")
    print("=" * 55)

    original = load_data()

    prepared, conversion_audit = prepare_data(
        original
    )

    audited = detect_anomalies(prepared)

    anomalies = audited.loc[
        audited["anomaly_count"] > 0
    ].copy()

    report = build_report(
        original,
        audited,
        conversion_audit,
    )

    atomic_write_csv(
        anomalies,
        ANOMALY_OUTPUT,
    )

    atomic_write_json(
        report,
        REPORT_OUTPUT,
    )

    print("\nAUDIT SUMMARY")
    print("-" * 55)
    print(json.dumps(report, indent=4))

    print("\nANOMALY REGISTER")
    print("-" * 55)

    if anomalies.empty:
        print("No flagged records found.")
    else:
        print(
            anomalies[
                [
                    "anomaly_count",
                    "anomaly_types",
                    "investigation_status",
                ]
            ].head(20).to_string(index=False)
        )

    print("\nSUPPLY ANOMALY AUDIT COMPLETED")


if __name__ == "__main__":
    main()
