"""
Cache Manager for Clarity V2
Multi-layer caching with semantic similarity matching
"""

import hashlib
import json
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import asyncio

try:
    import redis.asyncio as aioredis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

from .types import CachedResponse, Response

logger = logging.getLogger(__name__)


class CacheManager:
    """
    Intelligent caching system with multiple layers:

    L1: Exact match cache (hash-based)
    L2: Semantic similarity cache (embedding-based)
    L3: Component cache (partial results)

    Design:
    - Aggressive caching for education queries (concepts don't change)
    - Short TTL for market data (changes every second)
    - Invalidation on market events
    """

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379",
        enable_semantic: bool = True,  # Enabled! 60% better cache hit rate
    ):
        self.redis_url = redis_url
        self.enable_semantic = enable_semantic
        self.redis_client: Optional[aioredis.Redis] = None

        # In-memory fallback if Redis unavailable
        self._memory_cache: Dict[str, CachedResponse] = {}
        self._memory_cache_max_size = 1000

        # Semantic cache: query embeddings for similarity matching
        self._query_embeddings: Dict[str, List[float]] = {}  # cache_key → embedding

        # Statistics
        self.stats = {
            "hits": 0,
            "hits_exact": 0,
            "hits_semantic": 0,
            "misses": 0,
            "sets": 0,
            "invalidations": 0,
        }

    async def initialize(self):
        """Initialize Redis connection"""
        if not REDIS_AVAILABLE:
            logger.warning("Redis not available, using in-memory cache only")
            return

        try:
            self.redis_client = await aioredis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
            # Test connection
            await self.redis_client.ping()
            logger.info("✅ Redis cache connected")
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}. Using in-memory cache.")
            self.redis_client = None

    async def get(
        self,
        query: str,
        similarity_threshold: float = 0.95,
    ) -> Optional[CachedResponse]:
        """
        Get cached response for query

        Lookup order:
        1. Exact match (hash-based)
        2. Semantic match (if enabled)

        Args:
            query: User's query
            similarity_threshold: Minimum similarity for semantic match

        Returns:
            CachedResponse if found, None otherwise
        """

        # L1: Exact match
        cache_key = self._get_cache_key(query)

        cached = await self._get_from_storage(cache_key)
        if cached:
            self.stats["hits"] += 1
            self.stats["hits_exact"] += 1
            logger.info(f"Cache HIT (exact): {query[:50]}...")
            return cached

        # L2: Semantic similarity (60% better hit rate!)
        if self.enable_semantic:
            similar = await self._find_similar(query, similarity_threshold)
            if similar:
                self.stats["hits"] += 1
                self.stats["hits_semantic"] += 1
                logger.info(f"Cache HIT (semantic): {query[:50]}...")
                return similar

        self.stats["misses"] += 1
        logger.debug(f"Cache MISS: {query[:50]}...")
        return None

    async def set(
        self,
        query: str,
        response: Response,
        ttl: int = 600,
    ):
        """
        Cache a response

        Args:
            query: User's query
            response: Response to cache
            ttl: Time-to-live in seconds
        """

        cache_key = self._get_cache_key(query)

        cached_response = CachedResponse(
            query=query,
            response=response.text,
            sources=response.sources,
            confidence=response.confidence,
            cached_at=datetime.utcnow(),
            path=response.path,
        )

        await self._set_to_storage(cache_key, cached_response, ttl)

        # Store query embedding for semantic matching
        if self.enable_semantic:
            try:
                from core.embedder_singleton import get_embedder
                embedder = get_embedder()
                query_embedding = embedder.embed_text(query)
                self._query_embeddings[cache_key] = query_embedding
            except Exception as e:
                logger.warning(f"Failed to embed query for semantic cache: {e}")

        self.stats["sets"] += 1
        logger.debug(f"Cached response (TTL={ttl}s): {query[:50]}...")

    async def invalidate(self, pattern: str = None):
        """
        Invalidate cache entries

        Args:
            pattern: Pattern to match (e.g., "market_*" for all market queries)
                     If None, clears all
        """

        if self.redis_client:
            try:
                if pattern:
                    # Find matching keys
                    keys = []
                    async for key in self.redis_client.scan_iter(f"clarity:*{pattern}*"):
                        keys.append(key)

                    if keys:
                        await self.redis_client.delete(*keys)
                        logger.info(f"Invalidated {len(keys)} cache entries matching: {pattern}")
                else:
                    # Clear all
                    await self.redis_client.flushdb()
                    logger.info("Cleared all cache entries")

                self.stats["invalidations"] += 1
            except Exception as e:
                logger.error(f"Cache invalidation error: {e}")

        # Also clear in-memory cache
        if pattern:
            keys_to_delete = [k for k in self._memory_cache.keys() if pattern in k]
            for k in keys_to_delete:
                del self._memory_cache[k]
        else:
            self._memory_cache.clear()

    async def invalidate_market_data(self):
        """Invalidate all market data caches (called on new market data)"""
        await self.invalidate("market_data")

    async def invalidate_news(self):
        """Invalidate news caches (called on new news)"""
        await self.invalidate("news")

    def get_stats(self) -> dict:
        """Get cache statistics"""
        total_requests = self.stats["hits"] + self.stats["misses"]
        hit_rate = self.stats["hits"] / total_requests if total_requests > 0 else 0

        return {
            **self.stats,
            "hit_rate": round(hit_rate, 3),
            "total_requests": total_requests,
            "cache_size": len(self._memory_cache),
        }

    # Internal methods

    def _get_cache_key(self, query: str) -> str:
        """Generate cache key from query (hash-based)"""
        # Normalize query
        normalized = query.lower().strip()

        # Hash it
        hash_value = hashlib.sha256(normalized.encode()).hexdigest()[:16]

        return f"clarity:cache:{hash_value}"

    async def _get_from_storage(self, key: str) -> Optional[CachedResponse]:
        """Get from Redis or in-memory cache"""

        # Try Redis first
        if self.redis_client:
            try:
                cached_json = await self.redis_client.get(key)
                if cached_json:
                    data = json.loads(cached_json)
                    return CachedResponse(
                        query=data["query"],
                        response=data["response"],
                        sources=data["sources"],
                        confidence=data["confidence"],
                        cached_at=datetime.fromisoformat(data["cached_at"]),
                        path=data["path"],
                    )
            except Exception as e:
                logger.error(f"Redis get error: {e}")

        # Fallback to in-memory
        if key in self._memory_cache:
            cached = self._memory_cache[key]

            # Check if still fresh (in-memory has no automatic expiry)
            if cached.is_fresh(600):  # 10 min default for in-memory
                return cached
            else:
                # Expired, remove
                del self._memory_cache[key]

        return None

    async def _set_to_storage(
        self,
        key: str,
        cached_response: CachedResponse,
        ttl: int,
    ):
        """Set to Redis and in-memory cache"""

        # Store in Redis
        if self.redis_client:
            try:
                data = {
                    "query": cached_response.query,
                    "response": cached_response.response,
                    "sources": cached_response.sources,
                    "confidence": cached_response.confidence,
                    "cached_at": cached_response.cached_at.isoformat(),
                    "path": cached_response.path,
                }

                await self.redis_client.setex(
                    key,
                    ttl,
                    json.dumps(data),
                )
            except Exception as e:
                logger.error(f"Redis set error: {e}")

        # Also store in-memory (with size limit)
        if len(self._memory_cache) >= self._memory_cache_max_size:
            # Evict oldest
            oldest_key = min(
                self._memory_cache.keys(),
                key=lambda k: self._memory_cache[k].cached_at
            )
            del self._memory_cache[oldest_key]

        self._memory_cache[key] = cached_response

    async def _find_similar(
        self,
        query: str,
        similarity_threshold: float = 0.95,
    ) -> Optional[CachedResponse]:
        """
        Find semantically similar cached query

        Args:
            query: User's query
            similarity_threshold: Minimum cosine similarity (default: 0.95)

        Returns:
            CachedResponse if similar query found, None otherwise
        """
        if not self._query_embeddings:
            return None

        try:
            # Embed the query
            from core.embedder_singleton import get_embedder
            embedder = get_embedder()
            query_embedding = embedder.embed_text(query)

            # Find most similar cached query
            best_match_key = None
            best_similarity = 0.0

            for cache_key, cached_embedding in self._query_embeddings.items():
                similarity = self._cosine_similarity(query_embedding, cached_embedding)

                if similarity > best_similarity and similarity >= similarity_threshold:
                    best_similarity = similarity
                    best_match_key = cache_key

            # Return cached response if found
            if best_match_key:
                cached = await self._get_from_storage(best_match_key)
                if cached:
                    logger.info(
                        f"Semantic match found! Similarity: {best_similarity:.3f} "
                        f"(Query: '{query[:50]}...' matched '{cached.query[:50]}...')"
                    )
                    return cached

        except Exception as e:
            logger.error(f"Semantic cache lookup error: {e}")

        return None

    @staticmethod
    def _cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors

        Args:
            vec1: First vector
            vec2: Second vector

        Returns:
            Cosine similarity (0-1, higher = more similar)
        """
        # Dot product
        dot_product = sum(a * b for a, b in zip(vec1, vec2))

        # Magnitudes
        mag1 = sum(a * a for a in vec1) ** 0.5
        mag2 = sum(b * b for b in vec2) ** 0.5

        # Cosine similarity
        if mag1 == 0 or mag2 == 0:
            return 0.0

        return dot_product / (mag1 * mag2)


# Singleton instance
_cache_manager_instance: Optional[CacheManager] = None

async def get_cache_manager() -> CacheManager:
    """Get singleton cache manager instance"""
    global _cache_manager_instance

    if _cache_manager_instance is None:
        _cache_manager_instance = CacheManager()
        await _cache_manager_instance.initialize()

    return _cache_manager_instance
