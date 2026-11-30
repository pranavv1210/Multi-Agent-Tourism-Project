"""Simple in-memory rate limiter middleware.

Prevents API abuse by limiting requests per IP address.
Production should use Redis or similar distributed cache.
"""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Callable

from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware

RATE_LIMIT_REQUESTS = 30
RATE_LIMIT_WINDOW = 60
MAX_TRACKED_IPS = 5000
_request_log: dict[str, list[float]] = defaultdict(list)
_last_cleanup = 0.0


def _prune_stale_clients(current_time: float) -> None:
    """Remove expired timestamps and client buckets from the in-memory log."""
    for ip_address, timestamps in list(_request_log.items()):
        recent = [ts for ts in timestamps if current_time - ts < RATE_LIMIT_WINDOW]
        if recent:
            _request_log[ip_address] = recent
        else:
            del _request_log[ip_address]


def _ensure_client_capacity(client_ip: str) -> None:
    """Reject new IP buckets when capacity is reached; preserve active limits."""
    if client_ip not in _request_log and len(_request_log) >= MAX_TRACKED_IPS:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Rate limiter is temporarily at capacity. Please retry shortly.",
            headers={"Retry-After": str(RATE_LIMIT_WINDOW)},
        )


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware using a sliding window counter."""

    async def dispatch(self, request: Request, call_next: Callable):
        global _last_cleanup
        if request.url.path == "/health" or request.method == "OPTIONS":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        current_time = time.time()

        if current_time - _last_cleanup >= RATE_LIMIT_WINDOW:
            _prune_stale_clients(current_time)
            _last_cleanup = current_time

        _ensure_client_capacity(client_ip)
        recent = [
            ts for ts in _request_log.get(client_ip, [])
            if current_time - ts < RATE_LIMIT_WINDOW
        ]
        if len(recent) >= RATE_LIMIT_REQUESTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Maximum {RATE_LIMIT_REQUESTS} requests per {RATE_LIMIT_WINDOW} seconds.",
                headers={"Retry-After": str(RATE_LIMIT_WINDOW)},
            )

        recent.append(current_time)
        _request_log[client_ip] = recent
        response = await call_next(request)
        remaining = RATE_LIMIT_REQUESTS - len(recent)
        response.headers["X-RateLimit-Limit"] = str(RATE_LIMIT_REQUESTS)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(int(current_time + RATE_LIMIT_WINDOW))
        return response
