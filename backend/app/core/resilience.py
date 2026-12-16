"""Resilience primitives: rate limiter, circuit breaker, bounded retry with backoff, and TTL cache."""

from __future__ import annotations

import asyncio
import random
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Generic, TypeVar

import httpx

T = TypeVar("T")


class AccessRestrictedError(RuntimeError):
    """Raised when a source returns 401/403 or a challenge/login gate (do not bypass)."""

    def __init__(self, source: str, status_code: int | None, reason: str) -> None:
        super().__init__(f"[{source}] Access restricted ({status_code}): {reason}")
        self.source = source
        self.status_code = status_code
        self.reason = reason


class RateLimitedError(RuntimeError):
    """Raised when a source returns 429 and retries/budget are exhausted."""

    def __init__(self, source: str, retry_after: float | None = None) -> None:
        super().__init__(f"[{source}] Rate limited (429), retry_after={retry_after}")
        self.source = source
        self.retry_after = retry_after


class CircuitOpenError(RuntimeError):
    """Raised when a source circuit breaker is open due to repeated failures."""


class QuotaExhaustedError(RuntimeError):
    """Raised when a licensed provider reports quota/credit exhaustion."""


@dataclass
class TokenBucketRateLimiter:
    """Simple async per-source rate limiter enforcing minimum interval between requests."""

    min_interval_seconds: float = 1.5
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _last_call: float = 0.0

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            wait = self.min_interval_seconds - (now - self._last_call)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_call = time.monotonic()


@dataclass
class CircuitBreaker:
    """Circuit breaker with closed -> open -> half-open states."""

    failure_threshold: int = 3
    recovery_timeout_seconds: float = 60.0
    _failure_count: int = 0
    _opened_at: float | None = None

    @property
    def state(self) -> str:
        if self._opened_at is None:
            return "closed"
        if (time.monotonic() - self._opened_at) >= self.recovery_timeout_seconds:
            return "half_open"
        return "open"

    def ensure_closed(self) -> None:
        if self.state == "open":
            raise CircuitOpenError("Circuit breaker is open for this source; retry after cooldown.")

    def record_success(self) -> None:
        self._failure_count = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self.failure_threshold:
            self._opened_at = time.monotonic()


class TTLCache(Generic[T]):
    """Bounded in-memory TTL cache for connector responses."""

    def __init__(self, max_size: int = 256, ttl_seconds: float = 900.0) -> None:
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self._store: OrderedDict[str, tuple[float, T]] = OrderedDict()

    def get(self, key: str) -> T | None:
        item = self._store.get(key)
        if item is None:
            return None
        expires_at, val = item
        if time.monotonic() > expires_at:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return val

    def set(self, key: str, value: T) -> None:
        self._store[key] = (time.monotonic() + self.ttl_seconds, value)
        self._store.move_to_end(key)
        while len(self._store) > self.max_size:
            self._store.popitem(last=False)

    def clear(self) -> None:
        self._store.clear()


def parse_retry_after(header_value: str | None, default: float = 5.0, cap: float = 30.0) -> float:
    if not header_value:
        return default
    try:
        parsed = float(header_value.strip())
        return max(0.5, min(parsed, cap))
    except ValueError:
        return default


async def execute_with_resilience(
    source_name: str,
    fn: Callable[[], Awaitable[httpx.Response]],
    rate_limiter: TokenBucketRateLimiter,
    circuit_breaker: CircuitBreaker,
    max_retries: int = 2,
    base_backoff: float = 1.0,
) -> httpx.Response:
    """Execute an HTTP request with circuit breaker, rate limiting, 429 Retry-After, and 5xx backoff."""
    circuit_breaker.ensure_closed()

    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        await rate_limiter.acquire()
        try:
            resp = await fn()
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
            if attempt < max_retries:
                delay = base_backoff * (2 ** attempt) + random.uniform(0.05, 0.35)
                await asyncio.sleep(delay)
                continue
            circuit_breaker.record_failure()
            raise

        if resp.status_code in (401, 403):
            circuit_breaker.record_failure()
            raise AccessRestrictedError(source_name, resp.status_code, "HTTP access denied")

        if resp.status_code == 402:
            circuit_breaker.record_failure()
            raise QuotaExhaustedError(f"[{source_name}] Provider quota or credits exhausted (402).")

        if resp.status_code == 429:
            retry_after = parse_retry_after(resp.headers.get("Retry-After"))
            if attempt < max_retries and retry_after <= 10.0:
                await asyncio.sleep(retry_after)
                continue
            circuit_breaker.record_failure()
            raise RateLimitedError(source_name, retry_after=retry_after)

        if 500 <= resp.status_code < 600:
            if attempt < max_retries:
                delay = base_backoff * (2 ** attempt) + random.uniform(0.05, 0.35)
                await asyncio.sleep(delay)
                continue
            circuit_breaker.record_failure()
            resp.raise_for_status()

        circuit_breaker.record_success()
        return resp

    if last_exc:
        raise last_exc
    raise RuntimeError(f"[{source_name}] Exhausted retries unexpectedly.")
