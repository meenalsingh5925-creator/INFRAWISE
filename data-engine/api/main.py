
import os
from urllib.parse import urlparse
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from api.datasets import router as datasets_router
from api.analytics import router as analytics_router
from api.forecasting import router as forecasting_router
from api.risk import router as risk_router
from api.reliability import router as reliability_router
from api.renewable import router as renewable_router
from api.anomalies import router as anomalies_router
from api.geospatial import router as geospatial_router
from api.data_quality import router as data_quality_router
from api.sources import router as sources_router
from api.monitoring import router as monitoring_router
from api.registry import router as registry_router
from api.security import router as security_router
from api.security import RATE_LIMIT_PER_MINUTE

from api.rate_limit import InMemoryRateLimitMiddleware


def load_cors_origins():
    raw_origins = os.getenv(
        "INFRAWISE_CORS_ORIGINS",
        (
            "http://localhost:3000,"
            "http://127.0.0.1:3000,"
            "http://localhost:5173,"
            "http://127.0.0.1:5173"
        ),
    )

    origins = [
        origin.strip()
        for origin in raw_origins.split(",")
        if origin.strip()
    ]

    if not origins:
        raise RuntimeError("At least one CORS origin must be configured.")

    for origin in origins:
        if origin == "*":
            raise RuntimeError(
                "Wildcard CORS origins are not permitted."
            )

        parsed = urlparse(origin)

        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or parsed.username
            or parsed.password
        ):
            raise RuntimeError(
                f"Invalid CORS origin configuration: {origin}"
            )

    return origins


CORS_ORIGINS = load_cors_origins()


app = FastAPI(
    title="INFRAWISE",
    description=(
        "Electricity Infrastructure Intelligence Platform "
        "for India and Global Energy Analytics."
    ),
    version="1.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)


# Request rate limiting
app.add_middleware(
    InMemoryRateLimitMiddleware,
    requests_per_minute=RATE_LIMIT_PER_MINUTE,
)


# Explicit cross-origin access policy
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Accept",
        "Authorization",
        "Content-Type",
        "X-API-Key",
    ],
    expose_headers=[
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "Retry-After",
    ],
)


# Basic HTTP security headers
@app.middleware("http")
async def apply_security_headers(
    request: Request,
    call_next,
):
    response = await call_next(request)

    response.headers.setdefault(
        "X-Content-Type-Options",
        "nosniff",
    )

    response.headers.setdefault(
        "X-Frame-Options",
        "DENY",
    )

    response.headers.setdefault(
        "Referrer-Policy",
        "strict-origin-when-cross-origin",
    )

    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=()",
    )

    if request.url.scheme == "https":
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )

    return response


# Register API routers
app.include_router(datasets_router)
app.include_router(analytics_router)
app.include_router(forecasting_router)
app.include_router(risk_router)
app.include_router(reliability_router)
app.include_router(renewable_router)
app.include_router(anomalies_router)
app.include_router(geospatial_router)
app.include_router(data_quality_router)
app.include_router(sources_router)
app.include_router(monitoring_router)
app.include_router(registry_router)
app.include_router(security_router)


@app.get("/", tags=["System"])
def root():
    return {
        "platform": "INFRAWISE",
        "description": "Electricity Infrastructure Intelligence Platform",
        "status": "operational",
        "api_documentation": "/api/docs",
        "version": app.version,
    }


@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "platform": "INFRAWISE",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/info", tags=["System"])
def platform_info():
    return {
        "platform": "INFRAWISE",
        "version": app.version,
        "description": (
            "Electricity Infrastructure Intelligence "
            "and Analytics Platform"
        ),
        "api_documentation": "/api/docs",
        "registered_api_groups": 13,
        "rate_limit_per_minute": RATE_LIMIT_PER_MINUTE,
        "cors_origins": CORS_ORIGINS,
        "security_headers_enabled": True,
    }
