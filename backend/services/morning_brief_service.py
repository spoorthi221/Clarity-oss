"""
Morning Brief Service v3.0 — Zero Web Searches, Instant Load
=============================================================
Generates comprehensive pre-market AND intraday briefs for Indian traders.

v3.0 CHANGES (from v2.0):
- ZERO web search calls. Everything from yfinance + RSS + historical DB.
- Redis-cached with 4h TTL. Second request is instant.
- Global cues from yfinance (DJI, IXIC, GSPC, crude, gold, dollar).
- News from RSS feeds (ET, Mint, MoneyControl, Reuters).
- Key levels from yfinance OHLC + historical DB regime.
- FII/DII from RSS headlines (best available without scraping).
- Geopolitical from RSS global feeds.
- Live events from LiveEventMonitor (unchanged).

Data Sources (NO web search):
- yfinance (global indices, commodities, GIFT Nifty, India VIX)
- RSS feeds (news, FII/DII headlines, geopolitical)
- Historical Pattern DB (regime, drawdown context)
- Market service (Dhan/Yahoo for sectors + levels)
- Redis cache (4h TTL for brief, 15min for market data)
- LiveEventMonitor (event feed)
"""

import logging
import json
import os
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)

# --- yfinance for market data ---
try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False
    logger.warning("yfinance not installed — global cues will be limited")

# --- RSS for news ---
try:
    import feedparser
    FEEDPARSER_AVAILABLE = True
except ImportError:
    FEEDPARSER_AVAILABLE = False

# --- Redis cache ---
try:
    from services.redis_cache import RedisCache
    _cache = RedisCache()
    REDIS_AVAILABLE = True
except Exception:
    _cache = None
    REDIS_AVAILABLE = False

# --- Historical Pattern DB ---
try:
    from services.historical_db import historical_db
    HIST_DB_AVAILABLE = historical_db.is_loaded
except Exception:
    HIST_DB_AVAILABLE = False
    historical_db = None

# --- Market service (Dhan + Yahoo) ---
try:
    from services.kite_market_service import kite_market_service
except ImportError:
    kite_market_service = None

# --- Live event monitor ---
try:
    from services.live_event_monitor import live_event_monitor
    EVENT_MONITOR_AVAILABLE = True
except ImportError:
    EVENT_MONITOR_AVAILABLE = False

# --- Moneycontrol Service ---
try:
    from services.moneycontrol_service import get_moneycontrol_service
    mc_service = get_moneycontrol_service()
except ImportError:
    mc_service = None


# ============================================================================
# CONSTANTS
# ============================================================================

BRIEF_CACHE_KEY = "clarity:morning_brief"
BRIEF_CACHE_TTL = 14400  # 4 hours
MARKET_CACHE_TTL = 900   # 15 min for market data

# yfinance tickers for global cues
GLOBAL_TICKERS = {
    "S&P 500": "^GSPC",
    "Dow Jones": "^DJI",
    "NASDAQ": "^IXIC",
    "Nikkei 225": "^N225",
    "Hang Seng": "^HSI",
    "FTSE 100": "^FTSE",
    "Crude Oil (WTI)": "CL=F",
    "Gold": "GC=F",
    "USD/INR": "INR=X",
    "India VIX": "^INDIAVIX",
    "NIFTY 50": "^NSEI",
    "Bank NIFTY": "^NSEBANK",
}

# India-specific headline keywords (for India Today section and balanced overnight)
INDIA_HEADLINE_KEYWORDS = [
    "Nifty", "Sensex", "NSE", "BSE", "India market", "Indian market", "GIFT Nifty", "SGX Nifty",
    "RBI", "SEBI", "FII", "DII", "FPI", "Indian earnings", "quarterly results India",
    "Mumbai market", "Dalal Street", "Nifty 50", "Bank Nifty", "India VIX",
    "Rupee", "INR", "Indian rupee", "Bond yield India", "G-Sec",
]

# RSS feeds for news sections — ordered by reliability (working feeds first)
NEWS_FEEDS = [
    # ET Markets (most reliable — always up-to-date)
    {"name": "ET Markets",   "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"},
    {"name": "ET Stocks",    "url": "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms"},
    {"name": "ET Economy",   "url": "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms"},
    # LiveMint (reliable)
    {"name": "LiveMint Markets", "url": "https://www.livemint.com/rss/markets"},
    # MoneyControl (NOTE: RSS feeds appear stale/frozen as of Apr 2024 — kept as fallback)
    {"name": "MC Market Reports", "url": "https://www.moneycontrol.com/rss/marketreports.xml"},
    {"name": "MC Stocks",         "url": "https://www.moneycontrol.com/rss/lateststocks.xml"},
    {"name": "MC MF",             "url": "https://www.moneycontrol.com/rss/MFNews.xml"},
    {"name": "MC Economy",        "url": "https://www.moneycontrol.com/rss/economy.xml"},
    {"name": "MC Business",       "url": "https://www.moneycontrol.com/rss/business.xml"},
    {"name": "MC Commodities",    "url": "https://www.moneycontrol.com/rss/commodities.xml"},
    {"name": "MC IPO",            "url": "https://www.moneycontrol.com/rss/iponews.xml"},
    {"name": "MC Results",        "url": "https://www.moneycontrol.com/rss/results.xml"},
    {"name": "MC Technical",      "url": "https://www.moneycontrol.com/rss/technicals.xml"},
    {"name": "MC FII/DII",        "url": "https://www.moneycontrol.com/rss/marketoutlook.xml"},
    # Global
    {"name": "Reuters World", "url": "https://feeds.reuters.com/reuters/worldNews"},
]


# ============================================================================
# MORNING BRIEF SERVICE
# ============================================================================

class MorningBriefService:
    """
    v3.0 — Zero web searches. yfinance + RSS + Redis.
    Generates in <2s from cache, <10s fresh.
    """

    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._today_brief: Optional[Dict[str, Any]] = None
        self._brief_date: Optional[str] = None
        self._previous_brief: Optional[Dict[str, Any]] = None
        self._refresh_count: int = 0

    # ================================================================
    # CORE: Global Cues from yfinance (replaces 2 web searches)
    # ================================================================

    def get_global_cues(self) -> Dict[str, Any]:
        """
        Fetch global market cues prioritising GIFT Nifty from Moneycontrol + yfinance.
        US indices, Asian markets, crude, gold, dollar.
        Zero web searches.
        """
        # Check Redis cache first
        cache_key = "clarity:global_cues"
        if _cache:
            cached = _cache.get(cache_key)
            if cached:
                logger.info("Global cues: returning from cache")
                return cached

        try:
            markets = {}
            gift_chg_str = ""
            
            # 1. Fetch GIFT Nifty from Moneycontrol first
            if mc_service:
                gift_data = mc_service.get_gift_nifty_live()
                if gift_data and not gift_data.get("error") and gift_data.get("value"):
                    val = gift_data["value"]
                    change_pct = gift_data.get("change_percent") or 0.0
                    direction = "🟢" if change_pct > 0 else "🔴" if change_pct < 0 else "⚪"
                    markets["GIFT Nifty"] = {
                        "price": val,
                        "change_pct": change_pct,
                        "direction": direction,
                    }
                    gift_chg_str = f"GIFT Nifty at {val:,.2f} ({change_pct:+.2f}%)"

            if not YFINANCE_AVAILABLE and not markets:
                return {"section": "Global Cues", "data": {"summary": "market data not available"}}

            # 2. Fetch others from yfinance
            if YFINANCE_AVAILABLE:
                # Batch download for speed
                tickers_to_fetch = {
                    "S&P 500": "^GSPC", "Dow Jones": "^DJI", "NASDAQ": "^IXIC",
                    "Nikkei 225": "^N225", "Hang Seng": "^HSI",
                    "Crude Oil": "CL=F", "Gold": "GC=F", "USD/INR": "INR=X",
                }

                for name, ticker in tickers_to_fetch.items():
                    try:
                        t = yf.Ticker(ticker)
                        info = t.fast_info
                        price = info.last_price
                        prev = info.previous_close
                        if price and prev and prev > 0:
                            change = (price - prev) / prev * 100
                            markets[name] = {
                                "price": round(price, 2),
                                "change_pct": round(change, 2),
                                "direction": "🟢" if change > 0 else "🔴" if change < 0 else "⚪",
                            }
                    except Exception as e:
                        logger.debug(f"yfinance {name} failed: {e}")

            # Build the result
            global_text = []
            if "GIFT Nifty" in markets:
                data = markets["GIFT Nifty"]
                global_text.append(f"{data['direction']} GIFT Nifty: {data['price']:,.1f} ({data['change_pct']:+.1f}%)")
                
            for name, data in markets.items():
                if name != "GIFT Nifty":
                    global_text.append(f"{data['direction']} {name}: {data['price']:,.1f} ({data['change_pct']:+.1f}%)")

            result = {
                "section": "Global Cues",
                "data": {
                    "markets": markets,
                    "global_markets": " | ".join(global_text) if global_text else "Data loading...",
                    "gift_nifty": gift_chg_str if gift_chg_str else "Check moneycontrol.com for live GIFT Nifty",
                    "source": "moneycontrol + yfinance",
                },
                "interpretation_guide": (
                    "GIFT Nifty (earlier SGX Nifty) indicates opening direction. "
                    "US markets closing strong = positive opening expected. "
                    "Crude oil rise = negative for India (import dependent). "
                    "Dollar strength = FII outflow pressure."
                ),
                "last_updated": datetime.now().isoformat()
            }

            # Cache for 15 min
            if _cache:
                _cache.set(cache_key, result, ttl=MARKET_CACHE_TTL)

            return result

        except Exception as e:
            logger.error(f"Global cues error: {e}")
            return {"section": "Global Cues", "error": str(e)}

    # ================================================================
    # FII/DII from Moneycontrol (exact numbers) + RSS fallback
    # ================================================================

    def get_fii_dii_data(self, max_retries: int = 2) -> Dict[str, Any]:
        """
        Fetch FII/DII data from Moneycontrol with retry; fallback to RSS headlines.
        Always returns a section with a non-empty user-visible summary or error_reason.
        """
        FII_DII_LOG = "fii_dii_pipeline"
        summary_parts: List[str] = []
        source_used = "none"
        error_reason: Optional[str] = None

        def _has_cr_data(parts: List[str]) -> bool:
            return bool(parts and "Cr" in (parts[0] or ""))

        try:
            # --- Primary: Moneycontrol with retry ---
            if mc_service:
                for attempt in range(1, max_retries + 1):
                    logger.info(f"[{FII_DII_LOG}] mbs_mc_fetch attempt={attempt}", extra={"stage": "mbs_fetch"})
                    mc_data = mc_service.get_fii_dii_provisional()
                    if mc_data and not mc_data.get("error"):
                        fii_net = mc_data.get("fii_net")
                        dii_net = mc_data.get("dii_net")
                        if fii_net is not None or dii_net is not None:
                            parts = []
                            if fii_net is not None:
                                fii_trend = "Bought" if fii_net > 0 else "Sold"
                                parts.append(f"FIIs {fii_trend} ₹{abs(fii_net):,.2f} Cr")
                            if dii_net is not None:
                                dii_trend = "Bought" if dii_net > 0 else "Sold"
                                parts.append(f"DIIs {dii_trend} ₹{abs(dii_net):,.2f} Cr")
                            if parts:
                                summary_parts.append(" | ".join(parts) + f" ({mc_data.get('date', 'Latest')})")
                                source_used = "moneycontrol_scraper"
                                logger.info(f"[{FII_DII_LOG}] mbs_parser_ok has_fii={fii_net is not None} has_dii={dii_net is not None}")
                                break
                    if attempt < max_retries:
                        import time
                        time.sleep(0.8 * attempt)

            # --- Fallback: RSS headlines ---
            if not _has_cr_data(summary_parts):
                logger.info(f"[{FII_DII_LOG}] mbs_rss_fallback", extra={"stage": "mbs_rss_fallback"})
                headlines = self._get_rss_headlines(
                    keywords=["FII", "DII", "foreign institutional", "domestic institutional", "FPI", "mutual fund flow"],
                    max_results=5,
                )
                if headlines:
                    summary_parts.append(" | ".join([h["title"] for h in headlines[:3]]))
                    source_used = "rss_feeds"

            # --- Ensure UI never sees empty without explanation ---
            if not summary_parts or (len(summary_parts) == 1 and len(summary_parts[0]) < 20):
                error_reason = "Source temporarily unavailable or data not yet published."
                summary_parts.append(
                    "Institutional flow data is temporarily unavailable. "
                    "NSE/Moneycontrol publish provisional FII/DII after market hours. "
                    "Try refreshing in a few minutes or check moneycontrol.com/stocks/marketstats/fii_dii_activity."
                )
                source_used = "fallback_message"
                logger.warning(f"[{FII_DII_LOG}] mbs_fallback_message used (no Cr data, no RSS)")

            summary = " | ".join(summary_parts)[:600]
            return {
                "section": "FII/DII Activity",
                "data": {
                    "summary": summary,
                    "headlines": [],  # keep structure; headlines only when from RSS
                    "source": source_used,
                    **({"error_reason": error_reason} if error_reason else {}),
                },
                "interpretation_guide": (
                    "FII buying = bullish (foreign capital inflow). "
                    "FII selling + DII buying = domestic support. "
                    "Both selling = cautious sentiment."
                ),
                "last_updated": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.exception(f"[{FII_DII_LOG}] mbs_error error={e}", extra={"stage": "mbs_error"})
            error_reason = str(e)
            return {
                "section": "FII/DII Activity",
                "data": {
                    "summary": "Institutional flow data could not be loaded. Please try again or check NSE/Moneycontrol after market close.",
                    "source": "error",
                    "error_reason": error_reason,
                },
                "interpretation_guide": "FII/DII data is published after market hours. Retry or check back later.",
                "last_updated": datetime.now().isoformat(),
                "error": error_reason,
            }

    # ================================================================
    # Key Levels from yfinance + Historical DB (replaces 1 web search)
    # ================================================================

    def get_key_levels(self) -> Dict[str, Any]:
        """
        Get key technical levels for NIFTY and BANKNIFTY.
        Uses yfinance for OHLC, then computes pivot points.
        Augments with Historical DB regime context.
        """
        try:
            levels = {}

            # Market service first (Dhan/Yahoo)
            if kite_market_service:
                for idx_name, key in [("NIFTY", "NIFTY50"), ("BANKNIFTY", "BANKNIFTY")]:
                    data = kite_market_service.get_index_status(key)
                    if data and "warning" not in data:
                        levels[idx_name] = self._compute_pivot_levels(idx_name, data)

            # Fallback: yfinance
            if not levels and YFINANCE_AVAILABLE:
                for idx_name, ticker in [("NIFTY", "^NSEI"), ("BANKNIFTY", "^NSEBANK")]:
                    try:
                        t = yf.Ticker(ticker)
                        info = t.fast_info
                        h = info.day_high or info.last_price * 1.005
                        l = info.day_low or info.last_price * 0.995
                        c = info.last_price
                        prev = info.previous_close

                        if c and h and l:
                            data = {
                                "high": h, "low": l, "current": c,
                                "change_percent": round((c - prev) / prev * 100, 2) if prev else 0,
                            }
                            levels[idx_name] = self._compute_pivot_levels(idx_name, data)
                            levels[idx_name]["source"] = "yfinance"
                    except Exception as e:
                        logger.debug(f"yfinance {idx_name} levels failed: {e}")

            # Add regime context from Historical DB
            if HIST_DB_AVAILABLE and historical_db:
                snap = historical_db.get_current_snapshot("nifty")
                if "error" not in snap:
                    levels["regime_context"] = {
                        "current_regime": snap.get("regime", "unknown"),
                        "drawdown_from_ath": snap.get("drawdown_from_ath", "N/A"),
                        "above_200dma": snap.get("above_200dma", None),
                    }

            return {
                "section": "Key Levels",
                "data": levels if levels else {"summary": "Key levels loading..."},
                "interpretation_guide": (
                    "Pivot = equilibrium level. Price above pivot = bullish bias. "
                    "R1/R2 = resistance zones (sellers expected). "
                    "S1/S2 = support zones (buyers expected). "
                    "Break above R1 with volume = strong bullish. Break below S1 = bearish."
                ),
                "last_updated": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Key levels error: {e}")
            return {"section": "Key Levels", "error": str(e)}

    def _compute_pivot_levels(self, name: str, data: Dict) -> Dict:
        """Compute classic pivot point levels from OHLC."""
        h = data.get("high", 0)
        l = data.get("low", 0)
        c = data.get("current", data.get("close", 0))

        if not all([h, l, c]):
            return {"summary": f"{name} data incomplete"}

        pivot = (h + l + c) / 3
        return {
            "current": round(c, 2),
            "change_percent": data.get("change_percent", 0),
            "day_high": round(h, 2),
            "day_low": round(l, 2),
            "pivot": round(pivot, 2),
            "resistance_1": round(2 * pivot - l, 2),
            "resistance_2": round(pivot + (h - l), 2),
            "support_1": round(2 * pivot - h, 2),
            "support_2": round(pivot - (h - l), 2),
            "source": "market_data",
        }

    # ================================================================
    # Sector Rotation from Kite or yfinance (replaces 1 web search)
    # ================================================================

    def get_sector_rotation(self) -> Dict[str, Any]:
        """Sector performance — market service first, then yfinance."""
        try:
            if kite_market_service:
                sectors = kite_market_service.get_all_sector_performance()
                if sectors and not any("warning" in str(s) for s in sectors):
                    top_3 = sectors[:3]
                    bottom_3 = sectors[-3:]
                    return {
                        "section": "Sector Rotation",
                        "data": {
                            "top_sectors": [
                                {"name": s.get("sector", s.get("name", "")), "change_percent": s.get("change_percent", 0)}
                                for s in top_3
                            ],
                            "bottom_sectors": [
                                {"name": s.get("sector", s.get("name", "")), "change_percent": s.get("change_percent", 0)}
                                for s in bottom_3
                            ],
                            "source": "market_data",
                        },
                        "last_updated": datetime.now().isoformat()
                    }

            # Fallback: yfinance sector indices
            if YFINANCE_AVAILABLE:
                sector_tickers = {
                    "Bank": "^NSEBANK", "IT": "^CNXIT", "Pharma": "^CNXPHARMA",
                    "Auto": "^CNXAUTO", "Metal": "^CNXMETAL", "FMCG": "^CNXFMCG",
                    "Realty": "^CNXREALTY", "Energy": "^CNXENERGY", "Infra": "^CNXINFRA",
                }
                sectors = []
                for name, ticker in sector_tickers.items():
                    try:
                        t = yf.Ticker(ticker)
                        info = t.fast_info
                        price = info.last_price
                        prev = info.previous_close
                        if price and prev and prev > 0:
                            change = (price - prev) / prev * 100
                            sectors.append({"name": name, "change_percent": round(change, 2)})
                    except Exception:
                        pass

                if sectors:
                    sectors.sort(key=lambda x: x["change_percent"], reverse=True)
                    return {
                        "section": "Sector Rotation",
                        "data": {
                            "top_sectors": sectors[:3],
                            "bottom_sectors": sectors[-3:],
                            "all_sectors": sectors,
                            "source": "yfinance",
                        },
                        "interpretation_guide": (
                            "Money rotating into IT/Pharma = defensive positioning. "
                            "Money into Banks/Metals = risk-on, growth expectation."
                        ),
                        "last_updated": datetime.now().isoformat()
                    }

            return {
                "section": "Sector Rotation",
                "data": {"summary": "Sector data loading..."},
                "last_updated": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Sector rotation error: {e}")
            return {"section": "Sector Rotation", "error": str(e)}

    # ================================================================
    # Market Sentiment from yfinance (replaces 1 web search)
    # ================================================================

    def get_market_sentiment(self) -> Dict[str, Any]:
        """India VIX from yfinance. PCR/A-D ratio not available via yfinance."""
        try:
            vix_data = None
            if YFINANCE_AVAILABLE:
                try:
                    t = yf.Ticker("^INDIAVIX")
                    info = t.fast_info
                    vix_data = {
                        "value": round(info.last_price, 2) if info.last_price else None,
                        "prev_close": round(info.previous_close, 2) if info.previous_close else None,
                    }
                    if vix_data["value"] and vix_data["prev_close"]:
                        vix_data["change_pct"] = round(
                            (vix_data["value"] - vix_data["prev_close"]) / vix_data["prev_close"] * 100, 1
                        )
                except Exception as e:
                    logger.debug(f"VIX fetch failed: {e}")

            summary_parts = []
            if vix_data and vix_data.get("value"):
                v = vix_data["value"]
                trend = "🟢 Low fear" if v < 14 else "🟡 Moderate" if v < 20 else "🔴 High fear"
                summary_parts.append(f"India VIX: {v} ({trend})")

                # Add historical regime context
                if HIST_DB_AVAILABLE and historical_db:
                    snap = historical_db.get_current_snapshot()
                    if "error" not in snap:
                        summary_parts.append(f"Regime: {snap.get('regime', 'N/A')}")
                        summary_parts.append(f"Drawdown from ATH: {snap.get('drawdown_from_ath', 'N/A')}")

            return {
                "section": "Market Sentiment",
                "data": {
                    "india_vix": vix_data,
                    "summary": " | ".join(summary_parts) if summary_parts else "Sentiment data loading...",
                    "source": "yfinance",
                },
                "interpretation_guide": (
                    "VIX > 20 = high fear, market volatile. VIX < 13 = complacent, potential reversal. "
                    "PCR > 1.2 = too many puts, potential bottom. PCR < 0.7 = too many calls, potential top."
                ),
                "last_updated": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Sentiment error: {e}")
            return {"section": "Market Sentiment", "error": str(e)}

    # ================================================================
    # Economic Calendar (static, no API needed)
    # ================================================================

    def get_economic_calendar(self) -> Dict[str, Any]:
        """Upcoming events — static reference + RSS search."""
        try:
            headlines = self._get_rss_headlines(
                keywords=["RBI", "GDP", "CPI", "IIP", "earnings", "quarterly results",
                           "monetary policy", "fiscal", "auction", "trade data"],
                max_results=5,
            )
            summary = " | ".join([h["title"] for h in headlines[:3]]) if headlines else (
                "Check RBI calendar at rbi.org.in and NSE corporate actions at nseindia.com"
            )

            return {
                "section": "Economic Calendar",
                "data": {
                    "summary": summary[:400],
                    "headlines": headlines[:3],
                    "source": "rss_feeds",
                },
                "last_updated": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Calendar error: {e}")
            return {"section": "Economic Calendar", "error": str(e)}

    # ================================================================
    # India Today — India-focused headlines for opening context
    # ================================================================

    def _news_items_to_headlines(self, items: List[Dict]) -> List[Dict[str, str]]:
        """Convert news_market_service items to headline format used by frontend."""
        return [
            {
                "title": item.get("title", ""),
                "source": item.get("source", ""),
                "link": item.get("url", ""),
                "published": item.get("published_date") or item.get("fetched_at", ""),
            }
            for item in items
        ]

    def get_india_today_section(self) -> Dict[str, Any]:
        """
        India-specific headlines. Primary: news_market_service (Tavily-backed).
        Fallback: RSS feeds.
        """
        try:
            headlines = []
            source = "rss_india_feeds"

            # Primary: read from news_market_service (already refreshed in background)
            try:
                from services.news_market_service import news_market_service
                items = news_market_service.get_category_news("indian_market", limit=6)
                if items:
                    headlines = self._news_items_to_headlines(items)
                    source = "news_market_service"
                    logger.debug(f"India Today: {len(headlines)} headlines from news_market_service")
            except Exception as e:
                logger.debug(f"India Today: news_market_service unavailable ({e}), falling back to RSS")

            # Fallback: RSS feeds
            if not headlines:
                headlines = self._get_rss_headlines(
                    keywords=INDIA_HEADLINE_KEYWORDS,
                    max_results=6,
                )
                source = "rss_india_feeds"

            if headlines:
                summary = " | ".join([h["title"] for h in headlines[:4]])
            else:
                summary = "No India-specific headlines available. Check Moneycontrol/ET Markets for latest."

            return {
                "section": "India Today",
                "data": {
                    "summary": summary[:500],
                    "headlines": headlines[:5],
                    "source": source,
                },
                "interpretation_guide": (
                    "India Today: domestic indices, RBI/SEBI, FII/DII, and Indian earnings. "
                    "Use this to set context before global cues."
                ),
                "last_updated": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"India Today section error: {e}")
            return {"section": "India Today", "error": str(e)}

    # ================================================================
    # Overnight Developments from RSS (replaces 3 web searches)
    # ================================================================

    def get_overnight_developments(self) -> Dict[str, Any]:
        """Overnight news — India + global. Primary: news_market_service. Fallback: RSS."""
        try:
            headlines = []
            source = "rss_feeds"

            # Primary: combine global_markets + indian_market from news_market_service
            try:
                from services.news_market_service import news_market_service
                global_items = news_market_service.get_category_news("global_markets", limit=5)
                india_items = news_market_service.get_category_news("indian_market", limit=5)
                combined = (global_items or []) + (india_items or [])
                if combined:
                    headlines = self._news_items_to_headlines(combined)
                    source = "news_market_service"
            except Exception as e:
                logger.debug(f"Overnight: news_market_service unavailable ({e}), falling back to RSS")

            # Fallback: RSS feeds
            if not headlines:
                keywords = list(dict.fromkeys(
                    INDIA_HEADLINE_KEYWORDS[:12] +
                    ["US market", "Wall Street", "Dow", "Nasdaq", "S&P", "overnight", "Asia market",
                     "GIFT Nifty", "SGX", "Fed", "tariff", "crude oil"]
                ))
                headlines = self._get_rss_headlines(keywords=keywords, max_results=10)
                source = "rss_feeds"

            if headlines:
                summary = " | ".join([h["title"] for h in headlines[:5]])
            else:
                summary = "No significant overnight developments detected."

            return {
                "section": "Overnight Developments",
                "data": {
                    "summary": summary,
                    "headlines": headlines[:5],
                    "source": source,
                },
                "interpretation_guide": (
                    "Overnight developments set the tone for Indian market opening. "
                    "Strong US close + positive Asia = gap up likely. "
                    "Geopolitical events overnight = high VIX at open."
                ),
                "last_updated": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Overnight error: {e}")
            return {"section": "Overnight Developments", "error": str(e)}

    # ================================================================
    # Geopolitical Watch from RSS (replaces 1 web search)
    # ================================================================

    def get_geopolitical_watch(self) -> Dict[str, Any]:
        """Active geopolitical risks. Primary: news_market_service search. Fallback: RSS."""
        geo_keywords = ["geopolitical", "tariff", "sanction", "war", "conflict",
                        "tension", "trade war", "missile", "nuclear", "Iran",
                        "China", "Taiwan", "Russia", "Trump"]
        try:
            headlines = []
            source = "rss_feeds"

            # Primary: search news_market_service cache for geopolitical terms
            try:
                from services.news_market_service import news_market_service
                items = []
                for kw in ["war", "tariff", "geopolitical", "sanction", "conflict"]:
                    items.extend(news_market_service.search_news(kw))
                # Deduplicate by title
                seen = set()
                unique = []
                for item in items:
                    key = item.get("title", "").strip().lower()
                    if key not in seen:
                        seen.add(key)
                        unique.append(item)
                if unique:
                    headlines = self._news_items_to_headlines(unique[:5])
                    source = "news_market_service"
            except Exception as e:
                logger.debug(f"Geopolitical: news_market_service unavailable ({e}), falling back to RSS")

            # Fallback: Reuters RSS
            if not headlines:
                headlines = self._get_rss_headlines(
                    keywords=geo_keywords,
                    max_results=5,
                    feeds=[{"name": "Reuters World", "url": "https://feeds.reuters.com/reuters/worldNews"}],
                )
                source = "rss_feeds"

            if headlines:
                risks = " | ".join([h["title"] for h in headlines[:3]])
            else:
                risks = "No elevated geopolitical risks detected."

            return {
                "section": "Geopolitical Watch",
                "data": {
                    "active_risks": risks[:500],
                    "headlines": headlines[:3],
                    "source": source,
                },
                "interpretation_guide": (
                    "Geopolitical risks affect India through: (1) Oil prices, (2) FII flows, "
                    "(3) Currency pressure, (4) Supply chain disruption. "
                    "Monitor defence stocks (HAL, BEL) as hedge during tensions."
                ),
                "last_updated": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Geopolitical error: {e}")
            return {"section": "Geopolitical Watch", "error": str(e)}

    # ================================================================
    # Live Events (unchanged — from event monitor)
    # ================================================================

    def get_live_events_section(self) -> Dict[str, Any]:
        """Live events from the event monitor."""
        try:
            if not EVENT_MONITOR_AVAILABLE:
                return {"section": "Live Events", "data": {"summary": "Event monitor not available"}}

            events = live_event_monitor.get_latest_events(limit=5)
            critical = live_event_monitor.get_critical_alerts()

            return {
                "section": "Live Events & Breaking News",
                "data": {
                    "critical_alerts": critical,
                    "recent_events": events,
                    "total_tracked": len(events),
                },
                "interpretation_guide": (
                    "Critical alerts require immediate attention — they may invalidate existing setups."
                ),
                "last_updated": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Live events error: {e}")
            return {"section": "Live Events", "error": str(e)}

    # ================================================================
    # GENERATE FULL BRIEF
    # ================================================================

    def generate_full_brief(self) -> Dict[str, Any]:
        """
        Generate the complete morning brief.
        v3.0: Redis-cached, zero web searches.
        """
        today = datetime.now().strftime("%Y-%m-%d")

        # Check Redis cache first (4h TTL)
        if _cache:
            cached = _cache.get(BRIEF_CACHE_KEY)
            if cached and cached.get("date") == today:
                logger.info("✅ Morning brief: returning from Redis cache (instant)")
                return cached

        # Check in-memory cache (15 min)
        if (self._brief_date == today and
            self._today_brief and
            self._today_brief.get("_generated_at")):
            generated = datetime.fromisoformat(self._today_brief["_generated_at"])
            if datetime.now() - generated < timedelta(minutes=15):
                logger.info("Returning in-memory cached brief (< 15 min old)")
                return self._today_brief

        logger.info("Generating fresh morning brief v3.0 (zero web searches)...")
        self._refresh_count += 1

        # Save previous brief for change detection
        self._previous_brief = self._today_brief

        # Gather all sections
        brief = {
            "title": f"Clarity Market Intelligence Brief — {datetime.now().strftime('%A, %B %d, %Y')}",
            "subtitle": f"v3.0 | Zero web searches | Instant load",
            "date": today,
            "market_status": self._get_market_status(),
            "sections": {
                "india_today": self.get_india_today_section(),
                "fii_dii": self.get_fii_dii_data(),
                "global_cues": self.get_global_cues(),
                "sector_rotation": self.get_sector_rotation(),
                "key_levels": self.get_key_levels(),
                "sentiment": self.get_market_sentiment(),
                "calendar": self.get_economic_calendar(),
                "live_events": self.get_live_events_section(),
                "overnight": self.get_overnight_developments(),
                "geopolitical": self.get_geopolitical_watch(),
            },
            "quick_take": self._generate_quick_take(),
            "what_changed": self._detect_changes(
                {"market_status": self._get_market_status()},
                self._previous_brief
            ),
            "_generated_at": datetime.now().isoformat(),
            "_refresh_count": self._refresh_count,
            "_data_sources": "yfinance + RSS + historical_db + kite + event_monitor",
            "disclaimer": (
                "This brief is AI-generated market intelligence using live data feeds, "
                "not investment advice. Data may be delayed. Always verify with official sources."
            )
        }

        # Cache in Redis (4h TTL)
        if _cache:
            _cache.set(BRIEF_CACHE_KEY, brief, ttl=BRIEF_CACHE_TTL)
            logger.info(f"✅ Morning brief cached in Redis (TTL: {BRIEF_CACHE_TTL}s)")

        # In-memory cache
        self._today_brief = brief
        self._brief_date = today

        return brief

    # ================================================================
    # QUICK TAKE (from data, no web search)
    # ================================================================

    def _generate_quick_take(self) -> str:
        """Quick take from available data — no web search."""
        parts = []

        # Current regime from historical DB
        if HIST_DB_AVAILABLE and historical_db:
            snap = historical_db.get_current_snapshot()
            if "error" not in snap:
                parts.append(
                    f"NIFTY at {snap['close']} in {snap['regime']} regime, "
                    f"{snap.get('drawdown_from_ath', 'N/A')} from ATH."
                )
                if snap.get("above_200dma"):
                    parts.append("Trading above 200-DMA.")
                else:
                    parts.append("⚠️ Trading below 200-DMA — watch for trend reversal.")

        if not parts:
            parts.append("Morning brief generated. Check individual sections for details.")

        return " ".join(parts)

    # ================================================================
    # HELPERS
    # ================================================================

    def _get_market_status(self) -> str:
        """Determine current market status."""
        now = datetime.now()
        weekday = now.weekday()
        hour = now.hour
        minute = now.minute

        if weekday >= 5:
            return "Closed (Weekend)"
        elif hour < 9:
            return "Pre-Market"
        elif hour == 9 and minute < 15:
            return "Pre-Open Session"
        elif (hour == 9 and minute >= 15) or (9 < hour < 15):
            return "Market Open"
        elif hour == 15 and minute < 30:
            return "Market Open"
        elif hour == 15 and minute >= 30:
            return "Just Closed"
        else:
            return "Closed"

    def _detect_changes(self, new_brief: Dict, old_brief: Optional[Dict]) -> Dict[str, Any]:
        """Detect what changed between two briefs."""
        if not old_brief:
            return {"changes": "First brief of the day — no previous data to compare."}

        changes = []
        old_status = old_brief.get("market_status", "")
        new_status = new_brief.get("market_status", "")
        if old_status != new_status:
            changes.append(f"Market status changed: {old_status} → {new_status}")

        new_events = new_brief.get("sections", {}).get("live_events", {})
        if new_events and new_events.get("data", {}).get("critical_alerts"):
            changes.append(
                f"NEW CRITICAL ALERTS: {len(new_events['data']['critical_alerts'])} "
                "critical events since last brief"
            )

        if not changes:
            changes.append("No significant changes since last brief")

        return {
            "changes": changes,
            "previous_brief_time": old_brief.get("_generated_at", "Unknown"),
            "refresh_number": self._refresh_count,
        }

    def _get_rss_headlines(
        self,
        keywords: List[str],
        max_results: int = 5,
        feeds: Optional[List[Dict]] = None,
        max_age_days: int = 3,
    ) -> List[Dict[str, str]]:
        """Fetch and filter RSS headlines by keywords, skipping stale entries."""
        if not FEEDPARSER_AVAILABLE:
            return []

        target_feeds = feeds or NEWS_FEEDS
        results = []
        seen_titles = set()
        cutoff = datetime.now().astimezone() - timedelta(days=max_age_days)

        for feed_info in target_feeds:
            try:
                feed = feedparser.parse(feed_info["url"])
                for entry in feed.entries[:20]:
                    title = entry.get("title", "")
                    published_str = entry.get("published", "")

                    # Skip entries older than max_age_days
                    if published_str:
                        try:
                            pub_dt = parsedate_to_datetime(published_str)
                            if pub_dt < cutoff:
                                continue
                        except Exception:
                            pass  # If we can't parse the date, include it

                    # Deduplicate by title (same article in multiple feeds)
                    title_key = title.strip().lower()
                    if title_key in seen_titles:
                        continue
                    seen_titles.add(title_key)

                    # Check if any keyword matches (case-insensitive)
                    if any(kw.lower() in title.lower() for kw in keywords):
                        results.append({
                            "title": title,
                            "source": feed_info["name"],
                            "link": entry.get("link", ""),
                            "published": published_str,
                        })
                        if len(results) >= max_results:
                            return results
            except Exception as e:
                logger.debug(f"RSS feed {feed_info['name']} failed: {e}")
                continue

        return results[:max_results]

    # ================================================================
    # OUTPUT: Formatted text (used by the AI agent tool)
    # ================================================================

    def get_brief_summary_text(self) -> str:
        """
        Formatted text summary of the morning brief.
        Used by the AI agent when users ask for the morning brief.
        """
        brief = self.generate_full_brief()

        lines = []
        lines.append(f"# {brief['title']}")
        lines.append(f"*{brief.get('subtitle', '')}*")
        lines.append(f"**Market Status:** {brief['market_status']}")
        lines.append("")

        # What Changed
        what_changed = brief.get("what_changed", {})
        changes = what_changed.get("changes", [])
        if changes and changes != ["No significant changes since last brief"] and changes != "First brief of the day — no previous data to compare.":
            lines.append("## ⚡ What Changed Since Last Brief")
            if isinstance(changes, list):
                for change in changes:
                    lines.append(f"  - {change}")
            else:
                lines.append(str(changes))
            lines.append("")

        # Quick Take
        lines.append("## Quick Take")
        lines.append(brief.get("quick_take", ""))
        lines.append("")

        # India Today (India-first context)
        india_today = brief["sections"].get("india_today", {})
        if "error" not in india_today and india_today.get("data", {}).get("summary"):
            lines.append("## 🇮🇳 India Today")
            lines.append(india_today.get("data", {}).get("summary", ""))
            lines.append("")

        # CRITICAL ALERTS
        live = brief["sections"].get("live_events", {})
        if "error" not in live and live.get("data", {}).get("critical_alerts"):
            lines.append("## 🚨 CRITICAL ALERTS")
            for alert in live["data"]["critical_alerts"][:3]:
                lines.append(f"**[{alert.get('severity_label', 'HIGH')}]** {alert.get('title', '')}")
                lines.append(f"  India Impact: {alert.get('india_impact', '')}")
                lines.append(f"  Source: {alert.get('source', '')} | {int(alert.get('age_minutes', 0))} min ago")
            lines.append("")

        # Overnight Developments
        overnight = brief["sections"].get("overnight", {})
        if "error" not in overnight:
            lines.append("## 🌙 Overnight Developments")
            lines.append(overnight.get("data", {}).get("summary", "No significant developments"))
            lines.append("")

        # FII/DII
        fii = brief["sections"].get("fii_dii", {})
        lines.append("## FII/DII Activity")
        if "error" not in fii:
            lines.append(fii.get("data", {}).get("summary", "Data not available"))
            lines.append(f"*{fii.get('interpretation_guide', '')}*")
        lines.append("")

        # Global Cues
        gc = brief["sections"].get("global_cues", {})
        lines.append("## Global Cues")
        if "error" not in gc:
            lines.append(gc.get("data", {}).get("global_markets", ""))
            gift = gc.get("data", {}).get("gift_nifty", "")
            if gift:
                lines.append(f"**GIFT Nifty:** {gift}")
        lines.append("")

        # Sector Rotation
        sr = brief["sections"].get("sector_rotation", {})
        lines.append("## Sector Rotation")
        if "error" not in sr:
            data = sr.get("data", {})
            if "top_sectors" in data:
                lines.append("**Top Sectors:**")
                for s in data["top_sectors"]:
                    lines.append(f"  - {s['name']}: {s['change_percent']:+.2f}%")
                lines.append("**Bottom Sectors:**")
                for s in data["bottom_sectors"]:
                    lines.append(f"  - {s['name']}: {s['change_percent']:+.2f}%")
            else:
                lines.append(data.get("summary", ""))
        lines.append("")

        # Key Levels
        kl = brief["sections"].get("key_levels", {})
        lines.append("## Key Levels")
        if "error" not in kl:
            data = kl.get("data", {})
            for idx_name in ["NIFTY", "BANKNIFTY"]:
                if idx_name in data:
                    lvl = data[idx_name]
                    lines.append(f"**{idx_name}:** {lvl['current']} ({lvl['change_percent']:+.2f}%)")
                    lines.append(f"  Support: S1={lvl['support_1']} | S2={lvl['support_2']}")
                    lines.append(f"  Resistance: R1={lvl['resistance_1']} | R2={lvl['resistance_2']}")
                    lines.append(f"  Pivot: {lvl['pivot']}")
            # Regime context
            regime_ctx = data.get("regime_context", {})
            if regime_ctx:
                lines.append(f"  Regime: {regime_ctx.get('current_regime', 'N/A')} | "
                             f"Drawdown: {regime_ctx.get('drawdown_from_ath', 'N/A')} | "
                             f"Above 200-DMA: {'Yes' if regime_ctx.get('above_200dma') else 'No'}")
            if "summary" in data:
                lines.append(data["summary"])
        lines.append("")

        # Sentiment
        sent = brief["sections"].get("sentiment", {})
        lines.append("## Market Sentiment")
        if "error" not in sent:
            lines.append(sent.get("data", {}).get("summary", ""))
        lines.append("")

        # Geopolitical Watch
        geo = brief["sections"].get("geopolitical", {})
        if "error" not in geo:
            lines.append("## 🌍 Geopolitical Watch")
            lines.append(geo.get("data", {}).get("active_risks", "No elevated risks"))
            lines.append(f"*{geo.get('interpretation_guide', '')}*")
            lines.append("")

        # Live Events Feed
        if "error" not in live and live.get("data", {}).get("recent_events"):
            lines.append("## 📡 Live Event Feed")
            for evt in live["data"]["recent_events"][:5]:
                lines.append(f"- [{evt.get('category', '').upper()}] {evt.get('title', '')[:80]}")
            lines.append("")

        # Calendar
        cal = brief["sections"].get("calendar", {})
        lines.append("## Economic Calendar")
        if "error" not in cal:
            lines.append(cal.get("data", {}).get("summary", ""))

        return "\n".join(lines)


# Global singleton
morning_brief_service = MorningBriefService()
