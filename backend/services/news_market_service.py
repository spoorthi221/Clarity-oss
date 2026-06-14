"""
News Market Service
==================
Fetches and caches Indian financial news using Tavily web search.
Auto-refreshes every 10 minutes via background async task.

Categories:
- Indian Market (NIFTY, SENSEX, BSE, NSE)
- Global Markets (US, Europe, Asia)
- Commodities (Oil, Gold, Metals)
- RBI/SEBI (Regulatory)
- Earnings (Quarterly results)
"""

import logging
import json
import asyncio
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List
import threading
import os

logger = logging.getLogger(__name__)

# Try to import Tavily
try:
    from tavily import TavilyClient
    TAVILY_AVAILABLE = True
except ImportError:
    TAVILY_AVAILABLE = False
    logger.warning("tavily-python not installed for news service")

try:
    from services.redis_cache import RedisCache
    REDIS_CACHE_AVAILABLE = True
except ImportError:
    REDIS_CACHE_AVAILABLE = False


# News search queries by category
NEWS_QUERIES = {
    "indian_market": [
        "Indian stock market today NIFTY SENSEX latest news",
        "NSE BSE market update today India",
    ],
    "global_markets": [
        "US stock market today Wall Street impact India",
        "Asian markets today impact Indian stocks",
    ],
    "commodities": [
        "crude oil gold price today India impact",
    ],
    "rbi_sebi": [
        "RBI SEBI latest announcement circular India market",
    ],
    "earnings": [
        "Indian company quarterly results earnings today",
    ],
    "fii_dii": [
        "FII DII data today India buy sell net",
    ],
}

IST = timezone(timedelta(hours=5, minutes=30))

# Redis cache keys for news
_NEWS_CACHE_KEY = "clarity:news:latest"
_NEWS_CATEGORIES_KEY = "clarity:news:categories"
_NEWS_LOCK_KEY = "clarity:news:refresh_lock"
_NEWS_CACHE_TTL = 1200  # 20 minutes


class NewsMarketService:
    """
    Fetches and caches market news using Tavily.
    Auto-refreshes every 10 minutes.
    Thread-safe singleton.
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
        self._news_cache: List[Dict[str, Any]] = []
        self._category_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._last_refresh: Optional[datetime] = None
        self._refresh_interval_minutes = 10
        self._max_items = 100
        self._running = False
        self._lock = threading.Lock()
        self._rate_limited = False
        self._rate_limited_at: Optional[datetime] = None
        self._rate_limit_backoff_minutes = 30
        self._min_request_interval = 5.0  # Minimum 5 seconds between Tavily requests
        self._last_request_time: float = 0.0  # Timestamp of last Tavily API call

        # Initialize Tavily client (lazy — no API calls at init time)
        tavily_key = os.getenv("TAVILY_API_KEY")
        if TAVILY_AVAILABLE and tavily_key:
            self._client = TavilyClient(api_key=tavily_key)
            logger.info("✅ News Market Service initialized (Tavily)")
        else:
            self._client = None
            if not TAVILY_AVAILABLE:
                logger.error("❌ tavily-python not installed for news service")
            elif not tavily_key:
                logger.error("❌ TAVILY_API_KEY not set for news service")

        # Redis cache
        self._cache = RedisCache() if REDIS_CACHE_AVAILABLE else None

    def _search_news(self, query: str) -> List[Dict[str, Any]]:
        """Search for news using Tavily, with rate-limit backoff and per-request throttling."""
        if not self._client:
            return []
        if self._rate_limited:
            return []

        # Enforce minimum interval between Tavily requests (max 1 req per 5 seconds)
        now = time.monotonic()
        elapsed = now - self._last_request_time
        if elapsed < self._min_request_interval:
            wait_time = self._min_request_interval - elapsed
            time.sleep(wait_time)
        self._last_request_time = time.monotonic()

        try:
            response = self._client.search(
                query=query,
                search_depth="basic",
                max_results=5,
                include_answer=True,
            )
            results = []
            for item in response.get("results", []):
                results.append({
                    "title": item.get("title", ""),
                    "snippet": item.get("content", "")[:400],
                    "url": item.get("url", ""),
                    "source": self._extract_source(item.get("url", "")),
                    "published_date": item.get("published_date", ""),
                })
            return results
        except Exception as e:
            err_str = str(e).lower()
            if any(m in err_str for m in ["rate limit", "exceeded", "usage limit", "blocked", "429"]):
                self._rate_limited = True
                self._rate_limited_at = datetime.now(IST)
                logger.warning("📰 Tavily rate-limited — news service backing off for 30 min")
            else:
                logger.error(f"News search error for '{query}': {e}")
            return []

    def _extract_source(self, url: str) -> str:
        """Extract readable source name from URL."""
        try:
            from urllib.parse import urlparse
            domain = urlparse(url).netloc.replace("www.", "")
            return domain.split(".")[0].capitalize()
        except Exception as e:
            logger.debug(f"Failed to extract source from URL '{url}': {e}")
            return "Unknown"

    def _is_duplicate(self, title: str, existing: List[Dict]) -> bool:
        """Check if news item already exists."""
        title_words = set(title.lower().split())
        for item in existing:
            existing_words = set(item.get("title", "").lower().split())
            if len(title_words) > 0:
                overlap = len(title_words & existing_words) / max(len(title_words), 1)
                if overlap > 0.6:
                    return True
        return False

    async def refresh(self):
        """
        Fetch fresh news across all categories.
        Called every 10 minutes by background task.
        """
        if not self._client:
            logger.warning("News service: No Tavily client, skipping refresh")
            return

        # --- Try Redis cache first ---
        if self._cache:
            cached_news = self._cache.get(_NEWS_CACHE_KEY)
            cached_cats = self._cache.get(_NEWS_CATEGORIES_KEY)
            if cached_news and isinstance(cached_news, list) and cached_cats:
                with self._lock:
                    self._news_cache = cached_news
                    self._category_cache = cached_cats
                    self._last_refresh = datetime.now(IST)
                logger.info(f"✅ News loaded from Redis cache: {len(cached_news)} items (0 API calls)")
                return

        # Check if rate limit backoff has expired
        if self._rate_limited and self._rate_limited_at:
            elapsed = (datetime.now(IST) - self._rate_limited_at).total_seconds() / 60
            if elapsed < self._rate_limit_backoff_minutes:
                remaining = int(self._rate_limit_backoff_minutes - elapsed)
                logger.info(f"📰 News service rate-limited, backing off ({remaining} min remaining)")
                return
            self._rate_limited = False
            logger.info("📰 Rate limit backoff expired — resuming news refresh")

        # --- Acquire refresh lock ---
        if self._cache:
            if not self._cache.acquire_refresh_lock(_NEWS_LOCK_KEY, ttl=120):
                logger.info("News service: another instance is refreshing, skipping")
                return

        try:
            all_news = []
            category_news: Dict[str, List[Dict]] = {}

            for category, queries in NEWS_QUERIES.items():
                cat_items = []
                for query in queries:
                    try:
                        results = self._search_news(query)
                        for item in results:
                            if not self._is_duplicate(item["title"], all_news):
                                item["category"] = category
                                item["fetched_at"] = datetime.now(IST).isoformat()
                                all_news.append(item)
                                cat_items.append(item)
                    except Exception as e:
                        logger.error(f"News refresh error for {category}: {e}")

                category_news[category] = cat_items
                # Stagger between categories to respect rate limits
                await asyncio.sleep(2)

            # Update cache thread-safely
            with self._lock:
                self._news_cache = all_news[:self._max_items]
                self._category_cache = category_news
                self._last_refresh = datetime.now(IST)

            # Write to Redis cache
            if self._cache:
                self._cache.set(_NEWS_CACHE_KEY, all_news[:self._max_items], ttl=_NEWS_CACHE_TTL)
                self._cache.set(_NEWS_CATEGORIES_KEY, category_news, ttl=_NEWS_CACHE_TTL)

            logger.info(
                f"📰 News refresh complete: {len(all_news)} items across "
                f"{len(category_news)} categories"
            )
        finally:
            if self._cache:
                self._cache.release_refresh_lock(_NEWS_LOCK_KEY)

    async def start_background_refresh(self):
        """Start the 10-minute background refresh loop with startup delay."""
        if self._running:
            logger.info("News background refresh already running")
            return

        self._running = True
        logger.info(
            f"Starting news background refresh "
            f"(interval: {self._refresh_interval_minutes} min)"
        )

        # Startup delay: wait 30 seconds before first refresh to let the app boot
        # and avoid hammering Tavily on every restart
        await asyncio.sleep(30)

        while self._running:
            try:
                await self.refresh()
                await asyncio.sleep(self._refresh_interval_minutes * 60)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"News background refresh error: {e}", exc_info=True)
                await asyncio.sleep(60)  # Wait 1 min on error

    def stop_background_refresh(self):
        """Stop background refresh."""
        self._running = False
        logger.info("📰 News background refresh stopped")

    def get_latest_news(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get latest news items."""
        with self._lock:
            return list(self._news_cache[:limit])

    def get_category_news(self, category: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get news for a specific category."""
        with self._lock:
            items = self._category_cache.get(category, [])
            return list(items[:limit])

    def search_news(self, query: str) -> List[Dict[str, Any]]:
        """Search within cached news items by keyword."""
        query_lower = query.lower()
        with self._lock:
            matches = [
                item for item in self._news_cache
                if query_lower in item.get("title", "").lower()
                or query_lower in item.get("snippet", "").lower()
            ]
            return matches[:10]

    def get_status(self) -> Dict[str, Any]:
        """Get news service status."""
        with self._lock:
            return {
                "available": self._client is not None,
                "total_items": len(self._news_cache),
                "categories": list(self._category_cache.keys()),
                "last_refresh": self._last_refresh.isoformat() if self._last_refresh else None,
                "refresh_interval_minutes": self._refresh_interval_minutes,
                "is_running": self._running,
            }

    def needs_refresh(self) -> bool:
        """Check if a refresh is needed."""
        if not self._last_refresh:
            return True
        elapsed = (datetime.now(IST) - self._last_refresh).total_seconds() / 60
        return elapsed >= self._refresh_interval_minutes

    def get_agent_context(self) -> str:
        """
        Generate a news context string for the agent.
        Injected into agent prompts for news-aware responses.
        """
        with self._lock:
            if not self._news_cache:
                return ""

            lines = ["=== LATEST MARKET NEWS (Auto-Updated Every 10 min) ==="]

            for item in self._news_cache[:8]:
                cat = item.get("category", "general").upper().replace("_", " ")
                lines.append(
                    f"- [{cat}] {item['title'][:80]}"
                )
                if item.get("snippet"):
                    lines.append(f"  {item['snippet'][:120]}...")

            if self._last_refresh:
                lines.append(
                    f"\n(News last updated: {self._last_refresh.strftime('%I:%M %p IST')})"
                )

            lines.append("=== END NEWS ===")
            return "\n".join(lines)


# Global singleton
news_market_service = NewsMarketService()
