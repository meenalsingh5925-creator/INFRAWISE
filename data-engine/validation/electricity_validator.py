
"""
INFRAWISE | ELECTRICITY RECORD VALIDATOR

Validates standardized electricity records against
the central Pydantic schema.

Features:
- Single-record validation
- Batch validation
- Scope and year validation
- Month validation
- Finite numeric measurements
- Required text validation
- Optional URL validation
- Structured error reporting

This module does not modify input records.
"""

from datetime import date
from math import isfinite
from urllib.parse import urlparse

from pydantic import ValidationError

from schemas.electricity_schema import ElectricityRecord


# ============================================================
# CONFIGURATION
# ============================================================

VALID_SCOPES = {
    "INDIA",
    "GLOBAL",
}

MIN_YEAR = 1900
MAX_YEAR = 2100

REQUIRED_TEXT_FIELDS = [
    "country",
    "metric",
    "unit",
    "source_id",
]


# ============================================================
# ERROR HELPERS
# ============================================================

def _error(field: str, message: str) -> dict:
    """Create a consistent validation error."""

    return {
        "field": field,
        "message": message,
    }


def _valid_http_url(value) -> bool:
    """Check whether a URL is a valid HTTP or HTTPS URL."""

    if value is None:
        return True

    if not isinstance(value, str) or not value.strip():
        return False

    try:
        parsed = urlparse(value.strip())

        return (
            parsed.scheme in {"http", "https"}
            and bool(parsed.netloc)
            and "." in parsed.netloc
        )

    except ValueError:
        return False


# ============================================================
# SINGLE RECORD VALIDATION
# ============================================================

def validate_electricity_record(record: dict) -> dict:
    """
    Validate one electricity record against
    the INFRAWISE unified data schema.
    """

    if not isinstance(record, dict):
        return {
            "valid": False,
            "record": None,
            "errors": [
                _error(
                    "record",
                    "Input must be a dictionary.",
                )
            ],
        }

    try:
        validated = ElectricityRecord(**record)

    except ValidationError as error:
        errors = []

        for item in error.errors():
            errors.append({
                "field": ".".join(
                    str(part)
                    for part in item.get("loc", ())
                ),
                "message": item.get("msg", "Invalid value."),
                "type": item.get("type"),
            })

        return {
            "valid": False,
            "record": None,
            "errors": errors,
        }

    except (TypeError, ValueError) as error:
        return {
            "valid": False,
            "record": None,
            "errors": [
                _error("record", str(error))
            ],
        }

    errors = []

    # --------------------------------------------------------
    # Scope
    # --------------------------------------------------------

    if validated.data_scope not in VALID_SCOPES:
        errors.append(
            _error(
                "data_scope",
                "Data scope must be INDIA or GLOBAL.",
            )
        )

    # --------------------------------------------------------
    # Year
    # --------------------------------------------------------

    if not MIN_YEAR <= validated.year <= MAX_YEAR:
        errors.append(
            _error(
                "year",
                f"Year must be between {MIN_YEAR} and {MAX_YEAR}.",
            )
        )

    # --------------------------------------------------------
    # Month
    # --------------------------------------------------------

    if validated.month is not None:
        if not 1 <= validated.month <= 12:
            errors.append(
                _error(
                    "month",
                    "Month must be between 1 and 12.",
                )
            )

    # --------------------------------------------------------
    # Numeric measurement
    # --------------------------------------------------------

    try:
        numeric_value = float(validated.value)

        if not isfinite(numeric_value):
            errors.append(
                _error(
                    "value",
                    "Metric value must be finite.",
                )
            )

    except (TypeError, ValueError, OverflowError):
        errors.append(
            _error(
                "value",
                "Metric value must be numeric.",
            )
        )

    # --------------------------------------------------------
    # Required text fields
    # --------------------------------------------------------

    for field in REQUIRED_TEXT_FIELDS:
        value = getattr(validated, field, None)

        if not isinstance(value, str) or not value.strip():
            errors.append(
                _error(
                    field,
                    f"{field} cannot be empty.",
                )
            )

    # --------------------------------------------------------
    # Optional source URL
    # --------------------------------------------------------

    source_url = getattr(
        validated,
        "source_url",
        None,
    )

    if source_url is not None and not _valid_http_url(source_url):
        errors.append(
            _error(
                "source_url",
                "Source URL must be a valid HTTP or HTTPS URL.",
            )
        )

    # --------------------------------------------------------
    # Result
    # --------------------------------------------------------

    if errors:
        return {
            "valid": False,
            "record": None,
            "errors": errors,
        }

    return {
        "valid": True,
        "record": validated.model_dump(mode="json"),
        "errors": [],
    }


# ============================================================
# BATCH VALIDATION
# ============================================================

def validate_electricity_records(records: list) -> dict:
    """Validate multiple electricity records."""

    if not isinstance(records, list):
        raise TypeError("Records must be provided as a list.")

    if not records:
        raise ValueError("No electricity records supplied.")

    results = []

    for index, record in enumerate(records):
        result = validate_electricity_record(record)

        results.append({
            "index": index,
            **result,
        })

    valid_count = sum(
        result["valid"]
        for result in results
    )

    invalid_count = len(results) - valid_count

    return {
        "total_records": len(results),
        "valid_records": valid_count,
        "invalid_records": invalid_count,
        "status": (
            "PASSED"
            if invalid_count == 0
            else "FAILED"
        ),
        "results": results,
    }


# ============================================================
# DISPLAY
# ============================================================

def display_validation_result(result: dict):
    """Display one record's validation result."""

    print("\nINFRAWISE | ELECTRICITY RECORD VALIDATION")
    print("=" * 55)

    if result["valid"]:
        record = result["record"]

        print("VALIDATION SUCCESSFUL")
        print(
            "Record ID:",
            record.get("record_id", "Not provided"),
        )

        print(
            "Country:",
            record.get("country"),
        )

        print(
            "Metric:",
            record.get("metric"),
        )

    else:
        print("VALIDATION FAILED")

        for error in result["errors"]:
            if isinstance(error, dict):
                print(
                    f"- {error.get('field', 'record')}: "
                    f"{error.get('message', 'Invalid value')}"
                )
            else:
                print(f"- {error}")


def display_batch_validation(summary: dict):
    """Display batch validation statistics."""

    print("\nINFRAWISE | BATCH VALIDATION SUMMARY")
    print("=" * 55)

    print("Total records:", summary["total_records"])
    print("Valid records:", summary["valid_records"])
    print("Invalid records:", summary["invalid_records"])
    print("Overall status:", summary["status"])


# ============================================================
# LOCAL SAMPLE
# ============================================================

if __name__ == "__main__":

    sample_record = {
        "record_id": "INFRA-IND-0001",
        "country": "India",
        "country_code": "IND",
        "region": "Northern Region",
        "state": "Uttar Pradesh",
        "year": 2026,
        "month": 12,
        "category": "generation",
        "metric": "electricity_generation",
        "value": 1250.5,
        "unit": "GWh",
        "source_id": "IND_CEA",
        "source_name": "Central Electricity Authority",
        "source_url": "https://cea.nic.in/",
        "data_scope": "INDIA",
        "collection_date": date.today().isoformat(),
    }

    result = validate_electricity_record(
        sample_record
    )

    display_validation_result(result)

    print("\nELECTRICITY VALIDATOR MODULE READY")
