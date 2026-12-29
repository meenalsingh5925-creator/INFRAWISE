
"""
INFRAWISE — Analytics API
=========================

Provides centralized access to processed India and global
electricity analytics datasets.

Capabilities:
- Analytics API overview
- Dataset catalog
- Domain/category/dataset retrieval
- Pagination
- Dataset metadata
- Column-level statistics
- Catalog statistics
- Secure unified data access
- Consistent API error handling

All datasets are read from data/processed.
"""

from __future__ import annotations

from datetime import datetime, timezone

import json
import math

import numpy as np
import pandas as pd

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)

from processing.unified_data_access import (
    UnifiedDataAccess,
    DatasetNotFoundError,
    AmbiguousDatasetError,
    DatasetAccessError,
)


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/analytics",
    tags=["Analytics"],
)


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = __file__

API_VERSION = "2.0"

DEFAULT_LIMIT = 100

MAX_LIMIT = 1000


# ============================================================
# DATASET REGISTRY
# ============================================================

ANALYTICS_DATASETS = {

    "india": {

        "demand": {

            "annual": (
                "india/demand_analytics/"
                "india_annual_demand_analytics.csv"
            ),

            "monthly": (
                "india/demand_analytics/"
                "india_monthly_demand_analytics.csv"
            ),

            "peak": (
                "india/demand_analytics/"
                "india_peak_demand_analysis.csv"
            ),

            "regional": (
                "india/demand_analytics/"
                "india_regional_demand_summary.csv"
            ),

            "state": (
                "india/demand_analytics/"
                "india_state_demand_summary.csv"
            ),

        },

        "generation": {

            "national": (
                "india/generation_analytics/"
                "india_national_fuel_generation_summary.csv"
            ),

            "state": (
                "india/generation_analytics/"
                "india_state_generation_summary.csv"
            ),

            "ranking": (
                "india/generation_analytics/"
                "india_state_generation_ranking.csv"
            ),

        },

        "supply": {

            "annual": (
                "india/supply_analytics/"
                "india_annual_national_supply_summary.csv"
            ),

            "monthly": (
                "india/supply_analytics/"
                "india_monthly_national_supply_trends.csv"
            ),

        },

        "reliability": {

            "annual": (
                "india/reliability_analytics/"
                "india_annual_reliability_summary.csv"
            ),

            "monthly": (
                "india/reliability_analytics/"
                "india_monthly_reliability_trends.csv"
            ),

            "regional": (
                "india/reliability_analytics/"
                "india_regional_reliability_summary.csv"
            ),

            "state": (
                "india/reliability_analytics/"
                "india_state_reliability_summary.csv"
            ),

            "seasonal": (
                "india/reliability_analytics/"
                "india_seasonal_reliability_summary.csv"
            ),

        },

        "renewable": {

            "fuel": (
                "india/renewable_analytics/"
                "india_fuel_generation_summary.csv"
            ),

            "regional": (
                "india/renewable_analytics/"
                "india_regional_renewable_summary.csv"
            ),

            "state": (
                "india/renewable_analytics/"
                "india_state_renewable_summary.csv"
            ),

            "mix": (
                "india/renewable_analytics/"
                "india_renewable_vs_nonrenewable.csv"
            ),

        },

        "risk": {

            "national": (
                "india/risk_engine/"
                "india_national_monthly_risk.csv"
            ),

            "regional": (
                "india/risk_engine/"
                "india_regional_risk_ranking.csv"
            ),

            "state": (
                "india/risk_engine/"
                "india_state_risk_ranking.csv"
            ),

            "annual": (
                "india/risk_engine/"
                "india_annual_risk_summary.csv"
            ),

            "priority": (
                "india/risk_engine/"
                "india_monthly_risk_priority.csv"
            ),

        },

        "anomaly": {

            "summary": (
                "india/anomaly_detection/"
                "india_anomaly_detection_summary.csv"
            ),

            "national": (
                "india/anomaly_detection/"
                "india_national_time_series_anomalies.csv"
            ),

            "state": (
                "india/anomaly_detection/"
                "india_state_statistical_anomalies.csv"
            ),

            "data_quality": (
                "india/anomaly_detection/"
                "india_data_quality_anomalies.csv"
            ),

            "peak_demand": (
                "india/anomaly_detection/"
                "india_peak_demand_anomalies.csv"
            ),

        },

        "forecast": {

            "supply": (
                "india/forecast_analytics/"
                "india_supply_12_month_forecast.csv"
            ),

            "supply_validation": (
                "india/forecast_analytics/"
                "india_supply_forecast_validation.csv"
            ),

            "generation": (
                "india/generation_forecasting/"
                "india_generation_baseline_forecast.csv"
            ),

            "generation_scenarios": (
                "india/generation_forecasting/"
                "india_generation_scenario_summary.csv"
            ),

            "generation_models": (
                "india/generation_forecasting/"
                "india_generation_selected_models.csv"
            ),

        },

        "seasonality": {

            "monthly": (
                "india/seasonality_analytics/"
                "india_monthly_seasonality.csv"
            ),

            "yearly_patterns": (
                "india/seasonality_analytics/"
                "india_yearly_monthly_supply_patterns.csv"
            ),

            "seasonal_supply": (
                "india/seasonality_analytics/"
                "india_seasonal_supply_summary.csv"
            ),

        },

    },

    "global": {

        "electricity": {

            "indicators": (
                "global/electricity_analytics/"
                "global_country_electricity_indicators.csv"
            ),

            "generation": (
                "global/electricity_analytics/"
                "global_country_generation_trends.csv"
            ),

            "fuel_mix": (
                "global/electricity_analytics/"
                "global_country_detailed_fuel_mix.csv"
            ),

            "emissions": (
                "global/electricity_analytics/"
                "global_country_emissions_trends.csv"
            ),

            "latest_generation": (
                "global/electricity_analytics/"
                "global_latest_country_generation.csv"
            ),

            "coverage": (
                "global/electricity_analytics/"
                "global_country_data_coverage.csv"
            ),

        },

        "carbon_intensity": {

            "countries": (
                "global/carbon_intensity/"
                "global_country_carbon_trends.csv"
            ),

            "india": (
                "global/carbon_intensity/"
                "india_electricity_carbon_trends.csv"
            ),

        },

        "energy_transition": {

            "clean": (
                "global/energy_transition/"
                "global_clean_transition_trends.csv"
            ),

            "fossil": (
                "global/energy_transition/"
                "global_fossil_transition_trends.csv"
            ),

            "renewables": (
                "global/energy_transition/"
                "global_renewables_transition_trends.csv"
            ),

            "india": (
                "global/energy_transition/"
                "india_renewable_transition_trend.csv"
            ),

        },

    },

}


# ============================================================
# UNIFIED DATA ACCESS INITIALIZATION
# ============================================================

try:

    data_access = UnifiedDataAccess()

    DATA_ACCESS_ERROR = None

except Exception as exc:

    data_access = None

    DATA_ACCESS_ERROR = str(exc)


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def get_access() -> UnifiedDataAccess:
    """Return the initialized data access layer."""

    if data_access is None:

        raise HTTPException(
            status_code=503,
            detail=(
                "Analytics data access unavailable: "
                f"{DATA_ACCESS_ERROR}"
            ),
        )

    return data_access


def get_dataset_path(
    domain: str,
    category: str,
    dataset: str,
) -> str:
    """Resolve a dataset through the approved registry."""

    domain_data = ANALYTICS_DATASETS.get(
        domain
    )

    if domain_data is None:

        raise HTTPException(
            status_code=404,
            detail=f"Unknown analytics domain: {domain}",
        )

    category_data = domain_data.get(
        category
    )

    if category_data is None:

        raise HTTPException(
            status_code=404,
            detail=f"Unknown analytics category: {category}",
        )

    dataset_path = category_data.get(
        dataset
    )

    if dataset_path is None:

        raise HTTPException(
            status_code=404,
            detail=f"Unknown analytics dataset: {dataset}",
        )

    return dataset_path


def load_analytics_dataset(
    dataset_path: str,
) -> pd.DataFrame:
    """Load a registered analytics dataset."""

    access = get_access()

    try:

        return access.load_dataset(
            dataset_path
        )

    except DatasetNotFoundError as exc:

        raise HTTPException(
            status_code=404,
            detail=(
                "Processed analytics file not found: "
                f"{dataset_path}"
            ),
        ) from exc

    except AmbiguousDatasetError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except DatasetAccessError as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to load analytics dataset: "
                f"{str(exc)}"
            ),
        ) from exc


def dataframe_records(
    dataframe: pd.DataFrame,
) -> list:
    """Convert DataFrame rows to JSON-safe records."""

    serialized = dataframe.to_json(
        orient="records",
        date_format="iso",
    )

    return json.loads(
        serialized
    )


def column_metadata(
    dataframe: pd.DataFrame,
) -> list:
    """Generate metadata for every DataFrame column."""

    metadata = []

    for column in dataframe.columns:

        series = dataframe[column]

        metadata.append({

            "column": str(column),

            "dtype": str(
                series.dtype
            ),

            "null_count": int(
                series.isna().sum()
            ),

            "non_null_count": int(
                series.notna().sum()
            ),

            "unique_values": int(
                series.nunique(
                    dropna=True
                )
            ),

        })

    return metadata


def get_catalog_records(
    domain: str | None = None,
    category: str | None = None,
) -> list:
    """Build filtered registry records."""

    if domain is not None:

        if domain not in ANALYTICS_DATASETS:

            raise HTTPException(
                status_code=404,
                detail=f"Unknown analytics domain: {domain}",
            )

        selected_domains = {
            domain: ANALYTICS_DATASETS[domain]
        }

    else:

        selected_domains = ANALYTICS_DATASETS

    records = []

    for domain_name, categories in selected_domains.items():

        if category is not None:

            if category not in categories:

                continue

            selected_categories = {
                category: categories[category]
            }

        else:

            selected_categories = categories

        for category_name, datasets in selected_categories.items():

            for dataset_name, dataset_path in datasets.items():

                records.append({

                    "domain": domain_name,

                    "category": category_name,

                    "dataset": dataset_name,

                    "dataset_id": dataset_path,

                })

    return records


# ============================================================
# OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="Analytics API overview",
)
def analytics_overview():
    """Return available analytics domains and categories."""

    total_datasets = sum(
        len(datasets)
        for categories in ANALYTICS_DATASETS.values()
        for datasets in categories.values()
    )

    return {

        "application": "INFRAWISE",

        "module": "Analytics API",

        "api_version": API_VERSION,

        "domains": list(
            ANALYTICS_DATASETS.keys()
        ),

        "available_categories": {

            domain: list(
                categories.keys()
            )

            for domain, categories in ANALYTICS_DATASETS.items()

        },

        "total_registered_datasets": int(
            total_datasets
        ),

        "generated_at": utc_timestamp(),

    }


# ============================================================
# CATALOG
# ============================================================

@router.get(
    "/catalog",
    summary="List registered analytics datasets",
)
def analytics_catalog(
    domain: str | None = Query(
        default=None
    ),

    category: str | None = Query(
        default=None
    ),

):
    """Return registered datasets with optional filters."""

    records = get_catalog_records(
        domain=domain,
        category=category,
    )

    return {

        "total": len(records),

        "domain": domain,

        "category": category,

        "datasets": records,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# CATALOG STATISTICS
# ============================================================

@router.get(
    "/catalog/statistics",
    summary="Analytics catalog statistics",
)
def analytics_catalog_statistics():
    """Return dataset counts by domain and category."""

    records = get_catalog_records()

    domain_counts = {}

    category_counts = {}

    for record in records:

        domain = record["domain"]

        category = record["category"]

        domain_counts[domain] = (
            domain_counts.get(domain, 0) + 1
        )

        category_key = (
            f"{domain}.{category}"
        )

        category_counts[category_key] = (
            category_counts.get(category_key, 0) + 1
        )

    return {

        "total_registered_datasets": len(records),

        "domain_counts": domain_counts,

        "category_counts": category_counts,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET RETRIEVAL
# ============================================================

@router.get(
    "/{domain}/{category}/{dataset}",
    summary="Retrieve processed analytics records",
)
def get_analytics(
    domain: str,
    category: str,
    dataset: str,

    limit: int = Query(
        default=DEFAULT_LIMIT,
        ge=1,
        le=MAX_LIMIT,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),

):
    """Retrieve paginated records from a registered dataset."""

    dataset_path = get_dataset_path(
        domain,
        category,
        dataset,
    )

    dataframe = load_analytics_dataset(
        dataset_path
    )

    total_rows = len(
        dataframe
    )

    selected = dataframe.iloc[
        offset:offset + limit
    ]

    return {

        "domain": domain,

        "category": category,

        "dataset": dataset,

        "dataset_id": dataset_path,

        "total_rows": int(
            total_rows
        ),

        "returned_rows": int(
            len(selected)
        ),

        "limit": limit,

        "offset": offset,

        "has_more": (
            offset + len(selected) < total_rows
        ),

        "columns": [
            str(column)
            for column in dataframe.columns
        ],

        "records": dataframe_records(
            selected
        ),

    }


# ============================================================
# DATASET METADATA
# ============================================================

@router.get(
    "/{domain}/{category}/{dataset}/metadata",
    summary="Retrieve analytics dataset metadata",
)
def get_analytics_metadata(
    domain: str,
    category: str,
    dataset: str,
):
    """Return detailed metadata for a registered dataset."""

    dataset_path = get_dataset_path(
        domain,
        category,
        dataset,
    )

    dataframe = load_analytics_dataset(
        dataset_path
    )

    return {

        "domain": domain,

        "category": category,

        "dataset": dataset,

        "dataset_id": dataset_path,

        "rows": int(
            len(dataframe)
        ),

        "columns": int(
            len(dataframe.columns)
        ),

        "column_metadata": column_metadata(
            dataframe
        ),

        "generated_at": utc_timestamp(),

    }


# ============================================================
# DATASET SCHEMA
# ============================================================

@router.get(
    "/{domain}/{category}/{dataset}/schema",
    summary="Retrieve analytics dataset schema",
)
def get_analytics_schema(
    domain: str,
    category: str,
    dataset: str,
):
    """Return column names and data types."""

    dataset_path = get_dataset_path(
        domain,
        category,
        dataset,
    )

    dataframe = load_analytics_dataset(
        dataset_path
    )

    return {

        "domain": domain,

        "category": category,

        "dataset": dataset,

        "dataset_id": dataset_path,

        "column_count": int(
            len(dataframe.columns)
        ),

        "columns": [

            {
                "name": str(column),

                "dtype": str(
                    dataframe[column].dtype
                ),

            }

            for column in dataframe.columns

        ],

        "generated_at": utc_timestamp(),

    }
