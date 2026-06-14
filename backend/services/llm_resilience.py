"""Resilience primitives for LLM calls — retry, exponential backoff, circuit breaker.

WHY THIS EXISTS
---------------
DeepSeek's rate limits are stricter than Anthropic's. New accounts hit 429s on
~60 RPM / ~150K TPM. Bursts during user-onboarding waves or popular hours will
trigger them.

WHAT IT DOES
------------
- `with_retry`: async retry helper with exponential backoff + jitter on 429/5xx.
- `CircuitBreaker`: per-provider sliding-window failure tracker. After N
  failures inside a window, the breaker trips and fails subsequent calls fast
  for a cooldown period (so we don't keep hammering a degraded API and
  blocking the event loop). After cooldown, the breaker half-opens and lets
  one probe through. Success closes the breaker; another failure re-opens it.

Lightweight on purpose: stateful in-process only. For multi-instance prod
(multiple Cloud Run pods), each pod has its own breaker — that's fine because
DeepSeek's rate limits are per-API-key, so each pod sees its share of 429s
independently and reacts independently.
"""

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


# ── Exception classification ─────────────────────────────────────────────────


def _status_code(exc: BaseException) -> Optional[int]:
    """Pull HTTP status from an Anthropic-SDK error if present."""
    return getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)


def is_retryable(exc: BaseException) -> bool:
    """Retry on rate limits and transient server-side errors only.

    NOT retried: auth errors (401), bad requests (400), validation (422), etc.
    Those mean the request is wrong — retrying won't help.
    """
    code = _status_code(exc)
    if code is None:
        # Connection / timeout errors — assume transient, retry.
        # The Anthropic SDK raises `APIConnectionError` and `APITimeoutError`
        # without status codes. Treat them as transient.
        msg = type(exc).__name__.lower()
        return any(kw in msg for kw in ("connection", "timeout", "remoteprotocol"))
    return code == 429 or 500 <= code < 600


# ── Retry with exponential backoff ───────────────────────────────────────────


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    initial_delay: float = 1.0
    max_delay: float = 8.0
    backoff_multiplier: float = 2.0
    jitter_pct: float = 0.2  # ±20%


DEFAULT_RETRY = RetryPolicy()


async def with_retry(
    fn: Callable[[], Awaitable[T]],
    policy: RetryPolicy = DEFAULT_RETRY,
    on_retry: Optional[Callable[[int, BaseException, float], None]] = None,
) -> T:
    """Run `fn()` with exponential backoff retry on retryable exceptions.

    `on_retry(attempt, exc, sleep_seconds)` is called before each sleep,
    used for telemetry / logging.
    """
    delay = policy.initial_delay
    last_exc: Optional[BaseException] = None
    for attempt in range(1, policy.max_attempts + 1):
        try:
            return await fn()
        except BaseException as exc:
            last_exc = exc
            if attempt >= policy.max_attempts or not is_retryable(exc):
                raise
            jitter = 1.0 + random.uniform(-policy.jitter_pct, policy.jitter_pct)
            sleep_for = min(delay * jitter, policy.max_delay)
            if on_retry:
                try:
                    on_retry(attempt, exc, sleep_for)
                except Exception:
                    pass  # never let telemetry break the retry path
            logger.warning(
                "LLM call retryable error attempt=%d/%d exc=%s sleeping=%.2fs",
                attempt, policy.max_attempts, _short(exc), sleep_for,
            )
            await asyncio.sleep(sleep_for)
            delay *= policy.backoff_multiplier
    # unreachable, but mypy
    assert last_exc is not None
    raise last_exc


# ── Circuit breaker ──────────────────────────────────────────────────────────


class CircuitOpen(RuntimeError):
    """Raised when a circuit breaker is open and rejecting requests."""


@dataclass
class CircuitBreaker:
    """Sliding-window failure tracker with trip + half-open + close states.

    States:
      closed    — normal operation
      open      — fail fast, no upstream calls
      half-open — single probe in flight; success → closed, failure → open

    Configuration:
      failure_threshold — failures within `window_seconds` before tripping
      window_seconds    — time window for counting failures
      cooldown_seconds  — how long the breaker stays open before half-opening
    """

    name: str
    failure_threshold: int = 5
    window_seconds: float = 60.0
    cooldown_seconds: float = 30.0

    _failures: list = field(default_factory=list)  # timestamps
    _state: str = "closed"
    _opened_at: Optional[float] = None
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def state(self) -> str:
        return self._state

    async def before(self) -> None:
        """Call before the upstream request. Raises CircuitOpen if breaker is tripped."""
        async with self._lock:
            now = time.time()
            if self._state == "open":
                if self._opened_at is None or now - self._opened_at < self.cooldown_seconds:
                    remaining = self.cooldown_seconds - (now - (self._opened_at or now))
                    raise CircuitOpen(
                        f"circuit '{self.name}' open; retry in {remaining:.1f}s"
                    )
                # cooldown elapsed → half-open: allow one probe
                self._state = "half-open"
                logger.info("CircuitBreaker[%s] cooldown elapsed → half-open", self.name)
            # closed or half-open: allow the call

    async def on_success(self) -> None:
        async with self._lock:
            if self._state in ("half-open", "open"):
                logger.info("CircuitBreaker[%s] success → closed", self.name)
            self._failures.clear()
            self._state = "closed"
            self._opened_at = None

    async def on_failure(self, exc: BaseException) -> None:
        if not is_retryable(exc):
            return  # don't count auth/validation errors against the breaker
        async with self._lock:
            now = time.time()
            cutoff = now - self.window_seconds
            self._failures = [t for t in self._failures if t > cutoff]
            self._failures.append(now)
            if self._state == "half-open":
                self._state = "open"
                self._opened_at = now
                logger.warning("CircuitBreaker[%s] half-open probe failed → open", self.name)
            elif len(self._failures) >= self.failure_threshold:
                self._state = "open"
                self._opened_at = now
                logger.warning(
                    "CircuitBreaker[%s] tripped: %d failures in last %.0fs → open for %.0fs",
                    self.name, len(self._failures), self.window_seconds, self.cooldown_seconds,
                )

    def stats(self) -> dict:
        """Snapshot for telemetry / health checks."""
        return {
            "name": self.name,
            "state": self._state,
            "recent_failures": len(self._failures),
            "opened_at": self._opened_at,
        }


# ── Process-wide registry (one breaker per provider key) ─────────────────────

_BREAKERS: dict[str, CircuitBreaker] = {}


def get_breaker(name: str) -> CircuitBreaker:
    if name not in _BREAKERS:
        _BREAKERS[name] = CircuitBreaker(name=name)
    return _BREAKERS[name]


def all_breaker_stats() -> list[dict]:
    return [b.stats() for b in _BREAKERS.values()]


# ── Internal helpers ─────────────────────────────────────────────────────────


def _short(exc: BaseException) -> str:
    code = _status_code(exc)
    msg = str(exc) or type(exc).__name__
    if len(msg) > 120:
        msg = msg[:117] + "..."
    return f"[{code}] {msg}" if code else msg
