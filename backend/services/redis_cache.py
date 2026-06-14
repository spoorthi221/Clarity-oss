"""
Redis Cache Service
====================
Shared cache for background services (event monitor, news service).
Prevents API hammering at startup and across server restarts.

Production patterns:
- TTL-based expiry (stale data auto-expires)
- SETNX-based refresh locks (prevents thundering herd)
- Graceful fallback to in-memory dict when Redis is down
- JSON serialization (debuggable, language-agnostic)

Used by: LiveEventMonitor, NewsMarketService
"""

import json
import logging
import time
from typing import Any, Optional

logger = logging.getLogger(__name__)

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    logger.warning("redis package not installed — using in-memory cache only")


class RedisCache:
    """
    Lightweight Redis cache with graceful fallback.

    Usage:
        cache = RedisCache()
        cache.set("key", {"data": 123}, ttl=900)  # 15 min TTL
        data = cache.get("key")  # returns dict or None

        # Distributed lock (prevents thundering herd)
        if cache.acquire_refresh_lock("my_lock", ttl=120):
            ... do expensive work ...
            cache.release_refresh_lock("my_lock")
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._redis = None
        self._memory_cache: dict = {}  # Fallback when Redis is down
        self._memory_expiry: dict = {}  # Track TTLs for in-memory cache

        if REDIS_AVAILABLE:
            try:
                import os
                self._redis = redis.Redis(
                    host=os.getenv("REDIS_HOST", "localhost"),
                    port=int(os.getenv("REDIS_PORT", "6379")),
                    db=int(os.getenv("REDIS_DB", "0")),
                    decode_responses=True,
                    socket_connect_timeout=2,
                    socket_timeout=2,
                )
                self._redis.ping()
                logger.info("✅ RedisCache connected")
            except Exception as e:
                logger.warning(
                    "SECURITY WARNING: Redis not available — using in-memory cache. "
                    "Rate limiting will NOT work across multiple server instances."
                )
                logger.debug(f"Redis connection error detail: {e}")
                self._redis = None

    # -- Core Operations --

    def set(self, key: str, value: Any, ttl: int = 900) -> bool:
        """
        Store a value with TTL (seconds). Default 15 min.
        Serializes to JSON automatically.
        """
        try:
            serialized = json.dumps(value, default=str)
        except (TypeError, ValueError) as e:
            logger.error(f"Cache serialization error for {key}: {e}")
            return False

        # Try Redis first
        if self._redis:
            try:
                self._redis.setex(key, ttl, serialized)
                return True
            except Exception as e:
                logger.warning(f"Redis SET failed for {key}: {e}")

        # Fallback: in-memory
        self._memory_cache[key] = serialized
        self._memory_expiry[key] = time.time() + ttl
        return True

    def get(self, key: str) -> Optional[Any]:
        """
        Retrieve a value. Returns deserialized Python object or None.
        """
        raw = None

        # Try Redis first
        if self._redis:
            try:
                raw = self._redis.get(key)
            except Exception as e:
                logger.warning(f"Redis GET failed for {key}: {e}")

        # Fallback: in-memory
        if raw is None:
            if key in self._memory_cache:
                # Check TTL
                if self._memory_expiry.get(key, 0) > time.time():
                    raw = self._memory_cache[key]
                else:
                    # Expired
                    del self._memory_cache[key]
                    self._memory_expiry.pop(key, None)

        if raw is None:
            return None

        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return None

    def delete(self, key: str) -> bool:
        """Delete a key."""
        if self._redis:
            try:
                self._redis.delete(key)
            except Exception:
                pass
        self._memory_cache.pop(key, None)
        self._memory_expiry.pop(key, None)
        return True

    # -- Distributed Locking (prevents thundering herd) --

    def acquire_refresh_lock(self, lock_key: str, ttl: int = 120) -> bool:
        """
        Try to acquire a SETNX-based lock. Returns True if acquired.
        TTL ensures lock auto-releases if holder crashes.
        Only one instance/worker can hold the lock at a time.
        """
        if self._redis:
            try:
                acquired = self._redis.set(lock_key, "1", nx=True, ex=ttl)
                return bool(acquired)
            except Exception as e:
                logger.warning(f"Redis lock acquire failed: {e}")

        # In-memory fallback: always allow (single instance)
        return True

    def release_refresh_lock(self, lock_key: str):
        """Release a refresh lock."""
        if self._redis:
            try:
                self._redis.delete(lock_key)
            except Exception:
                pass

    # -- Health --

    @property
    def is_redis_connected(self) -> bool:
        if not self._redis:
            return False
        try:
            self._redis.ping()
            return True
        except Exception:
            return False

    @classmethod
    def validate_for_production(cls, app_env: str):
        """
        Check that Redis is available in non-dev environments.
        Logs an error if Redis is down and we're not in dev/local/test.
        """
        _dev_envs = ("development", "dev", "local", "test")
        instance = cls()
        if not instance.is_redis_connected:
            if app_env.lower() not in _dev_envs:
                logger.error(
                    "PRODUCTION ERROR: Redis is not available. "
                    "Rate limiting, distributed locks, and shared caching will not work. "
                    "Set REDIS_HOST and REDIS_PORT environment variables."
                )
            else:
                logger.info(
                    "Redis not connected (acceptable in %s environment). "
                    "Using in-memory fallback.", app_env
                )
        else:
            logger.info("Redis connectivity check passed for %s environment.", app_env)

    def get_status(self) -> dict:
        return {
            "redis_connected": self.is_redis_connected,
            "memory_cache_keys": len(self._memory_cache),
            "backend": "redis" if self.is_redis_connected else "in-memory",
        }
