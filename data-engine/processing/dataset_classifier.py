"""
INFRAWISE — Dataset Classification Engine

Classifies registered datasets using transparent,
rule-based path and metadata analysis.

Classification is provisional and does not establish
dataset authority, quality, or production suitability.
"""

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd


# ---------------------------------------------------------
# PATHS
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

CATALOG = (
    ROOT
    / "data/reports/data_access/unified_dataset_catalog.csv"
)

OUTPUT_DIR = (
    ROOT
    / "data/reports/dataset_classification"
)

CLASSIFICATION_METHOD = "PATH_AND_METADATA_RULE_BASED_PROVISIONAL"


# ---------------------------------------------------------
# CLASSIFICATION CATEGORIES
# ---------------------------------------------------------

CLASSIFICATION_CATEGORIES = {
    "EXPORTS_AND_DEMOS",
    "METRIC_CONTRACTS",
    "FORECASTS_AND_SCENARIOS",
    "RISK_ANOMALY_AND_ALERTS",
    "RAW_SOURCE_DATA",
    "CLEANED_DATA",
    "DERIVED_ANALYTICS",
    "GEOSPATIAL_DATA",
    "RENEWABLE_ENERGY_DATA",
    "OTHER_PROCESSED_DATA",
}


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

def normalise_path(value: Any) -> str:
    """Normalise a dataset path for classification."""

    if pd.isna(value):
        return ""

    return (
        str(value)
        .strip()
        .replace("\\", "/")
        .lower()
    )


def contains_any(
    text: str,
    keywords: tuple[str, ...]
) -> bool:
    """Check whether a path contains any supplied keyword."""

    return any(
        keyword in text
        for keyword in keywords
    )


# ---------------------------------------------------------
# DATASET CLASSIFICATION
# ---------------------------------------------------------

def classify_dataset(row: pd.Series) -> str:
    """
    Classify a dataset using its relative path and metadata.

    Existing interface is preserved.
    """

    path = normalise_path(
        row.get("relative_path", "")
    )

    domain = str(
        row.get("domain", "")
    ).strip().lower()

    dataset_id = str(
        row.get("dataset_id", "")
    ).strip().lower()

    combined = " ".join([
        path,
        dataset_id,
    ])

    # 1. Exports and demonstrations.
    if contains_any(
        path,
        (
            "exports/",
            "export/",
            "demo/",
            "demonstration/",
        )
    ):
        return "EXPORTS_AND_DEMOS"

    # 2. Metric contracts.
    if contains_any(
        combined,
        (
            "metric_contract",
            "metric-contract",
            "contract_registry",
        )
    ):
        return "METRIC_CONTRACTS"

    # 3. Forecasts and scenarios.
    if contains_any(
        combined,
        (
            "forecast",
            "scenario",
            "projection",
            "prediction",
        )
    ):
        return "FORECASTS_AND_SCENARIOS"

    # 4. Risk, anomaly and alert datasets.
    if contains_any(
        combined,
        (
            "risk",
            "anomaly",
            "alert",
            "incident",
            "warning",
        )
    ):
        return "RISK_ANOMALY_AND_ALERTS"

    # 5. Geospatial datasets.
    if contains_any(
        combined,
        (
            "geospatial",
            "geographic",
            "spatial",
            "region_boundary",
            "coordinates",
        )
    ):
        return "GEOSPATIAL_DATA"

    # 6. Renewable energy datasets.
    if contains_any(
        combined,
        (
            "renewable",
            "solar",
            "wind",
            "hydro",
            "clean_energy",
        )
    ):
        return "RENEWABLE_ENERGY_DATA"

    # 7. Raw source datasets.
    if contains_any(
        path,
        (
            "raw/",
            "source/",
            "sources/",
            "original/",
            "downloads/",
        )
    ):
        return "RAW_SOURCE_DATA"

    # 8. Cleaned and standardised datasets.
    if contains_any(
        combined,
        (
            "cleaned",
            "standardised",
            "standardized",
            "normalised",
            "normalized",
            "processed_clean",
        )
    ):
        return "CLEANED_DATA"

    # 9. Derived analytical datasets.
    if contains_any(
        combined,
        (
            "analytics",
            "summary",
            "trend",
            "seasonality",
            "insights",
            "reliability",
            "carbon_intensity",
            "energy_transition",
            "generation_analysis",
            "demand_analysis",
        )
    ):
        return "DERIVED_ANALYTICS"

    # 10. Domain-aware fallback.
    if domain in {
        "analytics",
        "analysis",
        "research",
    }:
        return "DERIVED_ANALYTICS"

    return "OTHER_PROCESSED_DATA"


# ---------------------------------------------------------
# CATALOG VALIDATION
# ---------------------------------------------------------

def validate_catalog(
    df: pd.DataFrame
) -> dict[str, Any]:
    """Validate the unified dataset catalog."""

    required = {
        "dataset_id",
        "relative_path",
        "domain",
        "format",
    }

    missing_columns = sorted(
        required - set(df.columns)
    )

    if missing_columns:
        raise ValueError(
            "Catalog missing required columns: "
            f"{missing_columns}"
        )

    empty_ids = int(
        df["dataset_id"]
        .isna()
        .sum()
    )

    empty_paths = int(
        df["relative_path"]
        .isna()
        .sum()
    )

    duplicate_ids = int(
        df["dataset_id"]
        .duplicated()
        .sum()
    )

    return {
        "valid": (
            empty_ids == 0
            and empty_paths == 0
        ),
        "total_records": int(len(df)),
        "empty_dataset_ids": empty_ids,
        "empty_relative_paths": empty_paths,
        "duplicate_dataset_ids": duplicate_ids,
        "missing_columns": missing_columns,
    }


# ---------------------------------------------------------
# CLASSIFICATION SUMMARY
# ---------------------------------------------------------

def build_classification_summary(
    df: pd.DataFrame,
    validation: dict[str, Any]
) -> dict[str, Any]:
    """Build a structured classification report."""

    classification_counts = {
        str(key): int(value)
        for key, value in (
            df["dataset_class"]
            .value_counts(dropna=False)
            .items()
        )
    }

    domain_counts = {
        str(key): int(value)
        for key, value in (
            df["domain"]
            .fillna("UNKNOWN")
            .value_counts()
            .items()
        )
    }

    format_counts = {
        str(key): int(value)
        for key, value in (
            df["format"]
            .fillna("UNKNOWN")
            .value_counts()
            .items()
        )
    }

    duplicate_records = df[
        df["dataset_id"].duplicated(
            keep=False
        )
    ]

    return {
        "platform": "INFRAWISE",
        "report": "DATASET_CLASSIFICATION",
        "classification_method": CLASSIFICATION_METHOD,
        "total_datasets": int(len(df)),
        "unique_dataset_ids": int(
            df["dataset_id"].nunique()
        ),
        "duplicate_dataset_ids": int(
            df["dataset_id"].duplicated().sum()
        ),
        "classification_counts": classification_counts,
        "domain_counts": domain_counts,
        "format_counts": format_counts,
        "validation": validation,
        "duplicate_dataset_records": (
            duplicate_records["dataset_id"]
            .astype(str)
            .drop_duplicates()
            .tolist()
        ),
        "unclassified_records": int(
            (
                df["dataset_class"]
                == "OTHER_PROCESSED_DATA"
            ).sum()
        ),
        "limitations": [
            "Classification uses file paths and catalog metadata.",
            "Dataset contents are not semantically inspected.",
            "Classification does not establish source authority.",
            "Classification does not establish data quality.",
            "Manual review is required before production use.",
        ],
    }


# ---------------------------------------------------------
# ATOMIC EXPORT
# ---------------------------------------------------------

def save_csv_atomic(
    df: pd.DataFrame,
    output_path: Path
) -> None:
    """Write CSV through a temporary file."""

    temporary_path = output_path.with_name(
        f".{output_path.stem}.temporary.csv"
    )

    try:
        df.to_csv(
            temporary_path,
            index=False
        )

        os.replace(
            temporary_path,
            output_path
        )

    except Exception:

        if temporary_path.exists():
            temporary_path.unlink()

        raise


def save_json_atomic(
    data: dict[str, Any],
    output_path: Path
) -> None:
    """Write JSON through a temporary file."""

    temporary_path = output_path.with_name(
        f".{output_path.stem}.temporary.json"
    )

    try:
        with open(
            temporary_path,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                data,
                file,
                indent=4,
                ensure_ascii=False,
                default=str
            )

        os.replace(
            temporary_path,
            output_path
        )

    except Exception:

        if temporary_path.exists():
            temporary_path.unlink()

        raise


# ---------------------------------------------------------
# MAIN EXECUTION
# ---------------------------------------------------------

def main():

    print("\nINFRAWISE | DATASET CLASSIFICATION")
    print("=" * 60)

    if not CATALOG.exists():
        raise FileNotFoundError(
            f"Dataset catalog not found: {CATALOG}"
        )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Load unified catalog.
    df = pd.read_csv(
        CATALOG,
        low_memory=False
    )

    if df.empty:
        raise ValueError(
            "Dataset catalog contains no records."
        )

    # Validate catalog structure.
    validation = validate_catalog(df)

    if not validation["valid"]:
        raise ValueError(
            f"Catalog validation failed: {validation}"
        )

    # Apply classification.
    df["dataset_class"] = df.apply(
        classify_dataset,
        axis=1
    )

    df["classification_method"] = (
        CLASSIFICATION_METHOD
    )

    # Build summary.
    summary = build_classification_summary(
        df,
        validation
    )

    # Output paths.
    output_csv = (
        OUTPUT_DIR
        / "dataset_classification.csv"
    )

    output_json = (
        OUTPUT_DIR
        / "dataset_classification_summary.json"
    )

    # Save results.
    save_csv_atomic(
        df,
        output_csv
    )

    save_json_atomic(
        summary,
        output_json
    )

    # Display report.
    print("\nCATALOG VALIDATION")
    print("-" * 60)

    for key, value in validation.items():
        print(f"{key}: {value}")

    print("\nCLASSIFICATION COUNTS")
    print("-" * 60)

    print(
        df["dataset_class"]
        .value_counts()
        .to_string()
    )

    print("\nDOMAIN COUNTS")
    print("-" * 60)

    print(
        df["domain"]
        .fillna("UNKNOWN")
        .value_counts()
        .to_string()
    )

    print("\nOUTPUT FILES")
    print("-" * 60)

    print(output_csv)
    print(output_json)

    print("\nDATASET CLASSIFICATION COMPLETED")


if __name__ == "__main__":
    main()