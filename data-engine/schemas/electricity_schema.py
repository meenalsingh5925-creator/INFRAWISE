
"""
INFRAWISE — Standardised Electricity Data Schema
================================================

Defines the canonical electricity record shared by
Indian and global data processing pipelines.

Supports:
- India and global datasets
- Country and regional identifiers
- Annual and monthly observations
- Generation, demand and renewable metrics
- Source provenance
- Collection dates
- Strict input validation

Compatible with Pydantic v1 and v2.
"""

from __future__ import annotations

import math
import re

from datetime import date
from typing import Optional
from urllib.parse import urlparse

from pydantic import (
    BaseModel,
    Field,
    validator,
)


# ============================================================
# CONSTANTS
# ============================================================

SUPPORTED_DATA_SCOPES = {
    "INDIA",
    "GLOBAL",
}

MIN_YEAR = 1900

MAX_YEAR = 2200

COUNTRY_CODE_PATTERN = re.compile(
    r"^[A-Z]{2,3}$"
)


# ============================================================
# VALIDATION HELPERS
# ============================================================

def normalise_text(
    value: Optional[str],
) -> Optional[str]:

    if value is None:
        return None

    cleaned = value.strip()

    return cleaned or None


def validate_http_url(
    value: Optional[str],
) -> Optional[str]:

    if value is None:
        return None

    value = value.strip()

    if not value:
        return None

    parsed = urlparse(
        value
    )

    if (
        parsed.scheme not in {
            "http",
            "https",
        }
        or not parsed.netloc
    ):

        raise ValueError(
            "source_url must be a valid HTTP or HTTPS URL."
        )

    return value


# ============================================================
# ELECTRICITY RECORD
# ============================================================

class ElectricityRecord(BaseModel):

    """
    Standardised INFRAWISE electricity data record.

    Supports Indian and global datasets.

    Extra fields are forbidden to prevent accidental
    schema drift across processing pipelines.
    """

    record_id: str = Field(
        min_length=1,
        description="Unique identifier for the observation.",
    )

    country: str = Field(
        min_length=1,
        description="Country name.",
    )

    country_code: str = Field(
        min_length=2,
        max_length=3,
        description="Two- or three-letter country code.",
    )

    region: Optional[str] = Field(
        default=None,
        description="Geographical region.",
    )

    state: Optional[str] = Field(
        default=None,
        description="State or subnational administrative unit.",
    )

    year: int = Field(
        ge=MIN_YEAR,
        le=MAX_YEAR,
        description="Observation year.",
    )

    month: Optional[int] = Field(
        default=None,
        ge=1,
        le=12,
        description="Observation month, if applicable.",
    )

    category: str = Field(
        min_length=1,
        description="Electricity or energy category.",
    )

    metric: str = Field(
        min_length=1,
        description="Observed electricity metric.",
    )

    value: float = Field(
        allow_inf_nan=False,
        description="Numeric observation value.",
    )

    unit: str = Field(
        min_length=1,
        description="Measurement unit.",
    )

    source_id: str = Field(
        min_length=1,
        description="Registered source identifier.",
    )

    source_name: str = Field(
        min_length=1,
        description="Source organisation or dataset name.",
    )

    source_url: Optional[str] = Field(
        default=None,
        description="Original source URL.",
    )

    data_scope: str = Field(
        description="INDIA or GLOBAL.",
    )

    collection_date: date = Field(
        description="Date on which the data was collected.",
    )

    # --------------------------------------------------------
    # TEXT NORMALISATION
    # --------------------------------------------------------

    @validator(
        "record_id",
        "country",
        "country_code",
        "region",
        "state",
        "category",
        "metric",
        "unit",
        "source_id",
        "source_name",
        pre=True,
    )
    def clean_text_fields(
        cls,
        value,
    ):

        if value is None:
            return None

        if not isinstance(
            value,
            str,
        ):

            raise ValueError(
                "Text fields must contain strings."
            )

        cleaned = normalise_text(
            value
        )

        if cleaned is None:

            raise ValueError(
                "Required text fields cannot be empty."
            )

        return cleaned

    # --------------------------------------------------------
    # COUNTRY CODE
    # --------------------------------------------------------

    @validator("country_code")
    def validate_country_code(
        cls,
        value: str,
    ):

        value = value.upper()

        if not COUNTRY_CODE_PATTERN.fullmatch(
            value
        ):

            raise ValueError(
                "country_code must contain "
                "two or three alphabetic characters."
            )

        return value

    # --------------------------------------------------------
    # DATA SCOPE
    # --------------------------------------------------------

    @validator("data_scope")
    def validate_data_scope(
        cls,
        value: str,
    ):

        if not isinstance(
            value,
            str,
        ):

            raise ValueError(
                "data_scope must be a string."
            )

        value = value.strip().upper()

        if value not in SUPPORTED_DATA_SCOPES:

            raise ValueError(
                "data_scope must be INDIA or GLOBAL."
            )

        return value

    # --------------------------------------------------------
    # SOURCE URL
    # --------------------------------------------------------

    @validator(
        "source_url",
        pre=True,
    )
    def validate_source_url(
        cls,
        value,
    ):

        return validate_http_url(
            value
        )

    # --------------------------------------------------------
    # NUMERIC VALUE
    # --------------------------------------------------------

    @validator("value")
    def validate_numeric_value(
        cls,
        value: float,
    ):

        if not math.isfinite(value):

            raise ValueError(
                "value must be a finite numeric value."
            )

        return value

    # --------------------------------------------------------
    # PYDANTIC CONFIGURATION
    # --------------------------------------------------------

    class Config:

        extra = "forbid"

        validate_assignment = True

        anystr_strip_whitespace = True

        allow_inf_nan = False

        use_enum_values = True


# ============================================================
# SCHEMA INFORMATION
# ============================================================

def get_schema_information() -> dict:

    """Return canonical schema metadata."""

    return {

        "schema": "ElectricityRecord",

        "version": "2.0",

        "description": (
            "Standardised INFRAWISE electricity data record."
        ),

        "supported_data_scopes": sorted(
            SUPPORTED_DATA_SCOPES
        ),

        "minimum_year": MIN_YEAR,

        "maximum_year": MAX_YEAR,

        "strict_extra_fields": True,

        "fields": list(
            ElectricityRecord.__fields__.keys()
        ),

    }


# ============================================================
# STANDALONE EXECUTION
# ============================================================

if __name__ == "__main__":

    print(
        "INFRAWISE | ELECTRICITY DATA SCHEMA"
    )

    print(
        "Schema loaded successfully."
    )

    print(
        "\nSupported data scopes:"
    )

    for scope in sorted(
        SUPPORTED_DATA_SCOPES
    ):

        print(
            f"- {scope}"
        )

    print(
        "\nSchema metadata:"
    )

    print(
        get_schema_information()
    )

    print(
        "\nSchema ready for validation."
    )
