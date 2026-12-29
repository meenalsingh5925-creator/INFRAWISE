
import os
from pathlib import Path

# ============================================================
# INFRAWISE — CENTRAL APPLICATION CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

# ------------------------------------------------------------
# ENVIRONMENT
# ------------------------------------------------------------

APP_ENV = os.getenv("INFRAWISE_ENV", "development").strip().lower()

DEBUG = os.getenv("INFRAWISE_DEBUG", "false").strip().lower() in {
    "1", "true", "yes", "on"
}

PROJECT_NAME = "INFRAWISE"

PROJECT_DESCRIPTION = (
    "Electricity Infrastructure Intelligence Platform "
    "for India and Global Energy Analytics."
)

API_VERSION = os.getenv("INFRAWISE_API_VERSION", "1.1.0")

DATASET_VERSION = "1.0.0"

# ------------------------------------------------------------
# DATA DIRECTORIES
# ------------------------------------------------------------

DATA_DIR = Path(
    os.getenv("INFRAWISE_DATA_DIR", str(BASE_DIR / "data"))
).expanduser().resolve()

RAW_DATA_DIR = DATA_DIR / "raw"

INDIA_RAW_DIR = RAW_DATA_DIR / "india"

GLOBAL_RAW_DIR = RAW_DATA_DIR / "global"

PROCESSED_DATA_DIR = DATA_DIR / "processed"

EXTERNAL_DATA_DIR = DATA_DIR / "external"

EXPORT_DIR = DATA_DIR / "exports"

LOG_DIR = DATA_DIR / "logs"

CACHE_DIR = DATA_DIR / "cache"

# ------------------------------------------------------------
# SOURCE REGISTRIES
# ------------------------------------------------------------

INDIA_SOURCE_REGISTRY = DATA_DIR / "source_registry_india.json"

GLOBAL_SOURCE_REGISTRY = DATA_DIR / "source_registry_global.json"

# ------------------------------------------------------------
# UNIFIED DATASET
# ------------------------------------------------------------

UNIFIED_DATASET_PATH = (
    PROCESSED_DATA_DIR / "unified_electricity_dataset.parquet"
)

# ------------------------------------------------------------
# GEOGRAPHICAL CONFIGURATION
# ------------------------------------------------------------

SUPPORTED_SCOPES = [
    "INDIA",
    "GLOBAL",
]

PRIMARY_SCOPE = "INDIA"

COMPARISON_SCOPE = "GLOBAL"

# ------------------------------------------------------------
# SUPPORTED FILE FORMATS
# ------------------------------------------------------------

SUPPORTED_FILE_FORMATS = [
    ".csv",
    ".xlsx",
    ".xls",
    ".json",
    ".parquet",
]

MAX_UPLOAD_SIZE_MB = int(
    os.getenv("INFRAWISE_MAX_UPLOAD_SIZE_MB", "100")
)

# ------------------------------------------------------------
# DATA QUALITY CONFIGURATION
# ------------------------------------------------------------

QUALITY_SETTINGS = {
    "minimum_completeness_percent": 80.0,
    "allow_duplicate_records": False,
    "allow_missing_country": False,
    "allow_missing_metric": False,
    "require_valid_timestamp": True,
    "require_source_provenance": True,
}

# ------------------------------------------------------------
# PROCESSING CONFIGURATION
# ------------------------------------------------------------

PROCESSING_SETTINGS = {
    "standardise_columns": True,
    "remove_empty_rows": True,
    "remove_duplicates": True,
    "standardise_units": True,
    "validate_records": True,
}

# ------------------------------------------------------------
# API CONFIGURATION
# ------------------------------------------------------------

API_HOST = os.getenv("INFRAWISE_HOST", "127.0.0.1")

API_PORT = int(os.getenv("INFRAWISE_PORT", "8000"))

API_RATE_LIMIT_PER_MINUTE = int(
    os.getenv("INFRAWISE_RATE_LIMIT_PER_MINUTE", "120")
)

REQUEST_TIMEOUT_SECONDS = int(
    os.getenv("INFRAWISE_REQUEST_TIMEOUT_SECONDS", "30")
)

# ------------------------------------------------------------
# SECURITY CONFIGURATION
# ------------------------------------------------------------

API_KEY_HEADER = "X-API-Key"

REQUIRE_API_KEY = os.getenv(
    "INFRAWISE_REQUIRE_API_KEY", "false"
).strip().lower() in {
    "1", "true", "yes", "on"
}

# ------------------------------------------------------------
# FORECASTING CONFIGURATION
# ------------------------------------------------------------

FORECAST_SETTINGS = {
    "default_horizon": 12,
    "minimum_training_records": 12,
    "seasonal_period": 12,
    "default_method": "seasonal_naive",
}

# ------------------------------------------------------------
# LOGGING CONFIGURATION
# ------------------------------------------------------------

LOG_LEVEL = os.getenv(
    "INFRAWISE_LOG_LEVEL", "INFO"
).strip().upper()

LOG_FILE = LOG_DIR / "infrawise.log"

# ------------------------------------------------------------
# ENVIRONMENT VALIDATION
# ------------------------------------------------------------

def validate_configuration():
    """Validate central configuration values."""

    if APP_ENV not in {
        "development",
        "testing",
        "staging",
        "production",
    }:
        raise ValueError(
            f"Unsupported INFRAWISE_ENV: {APP_ENV}"
        )

    if MAX_UPLOAD_SIZE_MB <= 0:
        raise ValueError(
            "MAX_UPLOAD_SIZE_MB must be greater than zero."
        )

    if API_PORT < 1 or API_PORT > 65535:
        raise ValueError(
            "API_PORT must be between 1 and 65535."
        )

    if API_RATE_LIMIT_PER_MINUTE <= 0:
        raise ValueError(
            "API rate limit must be greater than zero."
        )

    if REQUEST_TIMEOUT_SECONDS <= 0:
        raise ValueError(
            "Request timeout must be greater than zero."
        )

    if not 0 <= QUALITY_SETTINGS[
        "minimum_completeness_percent"
    ] <= 100:
        raise ValueError(
            "Minimum completeness must be between 0 and 100."
        )

    if FORECAST_SETTINGS["default_horizon"] <= 0:
        raise ValueError(
            "Forecast horizon must be greater than zero."
        )

    return True


# ------------------------------------------------------------
# DIRECTORY INITIALISATION
# ------------------------------------------------------------

def create_data_directories():
    """Create all required INFRAWISE data directories."""

    directories = [
        INDIA_RAW_DIR,
        GLOBAL_RAW_DIR,
        PROCESSED_DATA_DIR,
        EXTERNAL_DATA_DIR,
        EXPORT_DIR,
        LOG_DIR,
        CACHE_DIR,
    ]

    for directory in directories:
        directory.mkdir(
            parents=True,
            exist_ok=True,
        )


# ------------------------------------------------------------
# CONFIGURATION SUMMARY
# ------------------------------------------------------------

def display_configuration():
    """Display non-sensitive application configuration."""

    print("\nINFRAWISE CENTRAL CONFIGURATION")
    print("=" * 50)

    print("Project:", PROJECT_NAME)
    print("Description:", PROJECT_DESCRIPTION)
    print("Environment:", APP_ENV)
    print("Debug:", DEBUG)
    print("API version:", API_VERSION)
    print("Dataset version:", DATASET_VERSION)

    print("\nGeographical scopes:")
    print("Primary:", PRIMARY_SCOPE)
    print("Comparison:", COMPARISON_SCOPE)

    print("\nData directories:")
    print("Base:", BASE_DIR)
    print("Data:", DATA_DIR)
    print("India raw:", INDIA_RAW_DIR)
    print("Global raw:", GLOBAL_RAW_DIR)
    print("Processed:", PROCESSED_DATA_DIR)
    print("Exports:", EXPORT_DIR)
    print("Logs:", LOG_DIR)

    print("\nAPI configuration:")
    print("Host:", API_HOST)
    print("Port:", API_PORT)
    print("Rate limit:", API_RATE_LIMIT_PER_MINUTE)

    print("\nSupported formats:")
    print(", ".join(SUPPORTED_FILE_FORMATS))

    print("\nConfiguration loaded successfully.")


# ------------------------------------------------------------
# INITIAL CONFIGURATION VALIDATION
# ------------------------------------------------------------

validate_configuration()


if __name__ == "__main__":
    create_data_directories()
    display_configuration()

