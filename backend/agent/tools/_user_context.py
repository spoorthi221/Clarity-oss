"""
User Context for Vault Tools
==============================
Thread-safe context variable to pass user_id to tool instances
without mutating shared singleton state.

This fixes the race condition where concurrent requests would
overwrite each other's user_id on shared tool singletons.
"""

import contextvars
import logging

logger = logging.getLogger(__name__)

# Thread-safe context variable — each async task gets its own value
_current_user_id: contextvars.ContextVar[str] = contextvars.ContextVar(
    "vault_tool_user_id", default=""
)


def set_current_user_id(user_id: str) -> contextvars.Token:
    """Set the current user_id for this async context. Returns a reset token."""
    logger.debug(f"[UserContext] Setting user_id={user_id}")
    return _current_user_id.set(user_id)


def get_current_user_id() -> str:
    """Get the current user_id from async context."""
    return _current_user_id.get()


def reset_current_user_id(token: contextvars.Token):
    """Reset user_id to its previous value (for cleanup)."""
    _current_user_id.reset(token)


def resolve_user_id(config=None, tool_instance=None) -> str:
    """
    Resolve user_id with proper priority:
    1. LangGraph config (if passed correctly)
    2. Context variable (thread-safe, set by base agent)
    3. Tool instance attribute (legacy fallback — NOT thread-safe)

    Returns empty string if no user_id found.
    """
    # Priority 1: LangGraph config
    config_uid = None
    if config:
        try:
            config_uid = config.get("configurable", {}).get("user_id")
        except (AttributeError, TypeError):
            pass

    # Priority 2: Context variable (thread-safe)
    ctx_uid = get_current_user_id()

    # Priority 3: Instance attribute (legacy, not thread-safe)
    attr_uid = getattr(tool_instance, "_user_id", None) if tool_instance else None

    user_id = config_uid or ctx_uid or attr_uid or ""

    if user_id:
        logger.debug(f"[UserContext] Resolved user_id={user_id} (config={config_uid}, ctx={ctx_uid}, attr={attr_uid})")
    else:
        logger.warning(f"[UserContext] No user_id found! config={config_uid}, ctx={ctx_uid}, attr={attr_uid}")

    return user_id
