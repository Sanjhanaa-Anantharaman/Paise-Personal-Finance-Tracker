from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from hashlib import sha256
from threading import Lock
from time import monotonic

MAX_FAILED_ATTEMPTS = 5
ATTEMPT_WINDOW_SECONDS = 15 * 60
CLEANUP_INTERVAL_SECONDS = 60


@dataclass
class _AttemptBucket:
    failures: deque[float] = field(default_factory=deque)
    in_flight: int = 0


class LoginAttemptLimiter:
    """Per-process limiter; state is not shared across workers or restarts."""

    def __init__(
        self,
        max_attempts: int = MAX_FAILED_ATTEMPTS,
        window_seconds: int = ATTEMPT_WINDOW_SECONDS,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._clock = clock
        self._lock = Lock()
        self._buckets: dict[str, _AttemptBucket] = {}
        self._next_cleanup = 0.0

    def begin_attempt(self, username: str) -> bool:
        key = self._key(username)
        now = self._clock()
        with self._lock:
            self._cleanup_expired_buckets(now)
            bucket = self._buckets.setdefault(key, _AttemptBucket())
            self._expire_failures(bucket, now)
            if len(bucket.failures) + bucket.in_flight >= self.max_attempts:
                return False
            bucket.in_flight += 1
            return True

    def finish_attempt(self, username: str, succeeded: bool | None) -> None:
        key = self._key(username)
        now = self._clock()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                return

            bucket.in_flight = max(0, bucket.in_flight - 1)
            self._expire_failures(bucket, now)
            if succeeded is True:
                bucket.failures.clear()
            elif succeeded is False:
                bucket.failures.append(now)

            if not bucket.failures and not bucket.in_flight:
                self._buckets.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
            self._next_cleanup = 0.0

    @staticmethod
    def _key(username: str) -> str:
        normalized = username.strip().casefold().encode("utf-8")
        return sha256(normalized).hexdigest()

    def _expire_failures(self, bucket: _AttemptBucket, now: float) -> None:
        while bucket.failures and now - bucket.failures[0] >= self.window_seconds:
            bucket.failures.popleft()

    def _cleanup_expired_buckets(self, now: float) -> None:
        if now < self._next_cleanup:
            return

        self._next_cleanup = now + CLEANUP_INTERVAL_SECONDS
        expired_keys = []
        for key, bucket in self._buckets.items():
            self._expire_failures(bucket, now)
            if not bucket.failures and not bucket.in_flight:
                expired_keys.append(key)

        for key in expired_keys:
            self._buckets.pop(key, None)


login_attempt_limiter = LoginAttemptLimiter()
