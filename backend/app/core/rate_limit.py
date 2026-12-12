from collections import defaultdict, deque
from threading import Lock
import time

from fastapi import status

from app.core.exceptions import AppError


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter for auth endpoints."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, key: str, window_seconds: int, now: float) -> deque[float]:
        bucket = self._buckets[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        return bucket

    def check_limit(self, key: str, max_attempts: int, window_seconds: int) -> None:
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, window_seconds, now)
            if len(bucket) >= max_attempts:
                raise AppError(
                    message="Too many authentication attempts. Please try again later.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    error_code="RATE_LIMIT_EXCEEDED",
                )

    def record_attempt(self, key: str, window_seconds: int) -> None:
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, window_seconds, now)
            bucket.append(now)

    def reset_key(self, key: str) -> None:
        with self._lock:
            self._buckets.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._buckets.clear()


login_rate_limiter = SlidingWindowRateLimiter()
