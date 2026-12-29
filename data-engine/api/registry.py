
"""
INFRAWISE — API Integration and Endpoint Registry
==================================================

Dynamically discovers API routes from the live FastAPI
OpenAPI schema.

Capabilities:
- API registry overview
- Endpoint discovery
- Domain classification
- HTTP method statistics
- Endpoint filtering
- Pagination
- Domain summaries
- OpenAPI metadata

The registry reflects registered API operations.
It does not independently validate business correctness.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Request,
)


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/registry",
    tags=["API Integration and Endpoint Registry"],
)


# ============================================================
# CONSTANTS
# ============================================================

SUPPORTED_METHODS = {
    "get",
    "post",
    "put",
    "patch",
    "delete",
    "options",
    "head",
    "trace",
}

REGISTRY_NOTES = [

    "Registry is generated from the live FastAPI OpenAPI schema.",

    "Path count and operation count are different measures.",

    "Dynamic path parameters are listed as route templates.",

    (
        "Registration does not independently prove "
        "endpoint business correctness."
    ),

]


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def get_openapi_schema(
    request: Request,
) -> dict:

    """Retrieve the live FastAPI OpenAPI schema."""

    try:

        schema = request.app.openapi()

        if not isinstance(schema, dict):

            raise ValueError(
                "OpenAPI schema has an invalid structure."
            )

        return schema

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to inspect OpenAPI schema: "
                f"{str(exc)}"
            ),
        ) from exc


def classify_domain(
    path: str,
) -> str:

    """Classify an API path by its first domain segment."""

    parts = path.strip("/").split("/")

    if not parts or parts == [""]:

        return "system"

    if parts[0] != "api":

        return "system"

    if len(parts) < 2:

        return "system"

    return parts[1].lower()


def extract_endpoints(
    schema: dict,
) -> list[dict]:

    """Extract registered HTTP operations from OpenAPI."""

    endpoints = []

    paths = schema.get(
        "paths",
        {},
    )

    for path, path_data in paths.items():

        if not isinstance(path_data, dict):

            continue

        for method, operation in path_data.items():

            if method.lower() not in SUPPORTED_METHODS:

                continue

            if not isinstance(operation, dict):

                continue

            tags = operation.get(
                "tags",
                ["Untagged"],
            )

            parameters = operation.get(
                "parameters",
                [],
            )

            responses = operation.get(
                "responses",
                {},
            )

            endpoints.append({

                "path": path,

                "domain": classify_domain(path),

                "method": method.upper(),

                "operation_id": operation.get(
                    "operationId"
                ),

                "summary": operation.get(
                    "summary"
                ),

                "tags": tags,

                "deprecated": bool(
                    operation.get(
                        "deprecated",
                        False,
                    )
                ),

                "parameters": len(
                    parameters
                    if isinstance(parameters, list)
                    else []
                ),

                "has_request_body": (
                    "requestBody" in operation
                ),

                "response_codes": sorted(
                    responses.keys()
                ) if isinstance(responses, dict) else [],

            })

    return sorted(
        endpoints,
        key=lambda item: (
            item["path"],
            item["method"],
        ),
    )


def build_domain_summary(
    endpoints: list[dict],
) -> list[dict]:

    """Build endpoint counts and method summaries by domain."""

    grouped = defaultdict(
        lambda: {
            "endpoint_count": 0,
            "paths": set(),
            "methods": set(),
        }
    )

    for endpoint in endpoints:

        domain = endpoint["domain"]

        grouped[domain]["endpoint_count"] += 1

        grouped[domain]["paths"].add(
            endpoint["path"]
        )

        grouped[domain]["methods"].add(
            endpoint["method"]
        )

    results = []

    for domain, details in sorted(
        grouped.items()
    ):

        results.append({

            "domain": domain,

            "endpoint_count": (
                details["endpoint_count"]
            ),

            "path_count": len(
                details["paths"]
            ),

            "methods": sorted(
                details["methods"]
            ),

        })

    return results


# ============================================================
# REGISTRY OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="API registry overview",
)
def registry_overview(
    request: Request,
):

    """Return API registration and method statistics."""

    schema = get_openapi_schema(
        request
    )

    endpoints = extract_endpoints(
        schema
    )

    domain_counts = Counter(
        item["domain"]
        for item in endpoints
    )

    method_counts = Counter(
        item["method"]
        for item in endpoints
    )

    deprecated_count = sum(
        item["deprecated"]
        for item in endpoints
    )

    return {

        "module": (
            "INFRAWISE API Integration Registry"
        ),

        "status": "operational",

        "application": schema.get(
            "info",
            {},
        ).get("title"),

        "version": schema.get(
            "info",
            {},
        ).get("version"),

        "total_paths": len(
            schema.get("paths", {})
        ),

        "total_operations": len(
            endpoints
        ),

        "domain_count": len(
            domain_counts
        ),

        "deprecated_operations": (
            deprecated_count
        ),

        "domains": dict(
            sorted(domain_counts.items())
        ),

        "http_methods": dict(
            sorted(method_counts.items())
        ),

        "openapi_documentation": (
            "/api/openapi.json"
        ),

        "interactive_documentation": (
            "/api/docs"
        ),

        "redoc_documentation": (
            "/api/redoc"
        ),

        "timestamp_utc": utc_timestamp(),

        "notes": REGISTRY_NOTES,

    }


# ============================================================
# ENDPOINT DISCOVERY
# ============================================================

@router.get(
    "/endpoints",
    summary="List registered API endpoints",
)
def list_endpoints(

    request: Request,

    domain: str | None = Query(
        default=None,
        min_length=1,
        max_length=100,
    ),

    method: str | None = Query(
        default=None,
        min_length=3,
        max_length=10,
    ),

    limit: int = Query(
        default=100,
        ge=1,
        le=500,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),

):

    """Return a filtered and paginated endpoint registry."""

    schema = get_openapi_schema(
        request
    )

    endpoints = extract_endpoints(
        schema
    )

    normalized_domain = (
        domain.strip().lower()
        if domain
        else None
    )

    normalized_method = (
        method.strip().upper()
        if method
        else None
    )

    if normalized_domain:

        endpoints = [

            item

            for item in endpoints

            if item["domain"] == normalized_domain

        ]

    if normalized_method:

        if normalized_method not in {
            value.upper()
            for value in SUPPORTED_METHODS
        }:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Unsupported HTTP method. "
                    "Supported methods: "
                    + ", ".join(
                        sorted(
                            value.upper()
                            for value in SUPPORTED_METHODS
                        )
                    )
                ),
            )

        endpoints = [

            item

            for item in endpoints

            if item["method"] == normalized_method

        ]

    total = len(
        endpoints
    )

    selected = endpoints[
        offset:offset + limit
    ]

    return {

        "total_endpoints": total,

        "returned_endpoints": len(
            selected
        ),

        "limit": limit,

        "offset": offset,

        "has_more": (
            offset + len(selected) < total
        ),

        "filters": {

            "domain": normalized_domain,

            "method": normalized_method,

        },

        "endpoints": selected,

        "timestamp_utc": utc_timestamp(),

    }


# ============================================================
# DOMAIN DISCOVERY
# ============================================================

@router.get(
    "/domains",
    summary="List registered API domains",
)
def list_domains(
    request: Request,
):

    """Return endpoint counts and HTTP methods by domain."""

    schema = get_openapi_schema(
        request
    )

    endpoints = extract_endpoints(
        schema
    )

    domains = build_domain_summary(
        endpoints
    )

    return {

        "total_domains": len(
            domains
        ),

        "total_endpoints": len(
            endpoints
        ),

        "domains": domains,

        "timestamp_utc": utc_timestamp(),

    }


# ============================================================
# OPENAPI SUMMARY
# ============================================================

@router.get(
    "/openapi",
    summary="OpenAPI specification summary",
)
def openapi_summary(
    request: Request,
):

    """Return metadata about the active OpenAPI specification."""

    schema = get_openapi_schema(
        request
    )

    info = schema.get(
        "info",
        {},
    )

    endpoints = extract_endpoints(
        schema
    )

    return {

        "title": info.get(
            "title"
        ),

        "version": info.get(
            "version"
        ),

        "description": info.get(
            "description"
        ),

        "openapi_version": schema.get(
            "openapi"
        ),

        "path_count": len(
            schema.get("paths", {})
        ),

        "operation_count": len(
            endpoints
        ),

        "declared_global_tags": schema.get(
            "tags",
            [],
        ),

        "documentation": {

            "swagger": "/api/docs",

            "redoc": "/api/redoc",

            "schema": "/api/openapi.json",

        },

        "timestamp_utc": utc_timestamp(),

    }
