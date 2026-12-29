
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import re
import tempfile

import pandas as pd


# ============================================================
# INFRAWISE | DOWNSTREAM SCHEMA COMPATIBILITY AUDIT
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

DATA_ROOT = BASE_DIR / "data" / "processed"
REPORT_DIR = BASE_DIR / "data" / "reports" / "downstream_integration"

SUPPORTED_FORMATS = {".csv", ".parquet"}
MODULE_VERSION = "2.0.0"

SEMANTIC_GROUPS = {
    "time": [
        "date", "time", "timestamp", "year", "month",
        "period", "datetime",
    ],
    "geography": [
        "country", "area", "region", "state", "district",
        "city", "iso", "location", "latitude", "longitude",
    ],
    "fuel_or_source": [
        "fuel", "source", "electricity_source", "energy_source",
        "category", "generation_type",
    ],
    "generation": [
        "generation", "capacity", "output", "produced",
    ],
    "demand_supply": [
        "demand", "requirement", "supplied", "shortage",
        "not_met", "peak", "consumption",
    ],
    "emissions": [
        "emission", "intensity", "co2", "carbon",
    ],
    "forecast": [
        "forecast", "predicted", "actual", "scenario",
        "confidence", "horizon",
    ],
    "risk_reliability": [
        "risk", "reliability", "anomaly", "score",
        "priority", "failure",
    ],
    "units": [
        "unit", "twh", "mwh", "gwh", "gw", "mw",
        "pct", "percentage",
    ],
}


# ============================================================
# EXPORT HELPERS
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
            dir=output_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            dataframe.to_csv(temporary_file, index=False)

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
# NORMALIZATION
# ============================================================

def normalise(name):
    name = str(name).strip().lower()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")


def semantic_groups(column):
    name = normalise(column)
    matches = []

    for group, keywords in SEMANTIC_GROUPS.items():
        if any(keyword in name for keyword in keywords):
            matches.append(group)

    return matches


# ============================================================
# DATASET READING
# ============================================================

def discover_datasets():
    if not DATA_ROOT.exists():
        raise FileNotFoundError(
            f"Processed data directory not found: {DATA_ROOT}"
        )

    return sorted(
        path
        for path in DATA_ROOT.rglob("*")
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_FORMATS
        and not path.name.startswith(".")
    )


def read_dataset(path):
    suffix = path.suffix.lower()

    if suffix == ".csv":
        return pd.read_csv(
            path,
            low_memory=False,
        )

    if suffix == ".parquet":
        return pd.read_parquet(path)

    raise ValueError(
        f"Unsupported dataset format: {suffix}"
    )


# ============================================================
# SCHEMA INSPECTION
# ============================================================

def inspect_dataset(path):
    relative_path = str(
        path.relative_to(DATA_ROOT)
    )

    result = {
        "file_path": relative_path,
        "format": path.suffix.lower(),
        "file_size_bytes": path.stat().st_size,
        "rows": None,
        "column_count": None,
        "duplicate_column_names": False,
        "duplicate_normalised_names": False,
        "empty_columns": "",
        "schema_status": "NOT_INSPECTED",
        "normalised_columns": [],
        "column_details": [],
        "error": None,
    }

    if result["file_size_bytes"] == 0:
        result["schema_status"] = "EMPTY_FILE"
        result["error"] = "File has zero bytes."
        return result

    dataframe = read_dataset(path)

    original_columns = list(
        map(str, dataframe.columns)
    )

    normalised_columns = [
        normalise(column)
        for column in original_columns
    ]

    duplicate_original = (
        len(original_columns)
        != len(set(original_columns))
    )

    duplicate_normalised = (
        len(normalised_columns)
        != len(set(normalised_columns))
    )

    empty_columns = [
        str(column)
        for column in dataframe.columns
        if dataframe[column].isna().all()
    ]

    result.update({
        "rows": int(len(dataframe)),
        "column_count": int(len(dataframe.columns)),
        "duplicate_column_names": duplicate_original,
        "duplicate_normalised_names": duplicate_normalised,
        "empty_columns": " | ".join(empty_columns),
        "normalised_columns": normalised_columns,
        "schema_status": (
            "REVIEW"
            if duplicate_original or duplicate_normalised
            else "PASS"
        ),
    })

    for original, normalized in zip(
        original_columns,
        normalised_columns,
    ):
        series = dataframe[original]

        result["column_details"].append({
            "file_path": relative_path,
            "column_original": original,
            "column_normalised": normalized,
            "semantic_candidates": " | ".join(
                semantic_groups(original)
            ),
            "dtype": str(series.dtype),
            "missing_count": int(series.isna().sum()),
            "missing_percentage": round(
                float(series.isna().mean() * 100),
                3,
            ),
            "unique_values": int(series.nunique(dropna=True)),
        })

    return result


# ============================================================
# FORMAT COMPARISON
# ============================================================

def compare_formats(dataset_results):
    format_groups = {}

    for result in dataset_results:
        path = Path(result["file_path"])
        stem = str(path.with_suffix(""))

        format_groups.setdefault(
            stem,
            [],
        ).append(result)

    comparisons = []

    for stem, versions in sorted(format_groups.items()):
        if len(versions) < 2:
            continue

        versions = sorted(
            versions,
            key=lambda item: item["format"],
        )

        reference = versions[0]

        for comparison in versions[1:]:
            reference_columns = reference["normalised_columns"]
            comparison_columns = comparison["normalised_columns"]

            reference_set = set(reference_columns)
            comparison_set = set(comparison_columns)

            same_ordered_schema = (
                reference_columns == comparison_columns
            )

            comparisons.append({
                "dataset": stem,
                "reference_format": reference["format"],
                "comparison_format": comparison["format"],
                "reference_column_count": len(reference_columns),
                "comparison_column_count": len(comparison_columns),
                "same_column_count": (
                    len(reference_columns)
                    == len(comparison_columns)
                ),
                "same_normalised_schema": (
                    same_ordered_schema
                ),
                "same_columns_ignoring_order": (
                    reference_set == comparison_set
                ),
                "missing_from_comparison": " | ".join(
                    sorted(reference_set - comparison_set)
                ),
                "extra_in_comparison": " | ".join(
                    sorted(comparison_set - reference_set)
                ),
                "status": (
                    "PASS"
                    if same_ordered_schema
                    else "REVIEW"
                ),
            })

    return comparisons


# ============================================================
# REPORT GENERATION
# ============================================================

def build_summary(
    files,
    dataset_results,
    comparisons,
    failures,
):
    dataset_df = pd.DataFrame(dataset_results)
    comparison_df = pd.DataFrame(comparisons)

    reviewed = sum(
        row["schema_status"] != "PASS"
        for row in dataset_results
    )

    mismatches = sum(
        row["status"] != "PASS"
        for row in comparisons
    )

    inspected = len(dataset_results)

    if failures or reviewed or mismatches:
        overall_status = "INVESTIGATION_REQUIRED"
    else:
        overall_status = "INSPECTION_COMPLETE"

    return {
        "project": "INFRAWISE",
        "audit": "DOWNSTREAM_SCHEMA_COMPATIBILITY_AUDIT",
        "module_version": MODULE_VERSION,
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "files_discovered": len(files),
        "files_inspected": inspected,
        "files_failed": len(failures),

        "datasets_requiring_column_review": int(reviewed),
        "csv_parquet_pairs_compared": len(comparisons),
        "csv_parquet_schema_mismatches": int(mismatches),

        "overall_status": overall_status,

        "schema_rules": {
            "column_normalization": (
                "Lowercase, trim whitespace and replace "
                "non-alphanumeric characters with underscores."
            ),
            "semantic_classification": (
                "Keyword-based candidate classification."
            ),
            "empty_column_policy": (
                "Reported without automatic deletion."
            ),
            "data_modification": False,
        },

        "limitations": [
            "Semantic candidates are not confirmed meanings.",
            "Matching column names do not prove matching units.",
            "Matching schemas do not prove compatible time periods.",
            "Matching schemas do not prove compatible geography.",
            "Matching data types do not prove equivalent definitions.",
            "Missing values are reported but not automatically treated as errors.",
            "CSV and Parquet schema comparison is limited to files sharing a relative stem.",
        ],

        "read_failures": failures,

        "reports_directory": str(
            REPORT_DIR.relative_to(BASE_DIR)
        ),
    }


# ============================================================
# MAIN
# ============================================================

def main():
    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("\nINFRAWISE | SCHEMA COMPATIBILITY AUDIT")
    print("=" * 72)

    files = discover_datasets()

    dataset_results = []
    column_rows = []
    failures = []

    for path in files:
        relative_path = str(
            path.relative_to(DATA_ROOT)
        )

        try:
            result = inspect_dataset(path)
            dataset_results.append(result)

            column_rows.extend(
                result["column_details"]
            )

            print(
                f"[{result['schema_status']}] "
                f"{relative_path} | "
                f"{result['rows']} rows | "
                f"{result['column_count']} columns"
            )

        except Exception as exc:
            failures.append({
                "file_path": relative_path,
                "error": str(exc),
            })

            print(
                f"[FAIL] {relative_path}: {exc}"
            )

    comparisons = compare_formats(
        dataset_results
    )

    dataset_rows = [
        {
            key: value
            for key, value in result.items()
            if key not in {
                "normalised_columns",
                "column_details",
            }
        }
        for result in dataset_results
    ]

    dataset_df = pd.DataFrame(dataset_rows)
    column_df = pd.DataFrame(column_rows)
    comparison_df = pd.DataFrame(comparisons)

    atomic_write_csv(
        dataset_df,
        REPORT_DIR / "dataset_schema_inventory.csv",
    )

    atomic_write_csv(
        column_df,
        REPORT_DIR / "column_semantics_inventory.csv",
    )

    atomic_write_csv(
        comparison_df,
        REPORT_DIR / "csv_parquet_schema_comparison.csv",
    )

    summary = build_summary(
        files,
        dataset_results,
        comparisons,
        failures,
    )

    atomic_write_json(
        summary,
        REPORT_DIR / "schema_compatibility_summary.json",
    )

    print("\n" + "=" * 72)
    print("SCHEMA COMPATIBILITY SUMMARY")
    print("=" * 72)

    print(
        json.dumps(
            {
                "files_discovered": summary["files_discovered"],
                "files_inspected": summary["files_inspected"],
                "files_failed": summary["files_failed"],
                "datasets_requiring_column_review": (
                    summary["datasets_requiring_column_review"]
                ),
                "csv_parquet_pairs_compared": (
                    summary["csv_parquet_pairs_compared"]
                ),
                "csv_parquet_schema_mismatches": (
                    summary["csv_parquet_schema_mismatches"]
                ),
                "overall_status": summary["overall_status"],
            },
            indent=4,
        )
    )

    print("\nReports saved in:")
    print(REPORT_DIR)

    print("\nSCHEMA COMPATIBILITY AUDIT MODULE READY")


if __name__ == "__main__":
    main()
