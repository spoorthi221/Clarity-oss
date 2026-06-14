"""
Retry utility with exponential backoff for transient errors.
Used by the document pipeline for classification and parsing steps.
"""

import asyncio
import logging
from functools import wraps
from typing import Tuple, Type

logger = logging.getLogger(__name__)

# HTTP status codes that are considered transient and worth retrying
TRANSIENT_STATUS_CODES = {429, 500, 502, 503}

# Exception class names / substrings that indicate transient errors
TRANSIENT_ERROR_INDICATORS = (
    "rate_limit",
    "rate limit",
    "overloaded",
    "timeout",
    "timed out",
    "connection",
    "temporarily unavailable",
    "internal server error",
    "bad gateway",
    "service unavailable",
    "429",
    "500",
    "502",
    "503",
)

# Exception substrings that indicate non-retryable errors
NON_RETRYABLE_INDICATORS = (
    "bad request",
    "invalid",
    "validation",
    "400",
    "401",
    "403",
    "404",
    "not found",
    "permission denied",
    "authentication",
)


def _is_transient_error(exc: Exception) -> bool:
    """Determine if an exception is a transient error worth retrying."""
    err_str = str(exc).lower()
    exc_type = type(exc).__name__.lower()

    # Check for non-retryable indicators first
    for indicator in NON_RETRYABLE_INDICATORS:
        if indicator in err_str or indicator in exc_type:
            return False

    # Check for explicit transient indicators
    for indicator in TRANSIENT_ERROR_INDICATORS:
        if indicator in err_str or indicator in exc_type:
            return True

    # Check for status_code attribute (common in HTTP client exceptions)
    status_code = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if status_code and int(status_code) in TRANSIENT_STATUS_CODES:
        return True

    return False


async def retry_async(
    coro_func,
    *args,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    operation_name: str = "operation",
    **kwargs,
):
    """
    Retry an async function with exponential backoff.

    Only retries on transient errors (network issues, rate limits, 5xx).
    Does NOT retry on 400/validation errors.

    Args:
        coro_func: The async function to call.
        *args: Positional arguments for the function.
        max_attempts: Maximum number of attempts (default 3).
        base_delay: Base delay in seconds (doubles each retry: 1s, 2s, 4s).
        operation_name: Human-readable name for logging.
        **kwargs: Keyword arguments for the function.

    Returns:
        The result of the successful call.

    Raises:
        The last exception if all attempts fail.
    """
    last_exception = None

    for attempt in range(1, max_attempts + 1):
        try:
            return await coro_func(*args, **kwargs)
        except Exception as exc:
            last_exception = exc

            if attempt >= max_attempts:
                logger.error(
                    f"{operation_name} failed after {max_attempts} attempts: {exc}",
                    exc_info=True,
                )
                raise

            if not _is_transient_error(exc):
                logger.error(
                    f"{operation_name} failed with non-retryable error: {exc}",
                    exc_info=True,
                )
                raise

            delay = base_delay * (2 ** (attempt - 1))
            logger.warning(
                f"{operation_name} failed (attempt {attempt}/{max_attempts}), "
                f"retrying in {delay}s: {exc}"
            )
            await asyncio.sleep(delay)

    raise last_exception  # type: ignore[misc]
