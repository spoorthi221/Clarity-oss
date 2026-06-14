"""Resilience smoke test — simulate 429s and verify retry + circuit breaker.

Approach: monkey-patch the Anthropic SDK's `messages.create` on a mock inner
object so we can return controlled errors and verify the wrapper behaves.
"""
import asyncio
import logging
import sys
import time
from unittest.mock import MagicMock

sys.path.insert(0, "/Users/spoorthiv/Desktop/Clarity/backend")
logging.basicConfig(level=logging.INFO, format="  %(levelname)s %(name)s: %(message)s")

from services.llm_client import _ResilientClientWrapper, _emit_telemetry  # noqa: E402
from services.llm_resilience import CircuitOpen, get_breaker  # noqa: E402


class FakeStatusError(Exception):
    """Mimic an Anthropic SDK error with a status_code."""
    def __init__(self, status_code, msg=""):
        super().__init__(msg or f"HTTP {status_code}")
        self.status_code = status_code


class _FakeMessages:
    """Async messages.create stub. Configurable per-call sequence of outcomes."""

    def __init__(self):
        self.outcomes = []  # list of (kind, value) — ('error', exc) or ('ok', resp)
        self.calls = 0

    def queue_error(self, status):
        self.outcomes.append(("error", FakeStatusError(status)))
        return self

    def queue_ok(self):
        resp = MagicMock()
        resp.usage.input_tokens = 100
        resp.usage.output_tokens = 50
        resp.usage.cache_read_input_tokens = 0
        resp.stop_reason = "end_turn"
        resp.content = [MagicMock(text="ok")]
        self.outcomes.append(("ok", resp))
        return self

    async def create(self, **kwargs):
        self.calls += 1
        if not self.outcomes:
            raise RuntimeError("test ran out of outcomes")
        kind, val = self.outcomes.pop(0)
        if kind == "error":
            raise val
        return val


class _FakeClient:
    def __init__(self):
        self.messages = _FakeMessages()


async def test_retry_then_succeed():
    """429, 429, success → 3 attempts total, returns ok."""
    print("\n── test_retry_then_succeed ──")
    breaker_name = "test_retry_succeed"
    raw = _FakeClient()
    raw.messages.queue_error(429).queue_error(429).queue_ok()
    client = _ResilientClientWrapper(raw, breaker_name=breaker_name, is_async=True)

    # Reset breaker state
    b = get_breaker(breaker_name)
    b._failures.clear(); b._state = "closed"; b._opened_at = None

    started = time.time()
    resp = await client.messages.create(model="test", max_tokens=10)
    elapsed = time.time() - started

    assert raw.messages.calls == 3, f"expected 3 calls, got {raw.messages.calls}"
    assert resp.stop_reason == "end_turn"
    print(f"  ✓ 3 attempts (2 retries on 429), final ok in {elapsed:.1f}s, breaker={b.state}")
    assert b.state == "closed"


async def test_non_retryable_no_retry():
    """401 → no retry, raises immediately."""
    print("\n── test_non_retryable_no_retry ──")
    breaker_name = "test_401"
    raw = _FakeClient()
    raw.messages.queue_error(401)
    client = _ResilientClientWrapper(raw, breaker_name=breaker_name, is_async=True)

    b = get_breaker(breaker_name); b._failures.clear(); b._state = "closed"; b._opened_at = None

    raised = None
    try:
        await client.messages.create(model="test", max_tokens=10)
    except FakeStatusError as e:
        raised = e

    assert raised is not None and raised.status_code == 401
    assert raw.messages.calls == 1, f"401 should not retry; got {raw.messages.calls} calls"
    assert b.state == "closed", f"401 should not trip breaker; got {b.state}"
    print(f"  ✓ 401 raised immediately, no retry, breaker stays closed")


async def test_circuit_trips_after_burst():
    """5 consecutive 429s in a window → circuit opens; next call rejected fast."""
    print("\n── test_circuit_trips_after_burst ──")
    breaker_name = "test_burst"
    b = get_breaker(breaker_name)
    b._failures.clear(); b._state = "closed"; b._opened_at = None
    b.failure_threshold = 5
    b.window_seconds = 60.0
    b.cooldown_seconds = 30.0

    # Simulate 5 separate calls that each fail their max_attempts (3 tries each)
    # = 5 different "calls", each fails out and registers a failure.
    raw = _FakeClient()
    client = _ResilientClientWrapper(raw, breaker_name=breaker_name, is_async=True)

    for i in range(5):
        raw.messages.queue_error(429).queue_error(429).queue_error(429)
        try:
            await client.messages.create(model="test", max_tokens=10)
        except FakeStatusError:
            pass

    print(f"  breaker after 5 failed calls: state={b.state}, failures={len(b._failures)}")
    assert b.state == "open", f"expected open, got {b.state}"

    # Next call should be rejected fast — no upstream call made.
    raw.messages.calls = 0
    raised_circuit = False
    try:
        await client.messages.create(model="test", max_tokens=10)
    except CircuitOpen:
        raised_circuit = True

    assert raised_circuit, "expected CircuitOpen"
    assert raw.messages.calls == 0, f"breaker open should bypass upstream; got {raw.messages.calls} calls"
    print(f"  ✓ circuit open → next call rejected fast (0 upstream calls)")


async def test_half_open_recovery():
    """After cooldown, breaker half-opens and a successful probe closes it."""
    print("\n── test_half_open_recovery ──")
    breaker_name = "test_recover"
    b = get_breaker(breaker_name)
    b._failures.clear(); b._state = "closed"; b._opened_at = None
    b.failure_threshold = 2
    b.window_seconds = 60.0
    b.cooldown_seconds = 0.5  # short for testing

    raw = _FakeClient()
    client = _ResilientClientWrapper(raw, breaker_name=breaker_name, is_async=True)

    # Trip it
    for _ in range(2):
        raw.messages.queue_error(429).queue_error(429).queue_error(429)
        try:
            await client.messages.create(model="test", max_tokens=10)
        except FakeStatusError:
            pass
    assert b.state == "open"
    print(f"  tripped: state={b.state}")

    # Wait past cooldown
    await asyncio.sleep(0.6)

    # Probe should succeed → close
    raw.messages.queue_ok()
    resp = await client.messages.create(model="test", max_tokens=10)
    assert resp.stop_reason == "end_turn"
    assert b.state == "closed"
    print(f"  ✓ probe succeeded → state={b.state}")


async def main():
    await test_retry_then_succeed()
    await test_non_retryable_no_retry()
    await test_circuit_trips_after_burst()
    await test_half_open_recovery()
    print("\nAll resilience tests passed ✓")


if __name__ == "__main__":
    # Speed up tests: shrink retry sleeps for the test run
    import services.llm_resilience as _r
    _r.DEFAULT_RETRY = _r.RetryPolicy(
        max_attempts=3, initial_delay=0.05, max_delay=0.1,
        backoff_multiplier=2.0, jitter_pct=0.0,
    )
    asyncio.run(main())
