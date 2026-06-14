"""
LLM client factory — single point of control for which provider serves Claude-API calls.

WHY THIS EXISTS
---------------
Clarity's services were originally written against Anthropic's SDK. DeepSeek V4
ships an Anthropic-compatible endpoint at https://api.deepseek.com/anthropic, so
we can keep the SDK and just point it at a different base URL — no per-callsite
rewrite needed.

USAGE
-----
    from services.llm_client import get_llm_client, get_sync_llm_client, get_chat_anthropic

    # Async (most services)
    client = get_llm_client()
    resp = await client.messages.create(model=settings.llm_model, ...)

    # Sync (rare)
    client = get_sync_llm_client()

    # LangChain ChatAnthropic (react_agent)
    llm = get_chat_anthropic(model=settings.llm_model, temperature=0.3)

PROVIDERS
---------
- "deepseek" (default): points the Anthropic SDK at DeepSeek V4's compat endpoint.
  Supports tool use, streaming, system prompts, thinking mode.
  Does NOT support: vision/images, cache_control, anthropic-beta headers.
- "anthropic": real Anthropic API (legacy / for vision fallback).

VISION / PDF FALLBACK
---------------------
DeepSeek's compat endpoint does not accept image/PDF blocks. The document parser's
Claude-vision OCR fallback uses get_anthropic_vision_client() instead, which always
talks to real Anthropic when ANTHROPIC_API_KEY is set; if not set, that fallback
path will return None and the parser must skip it.
"""

import json
import logging
import os
import time
from typing import Optional

from .llm_resilience import (
    CircuitOpen,
    DEFAULT_RETRY,
    RetryPolicy,
    get_breaker,
    with_retry,
)
from .llm_quota import LLMQuotaExceeded, check_quota, record_usage

logger = logging.getLogger(__name__)
telemetry = logging.getLogger("clarity.llm.telemetry")

DEEPSEEK_ANTHROPIC_BASE_URL = "https://api.deepseek.com/anthropic"

# Auto-failover model mapping — used when LLM_AUTO_FAILOVER=true and the
# DeepSeek circuit breaker trips. Calls switch to Anthropic transparently
# (~10× more expensive — explicitly opt-in via env var to avoid bill surprise).
FAILOVER_MODEL_MAP = {
    "deepseek-v4-pro":   "claude-sonnet-4-6",
    "deepseek-v4-flash": "claude-haiku-4-5-20251001",
}


def _failover_enabled() -> bool:
    return (os.getenv("LLM_AUTO_FAILOVER") or "false").strip().lower() in ("1", "true", "yes", "on")

# DeepSeek V4 defaults to thinking mode ON via the Anthropic-compat endpoint, which
# (a) burns max_tokens on a chain-of-thought trace before any visible text,
# (b) returns ThinkingBlocks that crash callers doing `response.content[0].text`.
# We disable thinking by default for every call. Pass thinking={"type":"enabled"}
# explicitly when you actually want reasoning.
_DISABLE_THINKING = {"type": "disabled"}


def _emit_telemetry(event: dict) -> None:
    """Emit a structured JSON line for one LLM call. Cloud Run + Sentry parse JSON."""
    try:
        telemetry.info(json.dumps(event, default=str))
    except Exception:
        # never let telemetry break the call path
        pass


async def _failover_to_anthropic(kwargs: dict, started_at: float, user_id: str):
    """Transparently re-issue a DeepSeek call against real Anthropic.

    Translates the model name (deepseek-v4-pro → claude-sonnet, deepseek-v4-flash
    → claude-haiku), strips DeepSeek-only params (e.g. thinking), and calls
    the un-wrapped Anthropic SDK directly so we don't trip the Anthropic
    breaker on the failover path. Records token usage just like the primary path.
    """
    from anthropic import AsyncAnthropic

    fail_kwargs = dict(kwargs)
    original_model = fail_kwargs.get("model", "")
    fail_kwargs["model"] = FAILOVER_MODEL_MAP.get(original_model, "claude-haiku-4-5-20251001")
    # Anthropic native doesn't take `thinking={"type":"disabled"}` — that's a DeepSeek-only param.
    fail_kwargs.pop("thinking", None)

    client = AsyncAnthropic(api_key=_anthropic_key())
    response = await client.messages.create(**fail_kwargs)

    usage = getattr(response, "usage", None)
    if usage and user_id:
        tokens = (getattr(usage, "input_tokens", 0) or 0) + (getattr(usage, "output_tokens", 0) or 0)
        if tokens > 0:
            try:
                record_usage(user_id, tokens)
            except Exception:
                pass

    _emit_telemetry({
        "event": "llm_call", "ok": True, "failover_used": True,
        "original_model": original_model, "model": fail_kwargs["model"],
        "latency_ms": int((time.perf_counter() - started_at) * 1000),
        "input_tokens": getattr(usage, "input_tokens", None),
        "output_tokens": getattr(usage, "output_tokens", None),
        "stop_reason": getattr(response, "stop_reason", None),
        "breaker": "deepseek",
        "breaker_state": "open",
    })
    return response


class _ThinkingDisabledMessages:
    """Wrapper around messages.{create,stream} that:

    - Injects thinking={"type":"disabled"} (DeepSeek-only — see _DISABLE_THINKING)
    - Applies retry + exponential backoff on 429 / 5xx via with_retry
    - Trips a per-provider circuit breaker after sustained failures
    - Emits structured telemetry per call (model, latency, tokens, attempts)

    Wraps both async (AsyncAnthropic) and sync (Anthropic) Messages objects
    transparently — `await client.messages.create(...)` and the sync form both work.
    """

    def __init__(self, inner, *, breaker_name: str, is_async: bool):
        self._inner = inner
        self._breaker = get_breaker(breaker_name)
        self._is_async = is_async

    # ── Public API ───────────────────────────────────────────────────────

    def create(self, *args, **kwargs):
        kwargs.setdefault("thinking", _DISABLE_THINKING)
        if self._is_async:
            return self._async_create_with_resilience(*args, **kwargs)
        return self._sync_create_with_resilience(*args, **kwargs)

    def stream(self, *args, **kwargs):
        # Streaming bypasses retry/breaker — retry would replay tokens already
        # delivered to the client. Telemetry-only.
        kwargs.setdefault("thinking", _DISABLE_THINKING)
        return self._inner.stream(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._inner, name)

    # ── Resilience-wrapped paths ─────────────────────────────────────────

    async def _async_create_with_resilience(self, *args, **kwargs):
        # Per-user daily token quota (no-op for anonymous calls)
        from agent.tools._user_context import get_current_user_id
        user_id = get_current_user_id() or ""
        try:
            check_quota(user_id)
        except LLMQuotaExceeded as exc:
            _emit_telemetry({
                "event": "llm_call",
                "ok": False,
                "rejected_by_quota": True,
                "user_id": user_id,
                "model": kwargs.get("model"),
                "error": str(exc),
            })
            raise

        try:
            await self._breaker.before()
        except CircuitOpen as exc:
            # Auto-failover: if the DeepSeek breaker is open AND failover is enabled
            # AND we have an Anthropic key, transparently swap providers for this call.
            if (
                self._breaker.name == "deepseek"
                and _failover_enabled()
                and _anthropic_key()
            ):
                logger.warning(
                    "DeepSeek breaker open — failing over this call to Anthropic"
                )
                try:
                    return await _failover_to_anthropic(
                        kwargs, started_at=time.perf_counter(), user_id=user_id
                    )
                except Exception as fail_exc:
                    _emit_telemetry({
                        "event": "llm_call", "ok": False, "rejected_by_breaker": True,
                        "failover_attempted": True, "failover_failed": True,
                        "breaker": self._breaker.name, "model": kwargs.get("model"),
                        "error": str(fail_exc)[:200],
                    })
                    raise

            _emit_telemetry({
                "event": "llm_call",
                "ok": False,
                "rejected_by_breaker": True,
                "breaker": self._breaker.name,
                "model": kwargs.get("model"),
                "error": str(exc),
            })
            raise

        attempts_used = 0

        def _record_retry(attempt, exc, sleep_for):
            nonlocal attempts_used
            attempts_used = attempt

        started = time.perf_counter()
        try:
            response = await with_retry(
                lambda: self._inner.create(*args, **kwargs),
                policy=DEFAULT_RETRY,
                on_retry=_record_retry,
            )
        except BaseException as exc:
            await self._breaker.on_failure(exc)
            self._emit_failure(kwargs, exc, started, attempts_used)
            raise
        else:
            await self._breaker.on_success()
            # Record token usage against the user's daily quota (best-effort).
            usage = getattr(response, "usage", None)
            if usage and user_id:
                tokens = (getattr(usage, "input_tokens", 0) or 0) + (getattr(usage, "output_tokens", 0) or 0)
                if tokens > 0:
                    try:
                        record_usage(user_id, tokens)
                    except Exception as e:
                        logger.warning("quota record_usage failed: %s", e)
            self._emit_success(kwargs, response, started, attempts_used)
            return response

    def _sync_create_with_resilience(self, *args, **kwargs):
        # Sync path is rare in our codebase but still goes through the same
        # protections. We use a simple loop instead of asyncio for sync.
        from .llm_resilience import is_retryable
        import random as _rand

        # Sync breaker check (uses run_until_complete-free check via state)
        if self._breaker.state == "open" and (
            self._breaker._opened_at is not None
            and time.time() - self._breaker._opened_at < self._breaker.cooldown_seconds
        ):
            remaining = self._breaker.cooldown_seconds - (time.time() - self._breaker._opened_at)
            exc = CircuitOpen(f"circuit '{self._breaker.name}' open; retry in {remaining:.1f}s")
            _emit_telemetry({
                "event": "llm_call", "ok": False, "rejected_by_breaker": True,
                "breaker": self._breaker.name, "model": kwargs.get("model"),
                "error": str(exc),
            })
            raise exc

        delay = DEFAULT_RETRY.initial_delay
        last_exc: Optional[BaseException] = None
        started = time.perf_counter()
        for attempt in range(1, DEFAULT_RETRY.max_attempts + 1):
            try:
                response = self._inner.create(*args, **kwargs)
            except BaseException as exc:
                last_exc = exc
                if attempt >= DEFAULT_RETRY.max_attempts or not is_retryable(exc):
                    # Mark sync breaker failure (lightweight — no asyncio lock)
                    self._sync_record_failure(exc)
                    self._emit_failure(kwargs, exc, started, attempt)
                    raise
                jitter = 1.0 + _rand.uniform(-DEFAULT_RETRY.jitter_pct, DEFAULT_RETRY.jitter_pct)
                sleep_for = min(delay * jitter, DEFAULT_RETRY.max_delay)
                logger.warning(
                    "LLM (sync) retryable error attempt=%d/%d sleeping=%.2fs",
                    attempt, DEFAULT_RETRY.max_attempts, sleep_for,
                )
                time.sleep(sleep_for)
                delay *= DEFAULT_RETRY.backoff_multiplier
            else:
                self._sync_record_success()
                self._emit_success(kwargs, response, started, attempt)
                return response
        # unreachable
        if last_exc:
            raise last_exc

    # ── Sync breaker helpers (no asyncio.Lock — accept rare race) ────────

    def _sync_record_success(self) -> None:
        self._breaker._failures.clear()
        self._breaker._state = "closed"
        self._breaker._opened_at = None

    def _sync_record_failure(self, exc: BaseException) -> None:
        from .llm_resilience import is_retryable
        if not is_retryable(exc):
            return
        now = time.time()
        cutoff = now - self._breaker.window_seconds
        self._breaker._failures = [t for t in self._breaker._failures if t > cutoff]
        self._breaker._failures.append(now)
        if len(self._breaker._failures) >= self._breaker.failure_threshold:
            self._breaker._state = "open"
            self._breaker._opened_at = now
            logger.warning(
                "CircuitBreaker[%s] tripped (sync path) → open for %.0fs",
                self._breaker.name, self._breaker.cooldown_seconds,
            )

    # ── Telemetry helpers ────────────────────────────────────────────────

    def _emit_success(self, kwargs, response, started_at, attempts):
        usage = getattr(response, "usage", None)
        _emit_telemetry({
            "event": "llm_call",
            "ok": True,
            "model": kwargs.get("model"),
            "latency_ms": int((time.perf_counter() - started_at) * 1000),
            "input_tokens": getattr(usage, "input_tokens", None),
            "output_tokens": getattr(usage, "output_tokens", None),
            "cache_read_tokens": getattr(usage, "cache_read_input_tokens", None),
            "stop_reason": getattr(response, "stop_reason", None),
            "attempts": max(attempts, 1),
            "breaker": self._breaker.name,
            "breaker_state": self._breaker.state,
        })

    def _emit_failure(self, kwargs, exc, started_at, attempts):
        _emit_telemetry({
            "event": "llm_call",
            "ok": False,
            "model": kwargs.get("model"),
            "latency_ms": int((time.perf_counter() - started_at) * 1000),
            "attempts": max(attempts, 1),
            "error_type": type(exc).__name__,
            "error": str(exc)[:200],
            "breaker": self._breaker.name,
            "breaker_state": self._breaker.state,
        })


class _ResilientClientWrapper:
    """Wraps an Anthropic SDK client with:
      - thinking-disabled defaults (no-op for real Anthropic, suppresses
        DeepSeek V4's reasoning blocks)
      - retry + exponential backoff on 429 / 5xx
      - per-provider circuit breaker
      - structured per-call telemetry

    Falls through to the raw client for every other attribute (beta, models,
    etc.) so call sites that use anything beyond messages.create keep working.
    """

    def __init__(self, raw, *, breaker_name: str, is_async: bool):
        self._raw = raw
        self._messages = _ThinkingDisabledMessages(
            raw.messages, breaker_name=breaker_name, is_async=is_async
        )

    @property
    def messages(self):
        return self._messages

    def __getattr__(self, name):
        return getattr(self._raw, name)


# Backward-compat alias for the old name (in case anything imports it directly).
_DeepSeekClientWrapper = _ResilientClientWrapper


def extract_text(response) -> str:
    """Robustly extract text from a Messages API response.

    Skips ThinkingBlocks (which exist when thinking mode is on) and concatenates
    every TextBlock. Returns an empty string if the model emitted no text.
    Use this instead of `response.content[0].text` whenever the call might run
    against a thinking-capable model with thinking enabled.
    """
    parts = []
    for block in getattr(response, "content", None) or []:
        text = getattr(block, "text", None)
        if text:
            parts.append(text)
    return "".join(parts)


def _provider() -> str:
    """Return the active provider name. Defaults to 'deepseek'."""
    return (os.getenv("LLM_PROVIDER") or "deepseek").strip().lower()


def _deepseek_key() -> Optional[str]:
    return os.getenv("DEEPSEEK_API_KEY") or None


def _anthropic_key() -> Optional[str]:
    return os.getenv("ANTHROPIC_API_KEY") or None


def get_llm_client():
    """Return an AsyncAnthropic client pointed at the active provider, wrapped
    with retry + circuit breaker + telemetry. Raises if no key is configured.
    """
    from anthropic import AsyncAnthropic

    provider = _provider()
    if provider == "anthropic":
        key = _anthropic_key()
        if not key:
            raise RuntimeError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set.")
        # Anthropic also benefits from the resilience layer — same wrapper.
        # `thinking={"type":"disabled"}` is a no-op on real Anthropic for
        # non-extended-thinking models, so wrapping is safe.
        raw = AsyncAnthropic(api_key=key)
        return _ResilientClientWrapper(raw, breaker_name="anthropic", is_async=True)

    # Default: DeepSeek via Anthropic-compat
    key = _deepseek_key()
    base_url = os.getenv("DEEPSEEK_BASE_URL") or DEEPSEEK_ANTHROPIC_BASE_URL
    if not key:
        # Allow boot in dev without a key; first real call will fail clearly.
        logger.warning("LLM_PROVIDER=deepseek but DEEPSEEK_API_KEY is not set.")
    raw = AsyncAnthropic(api_key=key or "missing", base_url=base_url)
    return _ResilientClientWrapper(raw, breaker_name="deepseek", is_async=True)


def get_sync_llm_client():
    """Synchronous variant. Same routing rules + resilience as get_llm_client()."""
    from anthropic import Anthropic

    provider = _provider()
    if provider == "anthropic":
        key = _anthropic_key()
        if not key:
            raise RuntimeError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set.")
        raw = Anthropic(api_key=key)
        return _ResilientClientWrapper(raw, breaker_name="anthropic", is_async=False)

    key = _deepseek_key()
    base_url = os.getenv("DEEPSEEK_BASE_URL") or DEEPSEEK_ANTHROPIC_BASE_URL
    if not key:
        logger.warning("LLM_PROVIDER=deepseek but DEEPSEEK_API_KEY is not set.")
    raw = Anthropic(api_key=key or "missing", base_url=base_url)
    return _ResilientClientWrapper(raw, breaker_name="deepseek", is_async=False)


def get_anthropic_vision_client():
    """Real Anthropic client for vision/PDF OCR fallback.

    Returns None if ANTHROPIC_API_KEY is unset — callers must handle that
    (skip the vision fallback rather than crash).
    """
    from anthropic import AsyncAnthropic

    key = _anthropic_key()
    if not key:
        return None
    return AsyncAnthropic(api_key=key)


def get_chat_anthropic(*, model: str, temperature: float = 0.3, **kwargs):
    """LangChain ChatAnthropic factory pointed at the active provider.

    react_agent.py and similar use LangChain instead of the raw SDK.
    """
    from langchain_anthropic import ChatAnthropic

    provider = _provider()
    if provider == "anthropic":
        key = _anthropic_key()
        if not key:
            raise RuntimeError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set.")
        return ChatAnthropic(
            model=model,
            temperature=temperature,
            anthropic_api_key=key,
            **kwargs,
        )

    key = _deepseek_key()
    base_url = os.getenv("DEEPSEEK_BASE_URL") or DEEPSEEK_ANTHROPIC_BASE_URL
    return ChatAnthropic(
        model=model,
        temperature=temperature,
        anthropic_api_key=key or "missing",
        anthropic_api_url=base_url,
        **kwargs,
    )


def active_provider_label() -> str:
    """Used in startup logs."""
    p = _provider()
    if p == "anthropic":
        return "Anthropic (claude-*)"
    return f"DeepSeek V4 ({DEEPSEEK_ANTHROPIC_BASE_URL})"
