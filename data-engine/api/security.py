
"""
INFRAWISE — Security and Access Control
=========================================

Provides:
- API-key authentication
- Role-based access control
- Principal verification
- Security configuration overview
- Role permissions
- API-key configuration validation
- Authentication status reporting

Available roles:
- admin
- analyst
- viewer

Authentication is disabled by default for local development.
Enable it explicitly through environment configuration
before production deployment.
"""

from __future__ import annotations

import json
import os
import secrets

from datetime import datetime, timezone
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    status,
)


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/security",
    tags=["Security and Access Control"],
)


# ============================================================
# ROLE CONFIGURATION
# ============================================================

AVAILABLE_ROLES = {
    "admin",
    "analyst",
    "viewer",
}

ROLE_HIERARCHY = {
    "viewer": 1,
    "analyst": 2,
    "admin": 3,
}

ROLE_PERMISSIONS = {

    "admin": [
        "read",
        "analyze",
        "manage",
        "monitor",
        "configure_security",
    ],

    "analyst": [
        "read",
        "analyze",
    ],

    "viewer": [
        "read",
    ],

}


# ============================================================
# CONFIGURATION HELPERS
# ============================================================

def read_boolean_setting(
    name: str,
    default: bool = False,
) -> bool:

    """Read and validate a boolean environment variable."""

    value = os.getenv(
        name,
        str(default),
    ).strip().lower()

    if value not in {
        "true",
        "false",
    }:

        raise RuntimeError(
            f"{name} must be either 'true' or 'false'."
        )

    return value == "true"


def read_integer_setting(
    name: str,
    default: int,
    minimum: int = 1,
) -> int:

    """Read and validate a positive integer environment variable."""

    try:

        value = int(
            os.getenv(
                name,
                str(default),
            )
        )

    except ValueError as exc:

        raise RuntimeError(
            f"{name} must be an integer."
        ) from exc

    if value < minimum:

        raise RuntimeError(
            f"{name} must be at least {minimum}."
        )

    return value


def utc_timestamp() -> str:

    """Return the current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


# ============================================================
# AUTHENTICATION SETTINGS
# ============================================================

AUTH_ENABLED = read_boolean_setting(
    "INFRAWISE_API_AUTH_ENABLED",
    False,
)


# ============================================================
# API KEY CONFIGURATION
# ============================================================

API_KEYS_RAW = os.getenv(
    "INFRAWISE_API_KEYS",
    "{}",
)

try:

    API_KEYS = json.loads(
        API_KEYS_RAW
    )

except json.JSONDecodeError as exc:

    raise RuntimeError(
        "INFRAWISE_API_KEYS must contain valid JSON."
    ) from exc


if not isinstance(API_KEYS, dict):

    raise RuntimeError(
        "INFRAWISE_API_KEYS must be a JSON object."
    )


for configured_key, role in API_KEYS.items():

    if (
        not isinstance(configured_key, str)
        or not configured_key
    ):

        raise RuntimeError(
            "Every configured API key must be "
            "a non-empty string."
        )

    if configured_key != configured_key.strip():

        raise RuntimeError(
            "API keys must not contain "
            "leading or trailing whitespace."
        )

    if not isinstance(role, str):

        raise RuntimeError(
            "Every API key must map to a valid role string."
        )

    if role not in AVAILABLE_ROLES:

        raise RuntimeError(
            f"Invalid API-key role: {role}. "
            f"Allowed roles: {sorted(AVAILABLE_ROLES)}"
        )

    if (
        AUTH_ENABLED
        and len(configured_key) < 32
    ):

        raise RuntimeError(
            "Production API keys must contain "
            "at least 32 characters."
        )


if AUTH_ENABLED and not API_KEYS:

    raise RuntimeError(
        "Authentication is enabled but "
        "no API keys are configured."
    )


if AUTH_ENABLED:

    duplicate_roles = [
        role
        for role in API_KEYS.values()
        if role not in AVAILABLE_ROLES
    ]

    if duplicate_roles:

        raise RuntimeError(
            "Invalid role configuration."
        )


# ============================================================
# RATE LIMIT CONFIGURATION
# ============================================================

RATE_LIMIT_PER_MINUTE = read_integer_setting(
    "INFRAWISE_RATE_LIMIT_PER_MINUTE",
    120,
)


# ============================================================
# AUTHENTICATION
# ============================================================

def get_current_principal(
    x_api_key: Optional[str] = Header(
        default=None,
        alias="X-API-Key",
    ),
):

    """
    Authenticate a request using an API key.

    When authentication is disabled, requests receive
    a development principal.

    Production keys are compared using constant-time
    comparison to reduce timing-based information leakage.
    """

    if not AUTH_ENABLED:

        return {

            "authenticated": False,

            "role": "development",

            "message": (
                "Authentication disabled "
                "in development mode."
            ),

        }

    if not x_api_key:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required.",
            headers={
                "WWW-Authenticate": "ApiKey"
            },
        )

    if len(x_api_key) > 512:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key.",
        )

    matched_role = None

    for configured_key, role in API_KEYS.items():

        if secrets.compare_digest(
            x_api_key,
            configured_key,
        ):

            matched_role = role

    if matched_role is None:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key.",
        )

    return {

        "authenticated": True,

        "role": matched_role,

    }


# ============================================================
# ROLE-BASED ACCESS CONTROL
# ============================================================

def require_role(
    *allowed_roles: str,
):
    """
    Create a FastAPI dependency restricting endpoint access.

    Example:
        Depends(require_role("admin"))

        Depends(require_role("admin", "analyst"))
    """

    if not allowed_roles:

        raise ValueError(
            "At least one allowed role must be specified."
        )

    invalid_roles = (
        set(allowed_roles)
        - AVAILABLE_ROLES
    )

    if invalid_roles:

        raise ValueError(
            f"Unknown roles: {sorted(invalid_roles)}"
        )

    def role_checker(
        principal=Depends(
            get_current_principal
        ),
    ):

        if not AUTH_ENABLED:

            return principal

        if principal["role"] not in allowed_roles:

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )

        return principal

    return role_checker


def require_admin(
    principal=Depends(
        require_role("admin")
    ),
):

    """Require administrator privileges."""

    return principal


def require_analyst(
    principal=Depends(
        require_role(
            "admin",
            "analyst",
        )
    ),
):

    """Require analyst or administrator privileges."""

    return principal


def require_viewer(
    principal=Depends(
        require_role(
            "admin",
            "analyst",
            "viewer",
        )
    ),
):

    """Require any authenticated application role."""

    return principal


# ============================================================
# SECURITY OVERVIEW
# ============================================================

@router.get(
    "/",
    summary="Security configuration overview",
)
def security_overview():

    """Return safe security configuration information."""

    return {

        "module": (
            "INFRAWISE Security and Access Control"
        ),

        "status": (
            "authentication_enabled"
            if AUTH_ENABLED
            else "development_mode"
        ),

        "authentication_enabled": AUTH_ENABLED,

        "configured_api_key_count": len(
            API_KEYS
        ),

        "rate_limit_per_minute": (
            RATE_LIMIT_PER_MINUTE
        ),

        "authentication_method": "X-API-Key",

        "role_based_access_control": True,

        "available_roles": sorted(
            AVAILABLE_ROLES
        ),

        "role_permissions": ROLE_PERMISSIONS,

        "configuration_validation": "passed",

        "generated_at": utc_timestamp(),

        "notes": [

            "API keys are read from environment variables.",

            "API keys are never returned by this endpoint.",

            "Authentication is disabled by default.",

            (
                "Configured roles are validated "
                "during application startup."
            ),

            (
                "Production API keys require "
                "at least 32 characters."
            ),

            (
                "Role enforcement applies when "
                "authentication is enabled."
            ),

            (
                "Use HTTPS when deploying "
                "outside local development."
            ),

            (
                "Use a secret manager or protected "
                "environment configuration for production keys."
            ),

        ],

    }


# ============================================================
# AUTHENTICATION VERIFICATION
# ============================================================

@router.get(
    "/verify",
    summary="Verify request authentication",
)
def verify_security(
    principal=Depends(
        get_current_principal
    ),
):

    """Verify the current request authentication status."""

    return {

        "status": "success",

        "authenticated": principal["authenticated"],

        "role": principal["role"],

        "authentication_enabled": AUTH_ENABLED,

        "generated_at": utc_timestamp(),

    }


# ============================================================
# ROLE INFORMATION
# ============================================================

@router.get(
    "/roles",
    summary="List application roles and permissions",
)
def list_security_roles():

    """Return configured roles and their permission descriptions."""

    roles = []

    for role in sorted(
        AVAILABLE_ROLES
    ):

        roles.append({

            "role": role,

            "hierarchy_level": (
                ROLE_HIERARCHY[role]
            ),

            "permissions": (
                ROLE_PERMISSIONS[role]
            ),

        })

    return {

        "total_roles": len(roles),

        "roles": roles,

        "generated_at": utc_timestamp(),

    }
