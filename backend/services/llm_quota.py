"""Per-user daily LLM token quota.

WHY
---
DeepSeek V4 is cheap, but a single bad actor (or a runaway client bug) can
still drain meaningful $$$ in a day. This module caps each user's daily
token spend at a configurable limit.

HOW
---
- Redis-backed counter keyed by `llm_quota:{uid}:{YYYY-MM-DD}` with a 25-hour TTL.
- Falls back to in-memory dict if Redis isn't configured (single-instance dev).
- Limit configurable via `LLM_DAILY_TOKEN_QUOTA` env var (default 50,000 tokens
  ≈ ~50 chat queries on Flash, ≈ $0.014/day worst case).
- The check is BEFORE the call; the record is AFTER (so we know actual usage).
- A quota breach raises `LLMQuotaExceeded`. The chat endpoint catches this and
  returns a friendly 429 to the user.
"""

from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

DEFAULT_DAILY_QUOTA = 50_000  # tokens — input + output combined
KEY_PREFIX = "llm_quota"
TTL_SECONDS = 25 * 3600  # 25h so a quota that resets at midnight UTC has slack


class LLMQuotaExceeded(RuntimeError):
    """User hit their daily LLM token quota."""

    def __init__(self, user_id: str, used: int, limit: int):
        self.user_id = user_id
        self.used = used
        self.limit = limit
        super().__init__(
            f"User {user_id} has used {used}/{limit} tokens today; quota exceeded."
        )


def _today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _key(user_id: str) -> str:
    return f"{KEY_PREFIX}:{user_id}:{_today_utc()}"


def _quota_for(user_id: str) -> int:
    return int(os.getenv("LLM_DAILY_TOKEN_QUOTA") or DEFAULT_DAILY_QUOTA)


# ── In-memory fallback (dev / single-pod) ────────────────────────────────────

_memory: dict[str, int] = {}
_memory_day: str = _today_utc()
_memory_lock = threading.Lock()


def _memory_reset_if_new_day() -> None:
    global _memory, _memory_day
    today = _today_utc()
    if today != _memory_day:
        _memory = {}
        _memory_day = today


# ── Redis hookup ─────────────────────────────────────────────────────────────


def _get_redis():
    """Pull the rate-limit Redis client from main.py if available."""
    try:
        import main as _main  # type: ignore
        return getattr(_main, "_rate_limit_redis", None)
    except Exception:
        return None


# ── Public API ───────────────────────────────────────────────────────────────


def get_used(user_id: str) -> int:
    if not user_id:
        return 0
    r = _get_redis()
    if r is not None:
        try:
            v = r.get(_key(user_id))
            return int(v) if v else 0
        except Exception as e:
            logger.warning("LLM quota Redis read failed: %s", e)
            return 0
    with _memory_lock:
        _memory_reset_if_new_day()
        return _memory.get(user_id, 0)


def record_usage(user_id: str, tokens: int) -> int:
    """Record `tokens` against this user's daily counter. Returns new total."""
    if not user_id or tokens <= 0:
        return 0
    r = _get_redis()
    if r is not None:
        try:
            new_total = r.incrby(_key(user_id), tokens)
            r.expire(_key(user_id), TTL_SECONDS)
            return int(new_total)
        except Exception as e:
            logger.warning("LLM quota Redis incr failed: %s", e)
            return 0
    with _memory_lock:
        _memory_reset_if_new_day()
        _memory[user_id] = _memory.get(user_id, 0) + tokens
        return _memory[user_id]


def check_quota(user_id: str) -> None:
    """Raise LLMQuotaExceeded if this user is over today's limit. No-op for
    anonymous calls (empty user_id) — those run on app-level rate limits only.
    """
    if not user_id:
        return
    used = get_used(user_id)
    limit = _quota_for(user_id)
    if used >= limit:
        raise LLMQuotaExceeded(user_id=user_id, used=used, limit=limit)


def stats(user_id: str) -> dict:
    """Snapshot for a user — used for the GET /user/llm-quota endpoint."""
    used = get_used(user_id)
    limit = _quota_for(user_id)
    return {
        "user_id": user_id,
        "date_utc": _today_utc(),
        "used_tokens": used,
        "limit_tokens": limit,
        "remaining_tokens": max(0, limit - used),
        "reset_at_utc_midnight": True,
    }
