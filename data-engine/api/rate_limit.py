
"""
INFRAWISE — API Rate Limiting Middleware
=========================================

Provides:
- Sliding-window request limiting
- Per-client IP tracking
- HTTP 429 responses
- Retry-After headers
- Rate-limit response headers
- Stale-client cleanup
- Bounded client tracking

Designed for local development and single-process deployments.

Production multi-worker deployments should use a shared
rate-limit store such as Redis.
"""

from __future__ import annotations

import json
import time

from collections import defaultdict, deque
from typing import Deque

from starlette.types import (
    ASGIApp,
    Receive,
    Scope,
    Send,
)


class InMemoryRateLimitMiddleware:

    """
    Sliding-window rate limiter for INFRAWISE API requests.

    Requests are limited independently for each client IP.

    Important:
    This implementation is process-local. Multiple workers
    maintain independent counters.
    """

    WINDOW_SECONDS = 60

    DEFAULT_EXCLUDED_PATHS = {
        "/api/health",
    }

    MAX_TRACKED_CLIENTS = 10000

    CLEANUP_INTERVAL = 100

    def __init__(
        self,
        app: ASGIApp,
        requests_per_minute: int = 120,
        excluded_paths: set[str] | None = None,
        max_tracked_clients: int = 10000,
    ):

        if requests_per_minute < 1:

            raise ValueError(
                "requests_per_minute must be at least 1."
            )

        if max_tracked_clients < 1:

            raise ValueError(
                "max_tracked_clients must be at least 1."
            )

        self.app = app

        self.limit = requests_per_minute

        self.requests: dict[
            str,
            Deque[float],
        ] = defaultdict(deque)

        self.total_requests = 0

        self.max_tracked_clients = (
            max_tracked_clients
        )

        self.excluded_paths = (
            self.DEFAULT_EXCLUDED_PATHS
            | (excluded_paths or set())
        )

    # ========================================================
    # CLIENT IDENTIFICATION
    # ========================================================

    @staticmethod
    def get_client_ip(
        scope: Scope,
    ) -> str:

        """
        Extract the direct ASGI client address.

        Forwarded headers are intentionally not trusted here.
        Only enable proxy-aware client identification when
        trusted proxy configuration is implemented.
        """

        client = scope.get(
            "client"
        )

        if not client:

            return "unknown"

        return str(
            client[0]
        )

    # ========================================================
    # STALE CLIENT CLEANUP
    # ========================================================

    def cleanup_stale_clients(
        self,
        now: float,
    ) -> None:

        """Remove expired client entries."""

        stale_clients = []

        for ip, timestamps in self.requests.items():

            while (
                timestamps
                and now - timestamps[0]
                >= self.WINDOW_SECONDS
            ):

                timestamps.popleft()

            if not timestamps:

                stale_clients.append(ip)

        for ip in stale_clients:

            self.requests.pop(
                ip,
                None,
            )

    # ========================================================
    # CAPACITY MANAGEMENT
    # ========================================================

    def ensure_client_capacity(
        self,
        client_ip: str,
        now: float,
    ) -> bool:

        """
        Ensure bounded client tracking.

        Returns False when the tracking capacity is exhausted
        and a new client cannot be safely accommodated.
        """

        if client_ip in self.requests:

            return True

        if len(self.requests) < self.max_tracked_clients:

            return True

        self.cleanup_stale_clients(
            now
        )

        if len(self.requests) < self.max_tracked_clients:

            return True

        return False

    # ========================================================
    # RATE LIMIT RESPONSE
    # ========================================================

    async def send_rate_limit_response(
        self,
        send: Send,
        retry_after: int,
    ) -> None:

        body = json.dumps({

            "detail": "Rate limit exceeded.",

            "limit": self.limit,

            "window_seconds": self.WINDOW_SECONDS,

            "retry_after_seconds": retry_after,

        }).encode("utf-8")

        headers = [

            (
                b"content-type",
                b"application/json",
            ),

            (
                b"content-length",
                str(len(body)).encode(),
            ),

            (
                b"retry-after",
                str(retry_after).encode(),
            ),

            (
                b"x-ratelimit-limit",
                str(self.limit).encode(),
            ),

            (
                b"x-ratelimit-remaining",
                b"0",
            ),

            (
                b"cache-control",
                b"no-store",
            ),

        ]

        await send({

            "type": "http.response.start",

            "status": 429,

            "headers": headers,

        })

        await send({

            "type": "http.response.body",

            "body": body,

        })

    # ========================================================
    # MIDDLEWARE ENTRY POINT
    # ========================================================

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ):

        if scope["type"] != "http":

            await self.app(
                scope,
                receive,
                send,
            )

            return

        path = scope.get(
            "path",
            "",
        )

        # Only apply rate limiting to API endpoints.
        if not path.startswith("/api/"):

            await self.app(
                scope,
                receive,
                send,
            )

            return

        # Skip explicitly excluded endpoints.
        if path in self.excluded_paths:

            await self.app(
                scope,
                receive,
                send,
            )

            return

        client_ip = self.get_client_ip(
            scope
        )

        now = time.monotonic()

        # Periodically clean expired entries.
        self.total_requests += 1

        if (
            self.total_requests
            % self.CLEANUP_INTERVAL
            == 0
        ):

            self.cleanup_stale_clients(
                now
            )

        # Prevent unbounded memory growth.
        if not self.ensure_client_capacity(
            client_ip,
            now,
        ):

            await self.send_rate_limit_response(
                send,
                self.WINDOW_SECONDS,
            )

            return

        request_times = self.requests[
            client_ip
        ]

        # Remove timestamps outside the sliding window.
        while (
            request_times
            and now - request_times[0]
            >= self.WINDOW_SECONDS
        ):

            request_times.popleft()

        # Calculate remaining requests.
        remaining = max(
            0,
            self.limit - len(request_times),
        )

        # Reject requests exceeding the configured limit.
        if len(request_times) >= self.limit:

            retry_after = max(

                1,

                int(
                    self.WINDOW_SECONDS
                    - (
                        now
                        - request_times[0]
                    )
                ) + 1,

            )

            await self.send_rate_limit_response(
                send,
                retry_after,
            )

            return

        # Register the accepted request.
        request_times.append(
            now
        )

        remaining = max(
            0,
            self.limit - len(request_times),
        )

        # Attach rate-limit headers to the response.
        async def send_with_rate_headers(
            message,
        ):

            if (
                message["type"]
                == "http.response.start"
            ):

                headers = list(
                    message.get(
                        "headers",
                        [],
                    )
                )

                headers.extend([

                    (
                        b"x-ratelimit-limit",
                        str(
                            self.limit
                        ).encode(),
                    ),

                    (
                        b"x-ratelimit-remaining",
                        str(
                            remaining
                        ).encode(),
                    ),

                    (
                        b"x-ratelimit-window",
                        str(
                            self.WINDOW_SECONDS
                        ).encode(),
                    ),

                ])

                message = {
                    **message,
                    "headers": headers,
                }

            await send(
                message
            )

        await self.app(

            scope,

            receive,

            send_with_rate_headers,

        )
