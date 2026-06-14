"""
Web Search Tool (Consolidated)
===============================
Priority chain:
  1. Tavily (primary — fast, reliable, no Anthropic quota conflict)
  2. Brave Search (reliable paid fallback — added in v2)
  3. Claude native web search (secondary — high quality, shares Anthropic API quota)
  4. DuckDuckGo (emergency fallback — free, no API key)

Includes:
- Circuit breakers to avoid hammering rate-limited APIs.
- Anti-noise filter: strips finfluencer/clickbait from results.
"""
import re
import hashlib

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type, List, Dict, Any
import json
import logging
import os
import time
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# --- Anthropic native web search ---
try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

# --- Tavily (secondary) ---
try:
    from tavily import TavilyClient
    TAVILY_AVAILABLE = True
except ImportError:
    TAVILY_AVAILABLE = False

# --- DuckDuckGo (emergency) ---
try:
    from ddgs import DDGS
    DUCKDUCKGO_AVAILABLE = True
except ImportError:
    try:
        from duckduckgo_search import DDGS  # Legacy fallback
        DUCKDUCKGO_AVAILABLE = True
    except ImportError:
        DUCKDUCKGO_AVAILABLE = False

# --- Brave Search (reliable paid fallback) ---
try:
    import httpx as _httpx_check  # noqa: F401
    BRAVE_AVAILABLE = bool(os.getenv("BRAVE_API_KEY"))
except ImportError:
    BRAVE_AVAILABLE = False


# ============================================================================
# SEARCH RESULT CACHE — avoid repeated API calls for same queries
# ============================================================================

class _SearchCache:
    """
    Simple TTL cache for search results.
    Reduces API costs and improves response time for repeated queries.
    """

    def __init__(self, ttl_seconds: int = 1800, max_entries: int = 500):
        """
        Args:
            ttl_seconds: Time-to-live (default 30 min)
            max_entries: Max cache size (LRU eviction)
        """
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._ttl = ttl_seconds
        self._max = max_entries

    def _key(self, query: str) -> str:
        """Generate cache key from query (normalized + hashed)."""
        normalized = query.lower().strip()
        return hashlib.md5(normalized.encode()).hexdigest()[:16]

    def get(self, query: str) -> tuple[Optional[str], Optional[int]]:
        """
        Get cached result if available and fresh.

        Returns: (result_json, age_seconds) or (None, None)
        """
        key = self._key(query)
        entry = self._cache.get(key)

        if entry is None:
            return None, None

        age = int((datetime.now() - entry["timestamp"]).total_seconds())

        if age > self._ttl:
            # Expired - remove from cache
            del self._cache[key]
            return None, None

        logger.info(f"🎯 Search cache HIT: query='{query[:40]}...', age={age}s")
        return entry["result"], age

    def put(self, query: str, result: str):
        """Store search result in cache."""
        # Evict oldest if at capacity
        if len(self._cache) >= self._max:
            oldest_key = min(self._cache, key=lambda k: self._cache[k]["timestamp"])
            del self._cache[oldest_key]
            logger.debug(f"Search cache evicted oldest entry (at {self._max} max)")

        key = self._key(query)
        self._cache[key] = {
            "result": result,
            "timestamp": datetime.now(),
            "query": query[:100],  # Store truncated query for debugging
        }

    def clear(self):
        """Clear all cached results."""
        self._cache.clear()
        logger.info("Search cache cleared")

    def stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            "entries": len(self._cache),
            "max_entries": self._max,
            "ttl_seconds": self._ttl,
        }


_search_cache = _SearchCache()


# ============================================================================
# Circuit breakers — stop retrying APIs that are rate-limited
# Smart circuit breaker with exponential backoff
# ============================================================================

_circuit_state = {
    "anthropic": {
        "open": False,
        "opened_at": 0.0,
        "failure_count": 0,
        "cooldown_seconds": 30,  # Start with 30s, exponential backoff up to 300s
    },
    "tavily": {
        "open": False,
        "opened_at": 0.0,
        "failure_count": 0,
        "cooldown_seconds": 30,
    },
    "brave": {
        "open": False,
        "opened_at": 0.0,
        "failure_count": 0,
        "cooldown_seconds": 30,
    },
}


# ============================================================================
# Anti-Noise Filter — strip finfluencer garbage from results
# ============================================================================

# Trusted sources with priority scoring
# Moneycontrol gets HIGHEST priority (most reliable Indian market data)
_TRUSTED_SOURCES_PRIORITY = {
    "moneycontrol.com": 10,  # HIGHEST - Most reliable Indian market data
    "economictimes.indiatimes.com": 5,
    "livemint.com": 5,
    "ndtvprofit.com": 4,
    "business-standard.com": 4,
    "financialexpress.com": 3,
    "nseindia.com": 3,
    "bseindia.com": 3,
    "rbi.org.in": 3,
    "sebi.gov.in": 3,
    "thehindubusinessline.com": 3,
    "reuters.com": 2,
    "bloomberg.com": 2,
    "thehindu.com": 2,
    "hindustantimes.com": 2,
    "zeebiz.com": 2,
    "cnbctv18.com": 2,
    "outlookindia.com": 2,
}

# Backward compatibility
_TRUSTED_SOURCES = set(_TRUSTED_SOURCES_PRIORITY.keys())

# Noise sources — filtered OUT entirely
_NOISE_SOURCES = {
    "youtube.com", "youtu.be",
    "twitter.com", "x.com", "instagram.com", "facebook.com",
    "t.me", "telegram.me",
    "tradingview.com",
    "reddit.com",
}

# Noise domain patterns (regex) — catches *tips*, *signals*, *calls* domains
_NOISE_DOMAIN_PATTERNS = [
    r"(?:stock|market|nifty|trade|intraday).*?(?:tips?|calls?|signals?)",
    r"(?:tips?|calls?|signals?).*?(?:stock|market|nifty|trade|intraday)",
    r"(?:free.*?tips|jackpot|multibagger)",
]

# Clickbait title patterns — remove results with these
_CLICKBAIT_PATTERNS = re.compile(
    r"(?:"
    r"\bjackpot\b|\bmultibagger\b|\b100%\s*sure\b|\bguaranteed\s*profit\b"
    r"|\boperator\s*stock\b|\bfree\s*tips?\b|\bjoin\s*telegram\b"
    r"|\bpakka\s*(?:tip|call|profit)\b|\bsure\s*shot\b"
    r"|\bnext\s*multibagger\b|\bsecret\s*stock\b"
    r")",
    re.IGNORECASE,
)


def _is_noise_source(url: str) -> bool:
    """Check if a URL is from a noise source."""
    if not url:
        return False
    url_lower = url.lower()
    # Check exact domain matches
    for domain in _NOISE_SOURCES:
        if domain in url_lower:
            return True
    # Check pattern matches
    for pattern in _NOISE_DOMAIN_PATTERNS:
        if re.search(pattern, url_lower):
            return True
    return False


def _is_clickbait(title: str) -> bool:
    """Check if a title is clickbait."""
    if not title:
        return False
    return bool(_CLICKBAIT_PATTERNS.search(title))


def _get_source_score(url: str) -> int:
    """
    Score a source based on reliability.

    Returns: 10 (Moneycontrol), 5 (ET/Mint), 4 (NDTV/BS), 3 (others), 0 (unknown)
    """
    if not url:
        return 0
    url_lower = url.lower()

    # Check priority sources
    for domain, priority in _TRUSTED_SOURCES_PRIORITY.items():
        if domain in url_lower:
            return priority

    return 0  # Unknown sources


def _filter_results(results_json: str) -> str:
    """Filter and re-rank search results. Remove noise, boost trusted sources."""
    try:
        data = json.loads(results_json)
    except (json.JSONDecodeError, TypeError):
        return results_json

    # Find the results list (different engines use different keys)
    results_key = None
    results_list = None
    for key in ["results", "web_results", "search_results"]:
        if key in data and isinstance(data[key], list):
            results_key = key
            results_list = data[key]
            break

    if not results_list:
        return results_json

    filtered = []
    noise_removed = 0
    clickbait_removed = 0

    for result in results_list:
        url = result.get("url", result.get("link", ""))
        title = result.get("title", result.get("name", ""))

        # Filter out noise sources
        if _is_noise_source(url):
            noise_removed += 1
            continue

        # Filter out clickbait titles
        if _is_clickbait(title):
            clickbait_removed += 1
            continue

        # Score and keep
        result["_source_score"] = _get_source_score(url)
        filtered.append(result)

    # Sort by source score (trusted first), then by original order
    filtered.sort(key=lambda x: x.get("_source_score", 0), reverse=True)

    # Clean up internal scoring field
    for r in filtered:
        r.pop("_source_score", None)

    data[results_key] = filtered

    # Add filter metadata
    if noise_removed or clickbait_removed:
        data["noise_filter"] = {
            "noise_sources_removed": noise_removed,
            "clickbait_removed": clickbait_removed,
            "results_after_filter": len(filtered),
        }
        logger.info(f"Anti-noise: removed {noise_removed} noise + {clickbait_removed} clickbait, kept {len(filtered)}")

    return json.dumps(data, indent=2)


def _is_circuit_open(engine: str) -> bool:
    state = _circuit_state.get(engine)
    if not state or not state["open"]:
        return False

    cooldown = state.get("cooldown_seconds", 30)
    elapsed = time.time() - state["opened_at"]

    if elapsed > cooldown:
        state["open"] = False
        state["failure_count"] = 0  # Reset on successful cooldown
        state["cooldown_seconds"] = 30  # Reset to base
        logger.info(f"✅ {engine} circuit breaker reset after {elapsed:.0f}s cooldown")
        return False

    remaining = cooldown - elapsed
    logger.debug(f"{engine} circuit still open, {remaining:.0f}s remaining")
    return True


def _trip_circuit(engine: str, error_type: str = "unknown"):
    """
    Trip circuit breaker with smart backoff.

    Args:
        error_type: "rate_limit", "transient", "timeout", "unknown"
    """
    state = _circuit_state.get(engine)
    if not state:
        return

    # Determine cooldown based on error type
    if error_type == "rate_limit":
        # Rate limit: use max cooldown (5 min)
        state["cooldown_seconds"] = 300
        state["failure_count"] = 0  # Don't accumulate for rate limits
    elif error_type == "transient":
        # Transient error: exponential backoff (30s → 60s → 120s → 240s → 300s max)
        state["failure_count"] += 1
        state["cooldown_seconds"] = min(30 * (2 ** state["failure_count"]), 300)
    elif error_type == "timeout":
        # Timeout: medium cooldown (60s)
        state["cooldown_seconds"] = 60
        state["failure_count"] += 1
    else:
        # Unknown error: start with 60s
        state["cooldown_seconds"] = 60
        state["failure_count"] += 1

    state["open"] = True
    state["opened_at"] = time.time()

    logger.warning(
        f"⚠️ {engine} circuit breaker OPEN: {error_type} error, "
        f"cooldown={state['cooldown_seconds']}s, "
        f"failures={state['failure_count']}"
    )


def _classify_error(error_str: str) -> str:
    """
    Classify error type for smart circuit breaker.

    Returns: "rate_limit", "timeout", "transient", or "unknown"
    """
    err_lower = error_str.lower()

    # Rate limit / quota errors
    rate_limit_markers = [
        "rate limit", "rate_limit", "exceeded", "usage limit",
        "too many requests", "429", "quota", "blocked due to excessive",
    ]
    if any(m in err_lower for m in rate_limit_markers):
        return "rate_limit"

    # Timeout errors
    timeout_markers = ["timeout", "timed out", "time out"]
    if any(m in err_lower for m in timeout_markers):
        return "timeout"

    # Overload / transient errors
    transient_markers = ["529", "overloaded", "overloaded_error", "503", "502", "temporarily unavailable"]
    if any(m in err_lower for m in transient_markers):
        return "transient"

    return "unknown"


def _is_rate_limit_error(error_str: str) -> bool:
    """Detect rate limit errors (backward compatibility)."""
    return _classify_error(error_str) == "rate_limit"


def _get_retry_time_message() -> dict:
    """
    ✅ Fix #5: Generate helpful error message with specific retry times and fallback URLs.

    Returns a dict with error info, retry time, and alternative data sources.
    """
    # Calculate minimum retry time across all circuit breakers
    min_retry_seconds = 0
    failed_engines = []

    for engine, state in _circuit_state.items():
        if state["open"]:
            time_since_open = time.time() - state["opened_at"]
            remaining = max(0, state["cooldown_seconds"] - time_since_open)
            if remaining > min_retry_seconds:
                min_retry_seconds = remaining
            failed_engines.append(f"{engine} ({int(remaining)}s cooldown)")

    # Generate user-friendly message
    if min_retry_seconds > 0:
        retry_msg = f"Rate limits active. Retry in {int(min_retry_seconds)}s"
    else:
        retry_msg = "All search engines temporarily unavailable"

    # Provide helpful fallback URLs
    fallback_sources = {
        "NSE (Official)": "https://www.nseindia.com/",
        "BSE (Official)": "https://www.bseindia.com/",
        "Moneycontrol": "https://www.moneycontrol.com/",
        "Economic Times Markets": "https://economictimes.indiatimes.com/markets",
        "LiveMint Markets": "https://www.livemint.com/market",
    }

    return {
        "error": retry_msg,
        "details": f"Failed engines: {', '.join(failed_engines)}" if failed_engines else "No engines available",
        "retry_after_seconds": int(min_retry_seconds),
        "fallback_sources": fallback_sources,
        "suggestion": (
            f"Try again in {int(min_retry_seconds)} seconds, or check the fallback sources above for manual data lookup."
            if min_retry_seconds > 0
            else "Check the fallback sources above for manual data lookup."
        ),
    }


# ============================================================================
# Tool
# ============================================================================

class WebSearchInput(BaseModel):
    """Input for web search"""
    query: str = Field(description="Search query (e.g., 'NIFTY today news', 'RBI policy', 'TCS Q3 results')")
    search_type: str = Field(
        default="general",
        description="Type of search: 'general' (broad web search), 'news' (Indian financial news sources), or 'live_data' (current prices/levels)"
    )


class WebSearchTool(BaseTool):
    """Search the web for real-time market news, prices, and information."""

    name: str = "web_search"
    description: str = (
        "Search the live internet for anything not available from other tools — "
        "global events, holidays, regulatory updates, general knowledge. "
        "Not for stock prices (use moneycontrol) or cached Indian news (use search_market_news)."
    )
    args_schema: Type[BaseModel] = WebSearchInput

    _tavily_client: Optional[object] = None

    def __init__(self):
        super().__init__()
        self._initialize()

    def _initialize(self):
        tavily_key = os.getenv("TAVILY_API_KEY")
        if TAVILY_AVAILABLE and tavily_key:
            try:
                self._tavily_client = TavilyClient(api_key=tavily_key)
                logger.info("✅ Primary search: Tavily (fast, no quota conflict)")
            except Exception as e:
                logger.warning(f"Tavily init failed: {e}")
        else:
            logger.warning("⚠️ Tavily not configured — Claude will be used as primary")

        api_key = os.getenv("ANTHROPIC_API_KEY")
        if ANTHROPIC_AVAILABLE and api_key:
            logger.info("✅ Secondary search: Claude native web search")
        else:
            logger.warning("⚠️ Anthropic SDK not available for native web search")

        if DUCKDUCKGO_AVAILABLE:
            logger.info("✅ Emergency fallback: DuckDuckGo")
        else:
            logger.warning("⚠️ DuckDuckGo (ddgs) not installed — no emergency fallback")

    def _run(self, query: str, search_type: str = "general", background_mode: bool = False) -> str:
        """
        Execute web search with type-specific query enhancement.

        Args:
            background_mode: If True, skip Anthropic entirely (use DDG/Tavily only).
                           Use for background services (event monitor, news) to avoid
                           burning API credits and hitting 529 overload errors.
        """
        try:
            st = search_type.lower().strip()

            if st == "news":
                enhanced = f"{query} India financial news"
            elif st == "live_data":
                enhanced = f"{query} current price live today NSE BSE"
            else:
                enhanced = f"{query} India market"

            result = self._execute_search(enhanced, background_mode=background_mode)

            # Apply anti-noise filter
            result = _filter_results(result)

            try:
                data = json.loads(result)
                if st == "news":
                    data["context"] = "Indian financial news sources"
                elif st == "live_data":
                    data["note"] = "Prices may be delayed. Verify with broker or NSE/BSE."
                return json.dumps(data, indent=2)
            except json.JSONDecodeError:
                return result

        except Exception as e:
            logger.error(f"Search error: {e}")
            # ✅ Fix #5: Provide helpful error with fallback sources
            return json.dumps({
                "error": f"Search failed: {str(e)}",
                "query": query,
                "fallback_sources": {
                    "Moneycontrol": "https://www.moneycontrol.com/",
                    "NSE": "https://www.nseindia.com/",
                    "BSE": "https://www.bseindia.com/",
                },
                "suggestion": "Check the fallback sources above for manual data lookup.",
            }, indent=2)

    def _execute_search(self, query: str, background_mode: bool = False) -> str:
        """
        Try engines in priority order.

        Normal mode:     Anthropic → Tavily → DuckDuckGo
        Background mode: DuckDuckGo → Tavily  (skip Anthropic entirely)
        """

        # ✅ Fix #4: Check cache first (30min TTL)
        cached_result, age_seconds = _search_cache.get(query)
        if cached_result is not None and age_seconds is not None:
            logger.info(f"Cache hit for '{query[:40]}...' (age: {age_seconds}s)")
            try:
                data = json.loads(cached_result)
                data["_cache"] = {
                    "hit": True,
                    "age_seconds": age_seconds,
                    "ttl_seconds": 1800,  # 30min
                }
                return json.dumps(data, indent=2)
            except json.JSONDecodeError:
                # Corrupted cache entry, ignore and proceed with fresh search
                logger.warning(f"Corrupted cache entry for '{query[:40]}...', fetching fresh")

        if background_mode:
            # Background services (event monitor, news): FREE engines ONLY.
            # NEVER call Anthropic in background mode — it's billed per web search
            # call ($0.01-0.03 each) via the web_search_20250305 tool and was causing
            # $1+ background costs with only 4-5 user test cases.

            # 1. DuckDuckGo (Free)
            if DUCKDUCKGO_AVAILABLE:
                result = self._search_duckduckgo(query)
                if result:
                    _search_cache.put(query, result)  # Cache successful result
                    return self._add_cache_metadata(result, cache_hit=False)

            # 2. Tavily (Paid, but cheap & reliable — key only used when DDG fails)
            if self._tavily_client and not _is_circuit_open("tavily"):
                result = self._search_tavily(query)
                if result:
                    _search_cache.put(query, result)  # Cache successful result
                    return self._add_cache_metadata(result, cache_hit=False)

            # Both free engines failed — return gracefully, data on next cycle
            logger.warning(f"Background search: DDG and Tavily both failed for '{query[:40]}...' — skipping")
            return json.dumps({
                "error": "Background search: free engines (DDG, Tavily) unavailable",
                "suggestion": "Data will be available on next refresh cycle.",
            })

        # User-facing priority chain:
        # 1. Tavily (primary — fast, reliable)
        if self._tavily_client and not _is_circuit_open("tavily"):
            result = self._search_tavily(query)
            if result:
                _search_cache.put(query, result)
                return self._add_cache_metadata(result, cache_hit=False)

        # 2. Brave Search (reliable paid fallback — added in v2)
        if BRAVE_AVAILABLE and not _is_circuit_open("brave"):
            result = self._search_brave(query)
            if result:
                _search_cache.put(query, result)
                return self._add_cache_metadata(result, cache_hit=False)

        # 3. Anthropic native web search
        if ANTHROPIC_AVAILABLE and os.getenv("ANTHROPIC_API_KEY") and not _is_circuit_open("anthropic"):
            result = self._search_anthropic(query)
            if result:
                _search_cache.put(query, result)
                return self._add_cache_metadata(result, cache_hit=False)

        # 4. DuckDuckGo (emergency)
        if DUCKDUCKGO_AVAILABLE:
            result = self._search_duckduckgo(query)
            if result:
                _search_cache.put(query, result)
                return self._add_cache_metadata(result, cache_hit=False)

        return json.dumps({
            "status": "all_search_failed",
            "message": "All search providers unavailable. Verify at nseindia.com.",
            "fallback_sources": {
                "NSE": "https://www.nseindia.com/",
                "Moneycontrol": "https://www.moneycontrol.com/",
                "BSE": "https://www.bseindia.com/",
            },
        }, indent=2)

    def _add_cache_metadata(self, result: str, cache_hit: bool) -> str:
        """Add cache metadata to search result JSON."""
        try:
            data = json.loads(result)
            data["_cache"] = {
                "hit": cache_hit,
                "age_seconds": 0 if not cache_hit else None,
                "ttl_seconds": 1800,  # 30min
            }
            return json.dumps(data, indent=2)
        except json.JSONDecodeError:
            # If result isn't valid JSON, return as-is
            return result

    def _search_anthropic(self, query: str) -> Optional[str]:
        """Use Claude's built-in web search — Anthropic-only feature (DeepSeek doesn't ship this).

        Skips gracefully when ANTHROPIC_API_KEY is unset; the caller falls back
        to other web search providers (Tavily, Google, etc.).
        """
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            return None
        try:
            # max_retries=0: we handle retries ourselves via the circuit breaker.
            # Without this, the SDK waits 28–35s per auto-retry on 429, blocking the event loop
            # and delaying user requests. Our circuit breaker trips immediately after the first 429.
            client = anthropic.Anthropic(
                api_key=api_key,
                max_retries=0,
            )
            response = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=2048,
                tools=[{"type": "web_search_20250305", "name": "web_search"}],
                messages=[{
                    "role": "user",
                    "content": (
                        f"Search the web for: {query}\n"
                        "Return the key facts, headlines, and data points you find. "
                        "Include source URLs."
                    )
                }],
            )

            results = []
            text_parts = []

            for block in response.content:
                if block.type == "text":
                    text_parts.append(block.text)
                elif block.type == "web_search_tool_result":
                    for search_result in getattr(block, "content", []):
                        if hasattr(search_result, "title"):
                            results.append({
                                "title": getattr(search_result, "title", ""),
                                "snippet": getattr(search_result, "encrypted_content", getattr(search_result, "page_content", ""))[:300],
                                "url": getattr(search_result, "url", ""),
                                "source": self._extract_source(getattr(search_result, "url", "")),
                            })

            summary = "\n".join(text_parts).strip()

            return json.dumps({
                "engine": "anthropic_web_search",
                "query": query,
                "ai_summary": summary,
                "results": results[:8],
                "total": len(results),
            }, indent=2)

        except Exception as e:
            err_str = str(e)
            error_type = _classify_error(err_str)
            _trip_circuit("anthropic", error_type)
            logger.warning(f"Anthropic web search failed ({error_type}): {err_str[:200]}")
            return None

    def _search_tavily(self, query: str) -> Optional[str]:
        """Tavily search — secondary engine."""
        try:
            response = self._tavily_client.search(
                query=query,
                search_depth="advanced",
                max_results=8,
                include_answer=True,
            )
            results = [
                {
                    "title": item.get("title", ""),
                    "snippet": item.get("content", "")[:300],
                    "url": item.get("url", ""),
                    "source": self._extract_source(item.get("url", "")),
                }
                for item in response.get("results", [])
            ]
            return json.dumps({
                "engine": "tavily",
                "query": query,
                "ai_summary": response.get("answer", ""),
                "results": results,
                "total": len(results),
            }, indent=2)
        except Exception as e:
            err_str = str(e)
            error_type = _classify_error(err_str)
            _trip_circuit("tavily", error_type)
            logger.warning(f"Tavily search failed ({error_type}): {err_str[:200]}")
            return None

    def _search_brave(self, query: str) -> Optional[str]:
        """Brave Search API — reliable paid fallback, India-friendly."""
        api_key = os.getenv("BRAVE_API_KEY")
        if not api_key:
            return None
        try:
            import httpx
            response = httpx.get(
                "https://api.search.brave.com/res/v1/web/search",
                headers={
                    "Accept": "application/json",
                    "Accept-Encoding": "gzip",
                    "X-Subscription-Token": api_key,
                },
                params={"q": query, "count": 10, "search_lang": "en", "country": "IN"},
                timeout=10.0,
            )
            response.raise_for_status()
            data = response.json()
            results = []
            for item in data.get("web", {}).get("results", []):
                results.append({
                    "title": item.get("title", ""),
                    "snippet": item.get("description", ""),
                    "url": item.get("url", ""),
                    "source": self._extract_source(item.get("url", "")),
                })
            return json.dumps({
                "engine": "brave_search",
                "query": query,
                "results": results[:8],
                "total": len(results),
            }, indent=2)
        except Exception as e:
            err_str = str(e)
            error_type = _classify_error(err_str)
            _trip_circuit("brave", error_type)
            logger.warning(f"Brave search failed ({error_type}): {err_str[:200]}")
            return None

    def _search_duckduckgo(self, query: str) -> Optional[str]:
        """DuckDuckGo — free, no API key, emergency fallback."""
        if not DUCKDUCKGO_AVAILABLE:
            return None
        try:
            with DDGS() as ddgs:
                raw = list(ddgs.text(query, region="in-en", max_results=8))
            results = [
                {
                    "title": r.get("title", ""),
                    "snippet": r.get("body", ""),
                    "url": r.get("href", ""),
                    "source": self._extract_source(r.get("href", "")),
                }
                for r in raw
            ]
            return json.dumps({
                "engine": "duckduckgo",
                "query": query,
                "results": results,
                "total": len(results),
            }, indent=2)
        except Exception as e:
            # Catches "Unsupported protocol version 0x304" and all other DDG errors
            logger.warning(f"DuckDuckGo search failed: {str(e)[:200]}")
            return None

    def _extract_source(self, url: str) -> str:
        try:
            from urllib.parse import urlparse
            domain = urlparse(url).netloc.replace("www.", "")
            return domain.split(".")[0].capitalize()
        except Exception:
            return "Unknown"

    async def _arun(self, query: str, search_type: str = "general", background_mode: bool = False) -> str:
        return self._run(query, search_type, background_mode=background_mode)
