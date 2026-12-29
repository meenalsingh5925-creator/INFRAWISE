
"""
INFRAWISE — Geospatial Infrastructure Processor
================================================

Prepares electricity infrastructure location records
for geographic analysis, mapping and spatial reporting.

Expected columns:
asset_id, asset_name, country, region, latitude, longitude

Optional columns:
asset_type, capacity, status, source, installation_year

Outputs:
- Cleaned geospatial records
- Regional geographic summaries
- Geographic bounds
- GeoJSON FeatureCollection
- Coordinate quality report

Important:
This module does not create or infer real asset coordinates.
Only supplied and validated coordinates are mapped.
"""

from __future__ import annotations

import json
import hashlib

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "geospatial"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

REQUIRED_COLUMNS = [
    "asset_id",
    "asset_name",
    "country",
    "region",
    "latitude",
    "longitude",
]

OPTIONAL_COLUMNS = [
    "asset_type",
    "capacity",
    "status",
    "source",
    "installation_year",
]

EARTH_RADIUS_KM = 6371.0088


# ============================================================
# GENERAL HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return a timezone-aware UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def atomic_write_json(
    data: dict,
    output_path: Path,
) -> None:
    """Write JSON atomically."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = output_path.with_name(
        output_path.name + ".tmp"
    )

    with temporary_path.open(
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

    temporary_path.replace(
        output_path
    )


def atomic_write_csv(
    df: pd.DataFrame,
    output_path: Path,
) -> None:
    """Write CSV atomically."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = output_path.with_name(
        output_path.name + ".tmp"
    )

    df.to_csv(
        temporary_path,
        index=False,
    )

    temporary_path.replace(
        output_path
    )


def dataframe_hash(
    df: pd.DataFrame,
) -> str:
    """Calculate a SHA256 fingerprint of a DataFrame."""

    content = df.to_csv(
        index=False
    ).encode("utf-8")

    return hashlib.sha256(
        content
    ).hexdigest()


# ============================================================
# VALIDATION
# ============================================================

def validate_geospatial_data(
    df: pd.DataFrame,
) -> dict:
    """
    Validate geographic infrastructure records.

    Does not modify the input DataFrame.

    Returns a validation report when valid.
    Raises ValueError when required records are invalid.
    """

    if not isinstance(
        df,
        pd.DataFrame,
    ):
        raise TypeError(
            "Input must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Geospatial dataset is empty."
        )

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing columns: {missing}"
        )

    errors = []

    # --------------------------------------------------------
    # Identifier and text validation
    # --------------------------------------------------------

    for column in [
        "asset_id",
        "asset_name",
        "country",
        "region",
    ]:

        values = (
            df[column]
            .astype("string")
            .str.strip()
        )

        invalid = (
            values.isna()
            | values.eq("").fillna(True)
        )

        if invalid.any():

            errors.append({
                "column": column,
                "issue": "MISSING_OR_BLANK",
                "count": int(invalid.sum()),
            })

    # --------------------------------------------------------
    # Coordinate validation
    # --------------------------------------------------------

    latitude = pd.to_numeric(
        df["latitude"],
        errors="coerce",
    )

    longitude = pd.to_numeric(
        df["longitude"],
        errors="coerce",
    )

    invalid_latitude = (
        latitude.isna()
        | ~np.isfinite(
            latitude.fillna(0).to_numpy(
                dtype=float
            )
        )
        | ~latitude.between(
            -90,
            90,
        )
    )

    invalid_longitude = (
        longitude.isna()
        | ~np.isfinite(
            longitude.fillna(0).to_numpy(
                dtype=float
            )
        )
        | ~longitude.between(
            -180,
            180,
        )
    )

    if invalid_latitude.any():

        errors.append({
            "column": "latitude",
            "issue": "INVALID_COORDINATES",
            "count": int(
                invalid_latitude.sum()
            ),
        })

    if invalid_longitude.any():

        errors.append({
            "column": "longitude",
            "issue": "INVALID_COORDINATES",
            "count": int(
                invalid_longitude.sum()
            ),
        })

    # --------------------------------------------------------
    # Duplicate identifier validation
    # --------------------------------------------------------

    identifiers = (
        df["asset_id"]
        .astype("string")
        .str.strip()
    )

    duplicate_ids = identifiers.duplicated(
        keep=False
    )

    if duplicate_ids.any():

        errors.append({
            "column": "asset_id",
            "issue": "DUPLICATE_IDENTIFIERS",
            "count": int(
                duplicate_ids.sum()
            ),
        })

    # --------------------------------------------------------
    # Optional capacity validation
    # --------------------------------------------------------

    if "capacity" in df.columns:

        capacity = pd.to_numeric(
            df["capacity"],
            errors="coerce",
        )

        invalid_capacity = (
            capacity.notna()
            & (
                ~np.isfinite(
                    capacity.fillna(0).to_numpy(
                        dtype=float
                    )
                )
                | capacity.lt(0)
            )
        )

        if invalid_capacity.any():

            errors.append({
                "column": "capacity",
                "issue": "INVALID_CAPACITY",
                "count": int(
                    invalid_capacity.sum()
                ),
            })

    # --------------------------------------------------------
    # Optional installation year validation
    # --------------------------------------------------------

    if "installation_year" in df.columns:

        years = pd.to_numeric(
            df["installation_year"],
            errors="coerce",
        )

        invalid_years = (
            years.notna()
            & (
                ~np.isfinite(
                    years.fillna(0).to_numpy(
                        dtype=float
                    )
                )
                | (years % 1 != 0)
            )
        )

        if invalid_years.any():

            errors.append({
                "column": "installation_year",
                "issue": "INVALID_YEAR",
                "count": int(
                    invalid_years.sum()
                ),
            })

    if errors:

        raise ValueError(
            "Geospatial validation failed: "
            + json.dumps(errors)
        )

    return {
        "status": "VALID",
        "records_checked": int(len(df)),
        "required_columns": REQUIRED_COLUMNS.copy(),
        "optional_columns_present": [
            column
            for column in OPTIONAL_COLUMNS
            if column in df.columns
        ],
        "validated_at": utc_timestamp(),
    }


# ============================================================
# DATA PREPARATION
# ============================================================

def prepare_geospatial_data(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Clean and prepare infrastructure coordinates."""

    data = df.copy()

    validate_geospatial_data(
        data
    )

    # Normalize identifiers and text.
    for column in [
        "asset_id",
        "asset_name",
        "country",
        "region",
    ]:

        data[column] = (
            data[column]
            .astype(str)
            .str.strip()
        )

    # Coordinates.
    data["latitude"] = pd.to_numeric(
        data["latitude"],
        errors="raise",
    ).astype(float)

    data["longitude"] = pd.to_numeric(
        data["longitude"],
        errors="raise",
    ).astype(float)

    # Optional capacity.
    if "capacity" in data.columns:

        data["capacity"] = pd.to_numeric(
            data["capacity"],
            errors="coerce",
        )

    # Optional installation year.
    if "installation_year" in data.columns:

        data["installation_year"] = pd.to_numeric(
            data["installation_year"],
            errors="coerce",
        )

    data["coordinate_status"] = "VALID"

    data["map_location"] = (
        data["latitude"].round(6).astype(str)
        + ", "
        + data["longitude"].round(6).astype(str)
    )

    data["latitude_rounded"] = (
        data["latitude"].round(6)
    )

    data["longitude_rounded"] = (
        data["longitude"].round(6)
    )

    data["country_region"] = (
        data["country"]
        + " | "
        + data["region"]
    )

    return data.reset_index(
        drop=True
    )


# ============================================================
# GEOGRAPHIC BOUNDS
# ============================================================

def calculate_geographic_bounds(
    df: pd.DataFrame,
) -> dict:
    """Calculate the geographic extent of the records."""

    if df.empty:
        raise ValueError(
            "Cannot calculate bounds for empty data."
        )

    required = [
        "latitude",
        "longitude",
    ]

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing coordinate columns: {missing}"
        )

    latitude = pd.to_numeric(
        df["latitude"],
        errors="coerce",
    )

    longitude = pd.to_numeric(
        df["longitude"],
        errors="coerce",
    )

    valid = (
        latitude.notna()
        & longitude.notna()
        & latitude.between(-90, 90)
        & longitude.between(-180, 180)
    )

    if not valid.any():
        raise ValueError(
            "No valid geographic coordinates found."
        )

    latitude = latitude[valid]
    longitude = longitude[valid]

    return {
        "minimum_latitude": float(
            latitude.min()
        ),
        "maximum_latitude": float(
            latitude.max()
        ),
        "minimum_longitude": float(
            longitude.min()
        ),
        "maximum_longitude": float(
            longitude.max()
        ),
        "asset_count": int(
            valid.sum()
        ),
        "invalid_coordinate_count": int(
            (~valid).sum()
        ),
    }


# ============================================================
# REGIONAL GEOGRAPHIC SUMMARY
# ============================================================

def calculate_regional_summary(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Generate country and regional infrastructure summaries."""

    required = [
        "country",
        "region",
        "asset_id",
        "latitude",
        "longitude",
    ]

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing regional summary columns: {missing}"
        )

    data = df.copy()

    aggregations = {
        "asset_count": (
            "asset_id",
            "count",
        ),
        "average_latitude": (
            "latitude",
            "mean",
        ),
        "average_longitude": (
            "longitude",
            "mean",
        ),
        "minimum_latitude": (
            "latitude",
            "min",
        ),
        "maximum_latitude": (
            "latitude",
            "max",
        ),
        "minimum_longitude": (
            "longitude",
            "min",
        ),
        "maximum_longitude": (
            "longitude",
            "max",
        ),
    }

    if "capacity" in data.columns:

        data["capacity"] = pd.to_numeric(
            data["capacity"],
            errors="coerce",
        )

        aggregations["total_capacity"] = (
            "capacity",
            "sum",
        )

    return (
        data
        .groupby(
            [
                "country",
                "region",
            ],
            dropna=False,
        )
        .agg(**aggregations)
        .reset_index()
        .sort_values(
            [
                "country",
                "region",
            ]
        )
        .reset_index(drop=True)
    )


# ============================================================
# HAVERSINE DISTANCE
# ============================================================

def calculate_distance_km(
    latitude_1: float,
    longitude_1: float,
    latitude_2: float,
    longitude_2: float,
) -> float:
    """Calculate great-circle distance between two coordinates."""

    coordinates = [
        latitude_1,
        longitude_1,
        latitude_2,
        longitude_2,
    ]

    if not np.isfinite(
        coordinates
    ).all():
        raise ValueError(
            "Coordinates must be finite."
        )

    if not -90 <= latitude_1 <= 90:
        raise ValueError(
            "First latitude is invalid."
        )

    if not -90 <= latitude_2 <= 90:
        raise ValueError(
            "Second latitude is invalid."
        )

    if not -180 <= longitude_1 <= 180:
        raise ValueError(
            "First longitude is invalid."
        )

    if not -180 <= longitude_2 <= 180:
        raise ValueError(
            "Second longitude is invalid."
        )

    lat1 = np.radians(
        latitude_1
    )

    lat2 = np.radians(
        latitude_2
    )

    delta_lat = np.radians(
        latitude_2 - latitude_1
    )

    delta_lon = np.radians(
        longitude_2 - longitude_1
    )

    a = (
        np.sin(delta_lat / 2) ** 2
        + np.cos(lat1)
        * np.cos(lat2)
        * np.sin(delta_lon / 2) ** 2
    )

    a = np.clip(
        a,
        0,
        1,
    )

    distance = (
        2
        * EARTH_RADIUS_KM
        * np.arcsin(
            np.sqrt(a)
        )
    )

    return float(distance)


def calculate_distance_from_reference(
    df: pd.DataFrame,
    reference_latitude: float,
    reference_longitude: float,
) -> pd.DataFrame:
    """Calculate distance from a reference location for each asset."""

    data = df.copy()

    if not {
        "latitude",
        "longitude",
    }.issubset(data.columns):
        raise ValueError(
            "Latitude and longitude columns are required."
        )

    data["distance_from_reference_km"] = [
        calculate_distance_km(
            float(latitude),
            float(longitude),
            reference_latitude,
            reference_longitude,
        )
        for latitude, longitude in zip(
            data["latitude"],
            data["longitude"],
        )
    ]

    return data


# ============================================================
# GEOJSON GENERATION
# ============================================================

def generate_geojson(
    df: pd.DataFrame,
) -> dict:
    """Convert infrastructure records into GeoJSON."""

    required = [
        "asset_id",
        "asset_name",
        "country",
        "region",
        "latitude",
        "longitude",
    ]

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing GeoJSON columns: {missing}"
        )

    features = []

    for _, row in df.iterrows():

        properties = {}

        for column in df.columns:

            if column in [
                "latitude",
                "longitude",
            ]:
                continue

            value = row[column]

            if pd.isna(value):
                properties[column] = None

            elif isinstance(
                value,
                np.generic,
            ):
                properties[column] = value.item()

            else:
                properties[column] = value

        feature = {
            "type": "Feature",

            "geometry": {
                "type": "Point",

                # GeoJSON order is longitude, latitude.
                "coordinates": [
                    float(row["longitude"]),
                    float(row["latitude"]),
                ],
            },

            "properties": properties,
        }

        features.append(
            feature
        )

    return {
        "type": "FeatureCollection",
        "features": features,
    }


# ============================================================
# DATA QUALITY REPORT
# ============================================================

def generate_geospatial_quality_report(
    df: pd.DataFrame,
) -> dict:
    """Generate coordinate and infrastructure data quality metrics."""

    if not isinstance(
        df,
        pd.DataFrame,
    ):
        raise TypeError(
            "Input must be a DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Cannot generate a report for empty data."
        )

    latitude = pd.to_numeric(
        df["latitude"],
        errors="coerce",
    )

    longitude = pd.to_numeric(
        df["longitude"],
        errors="coerce",
    )

    valid_coordinates = (
        latitude.notna()
        & longitude.notna()
        & latitude.between(-90, 90)
        & longitude.between(-180, 180)
    )

    valid_count = int(
        valid_coordinates.sum()
    )

    total_count = int(
        len(df)
    )

    duplicate_ids = (
        df["asset_id"]
        .astype(str)
        .str.strip()
        .duplicated(keep=False)
    )

    report = {
        "generated_at": utc_timestamp(),

        "total_records": total_count,

        "valid_coordinates": valid_count,

        "invalid_coordinates": (
            total_count - valid_count
        ),

        "coordinate_validity_pct": (
            round(
                valid_count / total_count * 100,
                2,
            )
            if total_count
            else 0.0
        ),

        "duplicate_asset_ids": int(
            duplicate_ids.sum()
        ),

        "unique_countries": int(
            df["country"].nunique()
        ),

        "unique_regions": int(
            df["region"].nunique()
        ),

        "unique_asset_types": (
            int(
                df["asset_type"].nunique()
            )
            if "asset_type" in df.columns
            else None
        ),

        "capacity_available": (
            "capacity" in df.columns
        ),

        "coordinate_reference": (
            "Latitude/longitude supplied by source dataset; "
            "coordinate reference system assumed WGS84 "
            "for GeoJSON output."
        ),
    }

    if valid_count > 0:

        report["geographic_bounds"] = (
            calculate_geographic_bounds(
                df
            )
        )

    return report


# ============================================================
# EXPORT MANAGER
# ============================================================

def export_geospatial_data(
    df: pd.DataFrame,
    output_dir: Path = OUTPUT_DIR,
    filename_prefix: str = "infrastructure_geospatial",
) -> dict:
    """Export prepared geospatial data and reports."""

    if df.empty:
        raise ValueError(
            "Cannot export an empty geospatial dataset."
        )

    output_dir = Path(
        output_dir
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    prepared = prepare_geospatial_data(
        df
    )

    regional_summary = calculate_regional_summary(
        prepared
    )

    bounds = calculate_geographic_bounds(
        prepared
    )

    quality_report = generate_geospatial_quality_report(
        prepared
    )

    geojson = generate_geojson(
        prepared
    )

    outputs = {
        "cleaned_csv": (
            output_dir
            / f"{filename_prefix}_cleaned.csv"
        ),

        "regional_summary_csv": (
            output_dir
            / f"{filename_prefix}_regional_summary.csv"
        ),

        "geojson": (
            output_dir
            / f"{filename_prefix}.geojson"
        ),

        "bounds_json": (
            output_dir
            / f"{filename_prefix}_bounds.json"
        ),

        "quality_report_json": (
            output_dir
            / f"{filename_prefix}_quality_report.json"
        ),
    }

    atomic_write_csv(
        prepared,
        outputs["cleaned_csv"],
    )

    atomic_write_csv(
        regional_summary,
        outputs["regional_summary_csv"],
    )

    atomic_write_json(
        geojson,
        outputs["geojson"],
    )

    atomic_write_json(
        bounds,
        outputs["bounds_json"],
    )

    atomic_write_json(
        quality_report,
        outputs["quality_report_json"],
    )

    return {
        "status": "SUCCESS",

        "records_exported": len(prepared),

        "regional_groups": len(
            regional_summary
        ),

        "input_sha256": dataframe_hash(
            df
        ),

        "outputs": {
            key: str(path)
            for key, path in outputs.items()
        },

        "generated_at": utc_timestamp(),
    }


# ============================================================
# DISPLAY REPORT
# ============================================================

def display_geospatial_report(
    df: pd.DataFrame,
) -> None:
    """Display a geographic data summary."""

    bounds = calculate_geographic_bounds(
        df
    )

    quality = generate_geospatial_quality_report(
        df
    )

    print(
        "\nINFRAWISE — GEOSPATIAL DATA REPORT"
    )

    print(
        "=" * 60
    )

    print("\nGEOGRAPHIC BOUNDS")

    for key, value in bounds.items():
        print(
            f"{key}: {value}"
        )

    print("\nDATA QUALITY")

    for key, value in quality.items():

        if key == "geographic_bounds":
            continue

        print(
            f"{key}: {value}"
        )

    display_columns = [
        column
        for column in [
            "asset_id",
            "asset_name",
            "country",
            "region",
            "map_location",
        ]
        if column in df.columns
    ]

    print("\nINFRASTRUCTURE RECORDS")

    print(
        df[display_columns].to_string(
            index=False
        )
    )

    print("\nREGIONAL SUMMARY")

    print(
        calculate_regional_summary(
            df
        ).to_string(
            index=False
        )
    )


# ============================================================
# DEMONSTRATION
# ============================================================

def run_demo() -> None:
    """Run using illustrative infrastructure locations."""

    sample = pd.DataFrame({
        "asset_id": [
            "GRID-001",
            "GRID-002",
            "GRID-003",
        ],

        "asset_name": [
            "Sample Power Station",
            "Sample Substation",
            "Sample Transmission Asset",
        ],

        "country": [
            "India",
            "India",
            "India",
        ],

        "region": [
            "Uttar Pradesh",
            "Delhi",
            "Maharashtra",
        ],

        "latitude": [
            25.3176,
            28.6139,
            19.0760,
        ],

        "longitude": [
            82.9739,
            77.2090,
            72.8777,
        ],

        "asset_type": [
            "Power Station",
            "Substation",
            "Transmission",
        ],

        "capacity": [
            500,
            250,
            100,
        ],
    })

    prepared = prepare_geospatial_data(
        sample
    )

    display_geospatial_report(
        prepared
    )

    export_result = export_geospatial_data(
        prepared,
        output_dir=(
            OUTPUT_DIR / "demo"
        ),
        filename_prefix="sample_infrastructure",
    )

    print("\nEXPORT SUMMARY")

    print(
        json.dumps(
            export_result,
            indent=4,
        )
    )

    print("\nSynthetic demonstration completed.")

    print(
        "Locations are illustrative, not verified asset locations."
    )


if __name__ == "__main__":
    run_demo()
