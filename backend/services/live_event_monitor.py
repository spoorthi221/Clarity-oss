"""
Live Event Monitor Service
===========================
The brain that makes Clarity unbeatable.

Continuously monitors global events and their India market impact:
- Trump/US policy changes (tariffs, sanctions, trade deals)
- RBI/SEBI regulatory changes
- FII/DII flow surprises
- Geopolitical events (wars, elections, oil shocks)
- Earnings surprises
- Global market crashes/rallies
- Currency/commodity shocks

Runs background web searches on configurable intervals and maintains
a real-time event feed that gets injected into every agent response.

Architecture:
- Singleton service with in-memory event cache
- Background async task refreshes every N minutes
- Events are scored by market impact severity (1-10)
- Agent pulls latest events before every response
- Morning brief auto-enriched with overnight events
"""

import logging
import json
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List
from enum import Enum
import threading

logger = logging.getLogger(__name__)

# Try imports
try:
    from agent.tools.web_search import WebSearchTool
    WEB_SEARCH_AVAILABLE = True
except ImportError:
    WEB_SEARCH_AVAILABLE = False

try:
    from services.redis_cache import RedisCache
    REDIS_CACHE_AVAILABLE = True
except ImportError:
    REDIS_CACHE_AVAILABLE = False

try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False

try:
    import feedparser
    FEEDPARSER_AVAILABLE = True
except ImportError:
    FEEDPARSER_AVAILABLE = False


# ============================================================================
# Curated RSS Feeds — Free, Real-time, Indian Market Intelligence
# ============================================================================

# Tier 1: Indian Market Core (always fetch)
INDIAN_MARKET_FEEDS = [
    {
        "name": "ET Markets",
        "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        "category": "market_news",
        "is_global": False,
    },
    {
        "name": "ET Economy & Policy",
        "url": "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms",
        "category": "policy",
        "is_global": False,
    },
    {
        "name": "LiveMint Markets",
        "url": "https://www.livemint.com/rss/markets",
        "category": "market_news",
        "is_global": False,
    },
    {
        "name": "MoneyControl Markets",
        "url": "https://www.moneycontrol.com/rss/marketreports.xml",
        "category": "market_news",
        "is_global": False,
    },
]

# Tier 2: Global feeds filtered for India relevance
GLOBAL_FEEDS = [
    {
        "name": "Reuters World",
        "url": "https://feeds.reuters.com/reuters/worldNews",
        "category": "geopolitical",
        "is_global": True,
    },
]

ALL_RSS_FEEDS = INDIAN_MARKET_FEEDS + GLOBAL_FEEDS

# Keywords to filter global feeds for India-relevant articles
INDIA_RELEVANCE_KEYWORDS = {
    # Direct India
    "india", "nifty", "sensex", "bse", "nse", "rupee", "rbi", "sebi",
    "mumbai", "delhi", "modi", "indian",
    # Institutional
    "fii", "dii", "foreign institutional", "domestic institutional",
    # Global events that impact India
    "tariff", "trade war", "sanctions", "oil price", "crude oil",
    "opec", "federal reserve", "fed rate", "interest rate",
    "emerging market", "asia", "asian markets",
    # Geopolitical
    "trump", "china trade", "middle east", "iran", "russia",
    "war", "conflict", "nuclear",
    # Commodities India depends on
    "gold price", "silver", "copper", "steel", "coal",
    "natural gas", "palm oil", "wheat",
    # Currency
    "dollar index", "dxy", "yen", "yuan", "forex",
}


class EventSeverity(Enum):
    """Market impact severity levels"""
    LOW = 1        # Minor news, no expected market impact
    MODERATE = 2   # Noteworthy, may cause 0.5-1% move
    HIGH = 3       # Significant, likely 1-2% move
    CRITICAL = 4   # Market-moving, >2% expected impact
    EXTREME = 5    # Black swan / circuit breaker territory


class EventCategory(Enum):
    """Categories of market-moving events"""
    GEOPOLITICAL = "geopolitical"       # Wars, sanctions, elections
    US_POLICY = "us_policy"             # Trump/US policy, tariffs, Fed
    RBI_SEBI = "rbi_sebi"              # Indian regulatory
    FII_DII = "fii_dii"               # Institutional flows
    EARNINGS = "earnings"              # Quarterly results
    COMMODITY = "commodity"            # Oil, gold, metals
    CURRENCY = "currency"             # Dollar, rupee, forex
    GLOBAL_MARKETS = "global_markets"  # US/EU/Asia market moves
    DOMESTIC = "domestic"             # India-specific events
    BREAKING = "breaking"             # Real-time breaking news


# Map RSS article keywords → EventCategory
RSS_CATEGORY_KEYWORDS = {
    EventCategory.GEOPOLITICAL: ["war", "conflict", "sanctions", "trump", "tariff", "trade war", "nuclear", "iran", "russia", "china"],
    EventCategory.US_POLICY: ["fed", "federal reserve", "rate hike", "rate cut", "powell", "treasury", "trump", "us policy"],
    EventCategory.RBI_SEBI: ["rbi", "sebi", "reserve bank", "monetary policy", "repo rate", "regulation"],
    EventCategory.FII_DII: ["fii", "dii", "foreign institutional", "domestic institutional", "fpi"],
    EventCategory.EARNINGS: ["earnings", "quarterly", "q1", "q2", "q3", "q4", "results", "profit", "revenue", "eps"],
    EventCategory.COMMODITY: ["oil", "crude", "gold", "silver", "copper", "steel", "opec", "commodity"],
    EventCategory.CURRENCY: ["rupee", "dollar", "forex", "exchange rate", "dxy", "currency"],
    EventCategory.GLOBAL_MARKETS: ["dow", "nasdaq", "s&p", "ftse", "nikkei", "hang seng", "global markets", "wall street"],
    EventCategory.DOMESTIC: ["nifty", "sensex", "bse", "nse", "ipo", "mutual fund", "smallcap", "largecap", "midcap"],
    EventCategory.BREAKING: ["breaking", "crash", "surge", "circuit breaker", "halt", "flash"],
}

# Search queries for each category - designed to catch EVERYTHING
EVENT_SEARCH_QUERIES = {
    EventCategory.GEOPOLITICAL: [
        "geopolitical news today market impact India",
        "Trump tariff trade war latest update today",
        "US China trade tension latest impact Asia markets",
        "Middle East conflict oil price impact India",
        "Russia Ukraine war commodity impact today",
    ],
    EventCategory.US_POLICY: [
        "Trump policy today tariff sanctions executive order market",
        "US Federal Reserve interest rate decision today",
        "US tariff increase India impact latest news",
        "US trade policy India technology sanctions today",
        "Trump market impact today stocks crash rally",
    ],
    EventCategory.RBI_SEBI: [
        "RBI monetary policy rate decision today India",
        "SEBI regulation circular latest India market",
        "RBI repo rate CRR SLR change today",
        "SEBI F&O derivatives regulation new circular",
        "India government economic policy Budget update today",
    ],
    EventCategory.FII_DII: [
        "FII DII data today India net buy sell provisional",
        "Foreign institutional investor India selling buying trend",
        "DII mutual fund SIP flow India latest",
        "FII outflow India emerging market allocation today",
    ],
    EventCategory.EARNINGS: [
        "Nifty 50 company quarterly results today earnings",
        "TCS Infosys Reliance HDFC Bank results surprise miss",
        "India corporate earnings season latest results today",
    ],
    EventCategory.COMMODITY: [
        "crude oil price today Brent WTI India import impact",
        "gold price today safe haven demand India",
        "copper steel aluminium metal prices India impact",
    ],
    EventCategory.CURRENCY: [
        "Indian rupee dollar exchange rate today RBI intervention",
        "US dollar index DXY today impact emerging markets India",
        "rupee depreciation import export impact stocks",
    ],
    EventCategory.GLOBAL_MARKETS: [
        "US stock market today Dow Nasdaq S&P 500 close",
        "Asian markets today Japan China Hong Kong Korea impact India",
        "European markets today FTSE DAX impact global sentiment",
        "GIFT Nifty SGX futures today opening indication India",
    ],
    EventCategory.BREAKING: [
        "India stock market breaking news today NIFTY SENSEX",
        "market crash rally today India breaking news",
        "stock market news today India urgent important",
    ],
}

# Only these categories are fetched at startup (initial_run=True).
# The rest wait for the first regular 10-min cycle.
STARTUP_CATEGORIES = [
    EventCategory.GEOPOLITICAL,
    EventCategory.US_POLICY,
    EventCategory.GLOBAL_MARKETS,
    EventCategory.BREAKING,
]

# Redis cache keys
_EVENTS_CACHE_KEY = "clarity:events:latest"
_EVENTS_LOCK_KEY = "clarity:events:refresh_lock"
_EVENTS_CACHE_TTL = 900  # 15 minutes

# Keywords that indicate HIGH/CRITICAL severity
HIGH_SEVERITY_KEYWORDS = [
    "crash", "plunge", "plummet", "tank", "collapse", "circuit breaker",
    "black swan", "panic", "blood bath", "worst day", "biggest fall",
    "war", "invasion", "nuclear", "sanctions", "embargo",
    "tariff increase", "tariff hike", "trade war escalat",
    "rate hike surprise", "emergency rate", "unexpected cut",
    "fii massive sell", "fii record sell", "fii outflow record",
    "scam", "fraud", "default", "bankruptcy",
    "currency crisis", "rupee crash", "dollar surge",
    "oil spike", "oil shock", "crude above 100",
    "election surprise", "government fall",
]

# Keywords that indicate specific India market relevance
INDIA_RELEVANCE_KEYWORDS = [
    "india", "nifty", "sensex", "nse", "bse", "rbi", "sebi",
    "rupee", "fii", "dii", "banknifty", "reliance", "tcs",
    "hdfc", "infosys", "adani", "tata", "sbi", "icici",
    "indian market", "dalal street", "bombay stock",
    "modi", "finance minister", "budget", "gst",
    "emerging market", "asia market", "gift nifty",
]


class MarketEvent:
    """A single market event with impact analysis"""
    
    def __init__(
        self,
        title: str,
        summary: str,
        category: EventCategory,
        severity: EventSeverity,
        india_impact: str,
        source: str = "",
        url: str = "",
    ):
        self.title = title
        self.summary = summary
        self.category = category
        self.severity = severity
        self.india_impact = india_impact
        self.source = source
        self.url = url
        self.timestamp = datetime.now(timezone(timedelta(hours=5, minutes=30)))
        self.id = f"{category.value}_{self.timestamp.strftime('%H%M%S')}"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "summary": self.summary,
            "category": self.category.value,
            "severity": self.severity.value,
            "severity_label": self.severity.name,
            "india_impact": self.india_impact,
            "source": self.source,
            "url": self.url,
            "timestamp": self.timestamp.isoformat(),
            "age_minutes": (
                datetime.now(timezone(timedelta(hours=5, minutes=30))) - self.timestamp
            ).total_seconds() / 60,
        }
    
    def __repr__(self):
        return f"<Event [{self.severity.name}] {self.title[:50]}>"


class LiveEventMonitor:
    """
    Continuously monitors global events for Indian market impact.
    
    Usage:
        monitor = LiveEventMonitor()
        await monitor.refresh()  # Run one cycle
        events = monitor.get_latest_events()  # Get current events
        context = monitor.get_agent_context()  # Get context string for agent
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
        self._searcher = WebSearchTool() if WEB_SEARCH_AVAILABLE else None
        self._events: List[MarketEvent] = []
        self._last_refresh: Optional[datetime] = None
        self._refresh_interval_minutes = 10  # Refresh every 10 minutes
        self._max_events = 50  # Keep last 50 events
        self._background_task = None
        self._running = False
        self._lock = threading.Lock()
        self._cache = RedisCache() if REDIS_CACHE_AVAILABLE else None
        logger.info("LiveEventMonitor initialized")
    
    def _web_search(self, query: str) -> List[Dict[str, str]]:
        """Execute a web search using FREE engines + Fallbacks (background_mode)."""
        if not self._searcher:
            return []
        try:
            # background_mode=True now allows Claude as a LAST RESORT fallback
            raw = self._searcher._run(query, search_type="news", background_mode=True)
            data = json.loads(raw)
            return data.get("results", [])
        except Exception as e:
            logger.error(f"Event monitor search error: {e}")
            return []

    def _fetch_yfinance_news(self) -> List[Dict[str, str]]:
        """Fetch structured news from Yahoo Finance (Nifty/Sensex)."""
        if not YFINANCE_AVAILABLE:
            return []
        
        results = []
        try:
            tickers = ["^NSEI", "^BSESN"]
            for ticker in tickers:
                t = yf.Ticker(ticker)
                news_items = t.news
                if news_items:
                    for item in news_items:
                        results.append({
                            "title": item.get("title", ""),
                            "snippet": f"Publisher: {item.get('publisher', 'Yahoo')} - {item.get('link', '')}",
                            "url": item.get("link", ""),
                            "source": "Yahoo Finance",
                            "published": item.get("providerPublishTime", 0)
                        })
        except Exception as e:
             logger.warning(f"Yahoo Finance news fetch failed: {e}")
        
        return results

    def _fetch_rss_news(self) -> List[Dict[str, str]]:
        """
        Fetch news from curated RSS feeds.
        
        Indian feeds → process all articles.
        Global feeds → filter for India-relevance keywords.
        
        Returns list of dicts: {title, snippet, url, source, category_hint}
        """
        if not FEEDPARSER_AVAILABLE:
            logger.warning("feedparser not installed, skipping RSS")
            return []
        
        results = []
        
        for feed_info in ALL_RSS_FEEDS:
            try:
                feed = feedparser.parse(feed_info["url"])
                
                if feed.bozo and not feed.entries:
                    logger.warning(f"RSS feed error for {feed_info['name']}: {feed.bozo_exception}")
                    continue
                
                for entry in feed.entries[:15]:  # Top 15 per feed
                    title = entry.get("title", "").strip()
                    summary = entry.get("summary", entry.get("description", "")).strip()
                    link = entry.get("link", "")
                    
                    if not title:
                        continue
                    
                    # Strip HTML tags from summary
                    import re
                    summary = re.sub(r'<[^>]+>', '', summary).strip()
                    
                    # For global feeds: check India relevance
                    if feed_info["is_global"]:
                        combined = f"{title} {summary}".lower()
                        if not any(kw in combined for kw in INDIA_RELEVANCE_KEYWORDS):
                            continue  # Skip irrelevant global news
                    
                    results.append({
                        "title": title,
                        "snippet": summary[:500],
                        "url": link,
                        "source": feed_info["name"],
                        "category_hint": feed_info["category"],
                    })
                    
            except Exception as e:
                logger.warning(f"RSS fetch error for {feed_info['name']}: {e}")
                continue
        
        logger.info(f"📰 RSS feeds: fetched {len(results)} articles from {len(ALL_RSS_FEEDS)} feeds")
        return results

    def _categorize_rss_article(self, title: str, snippet: str) -> EventCategory:
        """
        Intelligently categorize an RSS article based on keyword matching.
        Returns the best-matching EventCategory.
        """
        combined = f"{title} {snippet}".lower()
        
        best_category = EventCategory.BREAKING  # default
        best_score = 0
        
        for category, keywords in RSS_CATEGORY_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in combined)
            if score > best_score:
                best_score = score
                best_category = category
        
        return best_category

    
    def _score_severity(self, text: str) -> EventSeverity:
        """Score the severity of an event based on keywords."""
        text_lower = text.lower()
        
        # Check for critical keywords
        critical_count = sum(1 for kw in HIGH_SEVERITY_KEYWORDS if kw in text_lower)
        
        if critical_count >= 3:
            return EventSeverity.EXTREME
        elif critical_count >= 2:
            return EventSeverity.CRITICAL
        elif critical_count >= 1:
            return EventSeverity.HIGH
        
        # Check India relevance for moderate
        india_count = sum(1 for kw in INDIA_RELEVANCE_KEYWORDS if kw in text_lower)
        if india_count >= 2:
            return EventSeverity.MODERATE
        
        return EventSeverity.LOW
    
    def _assess_india_impact(self, text: str, category: EventCategory) -> str:
        """Generate India-specific impact assessment."""
        text_lower = text.lower()
        
        impacts = []
        
        # Tariff/trade impacts
        if any(kw in text_lower for kw in ["tariff", "trade war", "sanction", "duty"]):
            if "china" in text_lower:
                impacts.append("China tariffs could redirect manufacturing orders to India (positive for Make-in-India stocks)")
            if "india" in text_lower:
                impacts.append("Direct tariff on India impacts IT services, pharma exports, textile exports")
            if "steel" in text_lower or "metal" in text_lower:
                impacts.append("Metal tariffs impact Tata Steel, JSW Steel, Hindalco directly")
            if not impacts:
                impacts.append("Trade tensions increase market volatility, FII outflows likely")
        
        # Oil/commodity impacts
        if any(kw in text_lower for kw in ["oil", "crude", "brent", "opec"]):
            impacts.append("India imports 85% of oil. Crude rise = negative for OMCs (IOC, BPCL, HPCL), aviation, paint companies")
            impacts.append("Higher oil = wider current account deficit = rupee pressure = FII selling pressure")
        
        # Fed/rate impacts
        if any(kw in text_lower for kw in ["fed", "interest rate", "rate hike", "rate cut", "powell"]):
            impacts.append("US rate hikes = dollar strengthens = FII outflows from India")
            impacts.append("Rate-sensitive sectors impacted: Banks, NBFCs, Real Estate, Auto")
        
        # FII/DII
        if any(kw in text_lower for kw in ["fii", "foreign investor", "institutional"]):
            if any(kw in text_lower for kw in ["sell", "outflow", "exit", "pull"]):
                impacts.append("FII selling pressures NIFTY, especially large-caps. Watch if DII absorption holds")
            elif any(kw in text_lower for kw in ["buy", "inflow", "enter", "allocat"]):
                impacts.append("FII buying = strong rally potential, especially in large-cap financials and IT")
        
        # Currency
        if any(kw in text_lower for kw in ["rupee", "dollar", "currency", "forex"]):
            impacts.append("Rupee weakness benefits IT exporters (TCS, Infosys, Wipro) but hurts oil importers")
        
        # Geopolitical
        if any(kw in text_lower for kw in ["war", "conflict", "tension", "military"]):
            impacts.append("Geopolitical risk = safe-haven demand (gold up, equity down). Defence stocks may rally")
        
        # Earnings
        if any(kw in text_lower for kw in ["result", "earnings", "quarterly", "profit", "revenue"]):
            impacts.append("Earnings surprise drives sector rotation. Beat = gap up, miss = gap down at open")
        
        if not impacts:
            impacts.append("Monitor for developing impact on Indian markets")
        
        return " | ".join(impacts[:3])  # Max 3 impact points
    
    def _is_duplicate(self, title: str) -> bool:
        """Check if a similar event already exists."""
        title_words = set(title.lower().split())
        for existing in self._events:
            existing_words = set(existing.title.lower().split())
            # If 60%+ words overlap, consider duplicate
            overlap = len(title_words & existing_words) / max(len(title_words), 1)
            if overlap > 0.6:
                return True
        return False
    
    async def refresh(
        self,
        categories: Optional[List[EventCategory]] = None,
        initial_run: bool = False,
    ):
        """
        Run one refresh cycle — search for events across all categories.

        Args:
            categories: Optional list of specific categories to refresh.
                        Defaults to all (or STARTUP_CATEGORIES if initial_run).
            initial_run: If True, fetch only critical categories with 1 query each.
        """
        if not self._searcher:
            logger.warning("No search engine available for event monitoring")
            return

        # --- Redis cache: try loading cached events first ---
        if self._cache and not categories:
            cached = self._cache.get(_EVENTS_CACHE_KEY)
            if cached and isinstance(cached, list):
                with self._lock:
                    # Reconstruct MarketEvent objects from cached dicts
                    self._events = []
                    for evt_dict in cached:
                        try:
                            evt = MarketEvent(
                                title=evt_dict.get("title", ""),
                                summary=evt_dict.get("summary", ""),
                                category=EventCategory(evt_dict.get("category", "breaking")),
                                severity=EventSeverity(evt_dict.get("severity", 2)),
                                india_impact=evt_dict.get("india_impact", ""),
                                source=evt_dict.get("source", ""),
                                url=evt_dict.get("url", ""),
                            )
                            self._events.append(evt)
                        except Exception:
                            continue
                    from datetime import timezone as _tz
                    self._last_refresh = datetime.now(timezone(timedelta(hours=5, minutes=30)))
                logger.info(f"✅ Event monitor loaded {len(self._events)} events from Redis cache (0 API calls)")
                return

        # --- Acquire refresh lock (prevents thundering herd) ---
        if self._cache:
            if not self._cache.acquire_refresh_lock(_EVENTS_LOCK_KEY, ttl=120):
                logger.info("Event monitor: another instance is refreshing, skipping")
                return

        try:
            cats = categories or (STARTUP_CATEGORIES if initial_run else list(EventCategory))
            new_events = []

            # ── Layer 1: RSS Feeds (FREE, real-time, structured) ──
            if not categories and FEEDPARSER_AVAILABLE:
                try:
                    rss_results = self._fetch_rss_news()

                    for result in rss_results:
                        title = result.get("title", "")
                        snippet = result.get("snippet", "")

                        if not title or self._is_duplicate(title):
                            continue

                        combined_text = f"{title} {snippet}"
                        severity = self._score_severity(combined_text)
                        category_match = self._categorize_rss_article(title, snippet)
                        india_impact = self._assess_india_impact(combined_text, category_match)

                        if severity.value >= EventSeverity.MODERATE.value:
                            event = MarketEvent(
                                title=title,
                                summary=snippet[:400],
                                category=category_match,
                                severity=severity,
                                india_impact=india_impact,
                                source=result.get("source", "RSS"),
                                url=result.get("url", ""),
                            )
                            new_events.append(event)

                    logger.info(f"📰 RSS layer: {len(new_events)} events from RSS feeds")
                except Exception as e:
                    logger.error(f"RSS feed integration error: {e}")

            # ── Layer 2: Yahoo Finance (FREE, structured market data) ──
            if not categories and YFINANCE_AVAILABLE:
                try:
                    yf_results = self._fetch_yfinance_news()

                    for result in yf_results:
                        title = result.get("title", "")
                        if not title or self._is_duplicate(title):
                            continue

                        severity = self._score_severity(title)

                        if severity.value >= EventSeverity.MODERATE.value:
                            event = MarketEvent(
                                title=title,
                                summary=f"Market data via Yahoo Finance. {result.get('snippet', '')}",
                                category=EventCategory.DOMESTIC,
                                severity=severity,
                                india_impact="Market index news",
                                source="Yahoo Finance",
                                url=result.get("url", ""),
                            )
                            new_events.append(event)
                except Exception as e:
                    logger.error(f"Yahoo Finance integration error: {e}")

            # ── Layer 3: Web Search (DuckDuckGo → Tavily → Claude fallback) ──
            queries_per_cat = 1 if initial_run else 2  # Lighter first run

            for category in cats:
                queries = EVENT_SEARCH_QUERIES.get(category, [])

                for query in queries[:queries_per_cat]:
                    try:
                        results = self._web_search(query)

                        for result in results[:3]:  # Top 3 results per query
                            title = result.get("title", "")
                            snippet = result.get("snippet", "")
                            url = result.get("url", "")
                            source = result.get("source", "")

                            if not title or self._is_duplicate(title):
                                continue

                            combined_text = f"{title} {snippet}"
                            severity = self._score_severity(combined_text)
                            india_impact = self._assess_india_impact(combined_text, category)

                            # Only keep MODERATE+ events
                            if severity.value >= EventSeverity.MODERATE.value:
                                event = MarketEvent(
                                    title=title,
                                    summary=snippet[:400],
                                    category=category,
                                    severity=severity,
                                    india_impact=india_impact,
                                    source=source,
                                    url=url,
                                )
                                new_events.append(event)

                    except Exception as e:
                        logger.error(f"Error monitoring {category.value}: {e}")
                        continue

                # Stagger between categories to avoid API burst
                # Initial run: 10s gap (server is busy; RSS+yfinance already populated events)
                # Regular 10-min cycle: 5s gap
                stagger_delay = 10 if initial_run else 5
                await asyncio.sleep(stagger_delay)

            # Update events cache
            with self._lock:
                self._events.extend(new_events)
                self._events.sort(
                    key=lambda e: (-e.severity.value, -e.timestamp.timestamp())
                )
                cutoff = datetime.now(timezone(timedelta(hours=5, minutes=30))) - timedelta(hours=6)
                self._events = [
                    e for e in self._events
                    if e.timestamp > cutoff
                ][:self._max_events]
                self._last_refresh = datetime.now(timezone(timedelta(hours=5, minutes=30)))

            # Write to Redis cache for other instances / server restarts
            if self._cache:
                self._cache.set(
                    _EVENTS_CACHE_KEY,
                    [e.to_dict() for e in self._events],
                    ttl=_EVENTS_CACHE_TTL,
                )

            logger.info(f"Event monitor refreshed: {len(new_events)} new events, {len(self._events)} total")

        finally:
            # Always release the lock
            if self._cache:
                self._cache.release_refresh_lock(_EVENTS_LOCK_KEY)
    
    async def start_background_monitoring(self):
        """Start continuous background monitoring loop."""
        if self._running:
            logger.info("Background monitoring already running")
            return
        
        self._running = True
        logger.info(f"Starting background event monitoring (interval: {self._refresh_interval_minutes} min)")
        
        while self._running:
            try:
                await self.refresh()
                await asyncio.sleep(self._refresh_interval_minutes * 60)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Background monitor error: {e}")
                await asyncio.sleep(60)  # Wait 1 min on error
    
    def stop_background_monitoring(self):
        """Stop background monitoring."""
        self._running = False
        logger.info("Background event monitoring stopped")
    
    def get_latest_events(
        self,
        category: Optional[EventCategory] = None,
        min_severity: EventSeverity = EventSeverity.MODERATE,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Get latest events, optionally filtered."""
        with self._lock:
            filtered = self._events
            
            if category:
                filtered = [e for e in filtered if e.category == category]
            
            filtered = [e for e in filtered if e.severity.value >= min_severity.value]
            
            return [e.to_dict() for e in filtered[:limit]]
    
    def get_critical_alerts(self) -> List[Dict[str, Any]]:
        """Get only HIGH/CRITICAL/EXTREME events from last 2 hours."""
        cutoff = datetime.now(timezone(timedelta(hours=5, minutes=30))) - timedelta(hours=2)
        with self._lock:
            critical = [
                e for e in self._events
                if e.severity.value >= EventSeverity.HIGH.value
                and e.timestamp > cutoff
            ]
            return [e.to_dict() for e in critical]
    
    def get_agent_context(self) -> str:
        """
        Generate a context string to inject into every agent response.
        This is what makes Clarity aware of EVERYTHING happening.
        """
        critical = self.get_critical_alerts()
        recent = self.get_latest_events(limit=5)
        
        if not critical and not recent:
            return ""
        
        lines = []
        lines.append("=== LIVE EVENT AWARENESS (Auto-Updated) ===")
        
        if critical:
            lines.append("\n** CRITICAL ALERTS **")
            for evt in critical[:3]:
                severity = evt["severity_label"]
                lines.append(
                    f"[{severity}] {evt['title']}"
                )
                lines.append(f"  Impact: {evt['india_impact']}")
                lines.append(f"  Source: {evt['source']} | {int(evt['age_minutes'])} min ago")
        
        if recent:
            lines.append("\n** RECENT MARKET EVENTS **")
            for evt in recent[:5]:
                lines.append(f"- [{evt['category'].upper()}] {evt['title'][:80]}")
                lines.append(f"  India Impact: {evt['india_impact'][:150]}")
        
        if self._last_refresh:
            lines.append(f"\n(Last updated: {self._last_refresh.strftime('%I:%M %p IST')})")
        
        lines.append("=== END LIVE EVENTS ===")
        
        return "\n".join(lines)
    
    def get_event_summary_for_brief(self) -> Dict[str, Any]:
        """
        Get a structured event summary for the morning brief.
        Groups events by category with impact analysis.
        """
        events = self.get_latest_events(limit=20)
        
        by_category = {}
        for evt in events:
            cat = evt["category"]
            if cat not in by_category:
                by_category[cat] = []
            by_category[cat].append(evt)
        
        return {
            "total_events": len(events),
            "critical_count": len([e for e in events if e["severity"] >= 3]),
            "by_category": by_category,
            "top_events": events[:5],
            "last_updated": self._last_refresh.isoformat() if self._last_refresh else None,
        }
    
    def needs_refresh(self) -> bool:
        """Check if a refresh is needed."""
        if not self._last_refresh:
            return True
        elapsed = (
            datetime.now(timezone(timedelta(hours=5, minutes=30))) - self._last_refresh
        ).total_seconds() / 60
        return elapsed >= self._refresh_interval_minutes


# Global singleton
live_event_monitor = LiveEventMonitor()
