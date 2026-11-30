"""Lightweight sync/async TTL cache with expired-entry cleanup and a size cap."""
from __future__ import annotations__

from functools import wraps
from typing import Any, Callable, Dict, Tuple
import time

CacheKey = Tuple[str, Tuple[Any, ...], Tuple[Tuple[str, Any], ...]]
MAX_CACHE_ENTRIES = 512
_store: Dict[CacheKey, Tuple[float, Any]] = {}


def _make_key(func: Callable[..., Any], args: Tuple[Any, ...], kwargs: Dict[str, Any]) -> CacheKey:
    kw_items = tuple(sorted(kwargs.items()))
    return (func.__qualname__, args, kw_items)


def _store_result(key: CacheKey, expires_at: float, result: Any, now: float) -> None:
    """Remove expired entries and enforce the cache size cap before inserting."""
    expired = [cache_key for cache_key, (expiry, _) in _store.items() if expiry <= now]
    for cache_key in expired:
        del _store[cache_key]
    if key not in _store and len(_store) >= MAX_CACHE_ENTRIES:
        oldest_key = min(_store, key=lambda cache_key: _store[cache_key][0])
        del _store[oldest_key]
    _store[key] = (expires_at, result)


def ttl_cache(ttl_seconds: int = 300) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be a positive integer")

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            key = _make_key(func, args, kwargs)
            now = time.time()
            entry = _store.get(key)
            if entry and entry[0] > now:
                return entry[1]
            result = await func(*args, **kwargs)
            _store_result(key, now + ttl_seconds, result, now)
            return result

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            key = _make_key(func, args, kwargs)
            now = time.time()
            entry = _store.get(key)
            if entry and entry[0] > now:
                return entry[1]
            result = func(*args, **kwargs)
            _store_result(key, now + ttl_seconds, result, now)
            return result

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator
