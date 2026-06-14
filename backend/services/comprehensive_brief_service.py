"""
Comprehensive Morning Brief Service
====================================
Generates insanely user-friendly, highly accurate, and understandable morning market briefs.

Features:
- 6 comprehensive sections: FII/DII, Global Cues, Sector Rotation, Key Levels, Sentiment, Calendar
- Hybrid data approach: Market service (Dhan/Yahoo) + web search
- Integration with live event monitor for breaking news
- Clear interpretation guides for each section
- Caching to avoid redundant API calls

Architecture:
- Leverages market service (kite_market_service), free_market_service, live_event_monitor
- Uses web search for FII/DII, sentiment indicators, calendar
- Returns JSON matching frontend expectations exactly
"""

import logging
import json
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List
import asyncio
from functools import lru_cache

logger = logging.getLogger(__name__)

# Import existing services
try:
    from services.kite_market_service import kite_market_service
    from services.free_market_service import free_market_service
    from services.live_event_monitor import live_event_monitor
    from agent.tools.web_search import WebSearchTool
    SERVICES_AVAILABLE = True
except ImportError as e:
    logger.warning(f"Service import failed: {e}")
    SERVICES_AVAILABLE = False

try:
    from services.historical_db import historical_db
    HIST_DB_AVAILABLE = getattr(historical_db, "is_loaded", False)
except Exception:
    HIST_DB_AVAILABLE = False
    historical_db = None


class ComprehensiveBriefService:
    """
    Generates comprehensive morning market briefs with 6 key sections.
    """

    def __init__(self):
        self.market_service = kite_market_service if SERVICES_AVAILABLE else None
        self.free_service = free_market_service if SERVICES_AVAILABLE else None
        self.event_monitor = live_event_monitor if SERVICES_AVAILABLE else None
        self.web_search = WebSearchTool() if SERVICES_AVAILABLE else None
        self._cache: Dict[str, Any] = {}
        self._cache_timestamps: Dict[str, datetime] = {}
        self._cache_ttl_minutes = 10  # Cache sections for 10 minutes

    def _is_cache_valid(self, key: str) -> bool:
        """Check if cache entry is still valid."""
        if key not in self._cache_timestamps:
            return False
        elapsed = (datetime.now() - self._cache_timestamps[key]).total_seconds() / 60
        return elapsed < self._cache_ttl_minutes

    def _get_cache(self, key: str) -> Optional[Any]:
        """Get cached value if valid."""
        if self._is_cache_valid(key):
            return self._cache.get(key)
        return None

    def _set_cache(self, key: str, value: Any):
        """Set cache value with timestamp."""
        self._cache[key] = value
        self._cache_timestamps[key] = datetime.now()

    async def clear_cache(self):
        """Clear all cached data."""
        self._cache.clear()
        self._cache_timestamps.clear()
        logger.info("Brief cache cleared")

    def _get_market_status(self) -> str:
        """Determine current market status."""
        now = datetime.now()
        hour = now.hour
        minute = now.minute
        weekday = now.weekday()

        if weekday >= 5:  # Weekend
            return "Closed (Weekend)"
        elif hour < 9 or (hour == 9 and minute < 15):
            return "Pre-Market"
        elif hour >= 15 and minute >= 30:
            return "Closed"
        else:
            return "Open"

    async def _get_india_today_section(self) -> Dict[str, Any]:
        """
        India Today — India-focused headlines (Nifty, Sensex, RBI, FII/DII) from RSS.
        Ensures brief leads with what matters to Indian investors.
        """
        cache_key = "india_today_section"
        cached = self._get_cache(cache_key)
        if cached:
            return cached
        try:
            from services.morning_brief_service import morning_brief_service
            section = morning_brief_service.get_india_today_section()
            if section and "error" not in section:
                self._set_cache(cache_key, section)
            return section
        except Exception as e:
            logger.debug(f"India Today section: {e}")
            return {"section": "india_today", "data": {"summary": ""}, "last_updated": datetime.now().isoformat()}

    async def _get_fii_dii_section(self) -> Dict[str, Any]:
        """
        FII/DII Section — Moneycontrol (via morning_brief_service) with retry;
        fallback to web search. Always returns a section with non-empty summary.
        Pipeline logging: backend_fii_dii -> parser -> section_build.
        """
        cache_key = "fii_dii_section"
        cached = self._get_cache(cache_key)
        if cached:
            # Only use cache if we have real data (Cr in summary); otherwise retry
            summary = (cached.get("data") or {}).get("summary") or ""
            if "Cr" in summary and len(summary) > 25:
                return cached
            logger.info("[fii_dii_pipeline] backend_cache_skip no_cr_data retrying")

        section: Dict[str, Any] = {
            "section": "fii_dii",
            "data": {"summary": "", "source": "", "error_reason": None},
            "interpretation_guide": "",
            "last_updated": datetime.now().isoformat(),
        }

        try:
            from services.morning_brief_service import morning_brief_service

            for attempt in range(1, 3):
                logger.info(f"[fii_dii_pipeline] backend_fii_dii attempt={attempt}", extra={"stage": "backend_fetch"})
                mbs_data = morning_brief_service.get_fii_dii_data()
                if not mbs_data:
                    if attempt < 2:
                        await asyncio.sleep(0.5 * attempt)
                    continue
                if mbs_data.get("error"):
                    logger.warning(f"[fii_dii_pipeline] backend_fii_dii error={mbs_data.get('error')} attempt={attempt}")
                    if attempt < 2:
                        await asyncio.sleep(0.5 * attempt)
                    continue

                data_in = mbs_data.get("data") or {}
                summary = (data_in.get("summary") or "").strip()
                if len(summary) < 10:
                    if attempt < 2:
                        await asyncio.sleep(0.5 * attempt)
                    continue

                section["data"] = {
                    "summary": summary[:600],
                    "headlines": data_in.get("headlines", []),
                    "source": data_in.get("source", "morning_brief_service"),
                    "note": "Provisional numbers from NSE/Moneycontrol. Check NSE for official data.",
                }
                if data_in.get("error_reason"):
                    section["data"]["error_reason"] = data_in.get("error_reason")
                section["interpretation_guide"] = mbs_data.get("interpretation_guide", "")
                section["last_updated"] = datetime.now().isoformat()

                if "Cr" in summary:
                    self._set_cache(cache_key, section)
                    logger.info("[fii_dii_pipeline] section_build_ok has_cr_data", extra={"stage": "section_build"})
                return section
        except Exception as e:
            logger.exception(f"[fii_dii_pipeline] backend_fii_dii exception: {e}", extra={"stage": "backend_error"})

        # Fallback: web search
        try:
            if self.web_search:
                results = await asyncio.to_thread(
                    self.web_search._run,
                    "FII DII data NSE India today provisional",
                    "news"
                )
                results_data = json.loads(results)
                summary_parts = []
                if results_data.get("results"):
                    snippet = results_data["results"][0].get("snippet", "")
                    summary_parts.append(self._clean_web_text(snippet[:300]))
                summary = " ".join(summary_parts) if summary_parts else "FII/DII data: check moneycontrol.com for latest flows."
            else:
                summary = "FII/DII data: check moneycontrol.com/stocks/marketstats/fii_dii_activity"
            section["data"] = {"summary": summary, "source": "web_search", "note": "Fallback from web search."}
            section["last_updated"] = datetime.now().isoformat()
            self._set_cache(cache_key, section)
            return section
        except Exception as e:
            logger.error(f"[fii_dii_pipeline] fallback_web_error: {e}")
            section["data"] = {
                "summary": "Institutional flow data is temporarily unavailable. NSE/Moneycontrol publish provisional FII/DII after market close. Try refreshing or check NSE later.",
                "source": "error",
                "error_reason": str(e),
            }
            section["interpretation_guide"] = "FII/DII data is published after market hours. Retry or check NSE/Moneycontrol."
            section["last_updated"] = datetime.now().isoformat()
            return section

    async def _get_global_cues_section(self) -> Dict[str, Any]:
        """
        Global Cues Section — India-first: GIFT Nifty + yfinance (no web search when possible).
        Uses morning_brief_service (Moneycontrol GIFT + yfinance) for consistency and India relevance.
        """
        cache_key = "global_cues_section"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            from services.morning_brief_service import morning_brief_service
            structured = morning_brief_service.get_global_cues()
            data = structured.get("data", {})
            markets = data.get("markets", {})
            global_markets_str = data.get("global_markets", "")
            gift_nifty_str = data.get("gift_nifty", "")

            # If we have structured data (GIFT + indices), use it — no web search
            if markets or global_markets_str or gift_nifty_str:
                section = {
                    "section": "global_cues",
                    "data": {
                        "global_markets": global_markets_str or "Market data loading...",
                        "gift_nifty": gift_nifty_str,
                        "note": "GIFT Nifty indicates India opening direction. Data from Moneycontrol + yfinance.",
                    },
                    "interpretation_guide": structured.get(
                        "interpretation_guide",
                        "GIFT Nifty sets opening tone. US/Asia close affects IT and risk appetite. Crude and USD/INR matter for India.",
                    ),
                    "last_updated": datetime.now().isoformat()
                }
                if markets:
                    section["data"]["markets"] = markets
                self._set_cache(cache_key, section)
                return section

            # Fallback: web search only when structured data is empty
            cues = []
            if self.web_search:
                gift_results = await asyncio.to_thread(
                    self.web_search._run,
                    "GIFT Nifty SGX Nifty today live India",
                    "live_data"
                )
                gift_data = json.loads(gift_results)
                if gift_data.get("results"):
                    cues.append(f"GIFT Nifty: {gift_data['results'][0].get('snippet', '')[:200]}")
                us_futures_results = await asyncio.to_thread(
                    self.web_search._run,
                    "US futures Dow Nasdaq S&P 500 today pre-market",
                    "live_data"
                )
                us_data = json.loads(us_futures_results)
                if us_data.get("results"):
                    cues.append(f"US: {us_data['results'][0].get('snippet', '')[:200]}")

            global_summary = " | ".join(cues) if cues else "Global market data unavailable."
            section = {
                "section": "global_cues",
                "data": {
                    "global_markets": global_summary,
                    "note": "Check GIFT Nifty for India opening indication"
                },
                "interpretation_guide": "GIFT Nifty sets opening tone. US/global cues affect IT and sentiment.",
                "last_updated": datetime.now().isoformat()
            }
            self._set_cache(cache_key, section)
            return section

        except Exception as e:
            logger.error(f"Global cues section error: {e}")
            return {
                "section": "global_cues",
                "data": {"error": "Could not fetch global cues"},
                "interpretation_guide": "Check Moneycontrol/Bloomberg for global market status",
                "last_updated": datetime.now().isoformat()
            }

    async def _get_sector_rotation_section(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Sector Rotation — 9 NSE sector indices via yfinance.
        Bank, IT, Pharma, Auto, Metal, FMCG, Realty, Energy, Infra.
        Falls back to market service if yfinance unavailable.
        """
        cache_key = f"sector_rotation_{user_id or 'public'}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            # Primary: morning_brief_service (yfinance sector indices)
            from services.morning_brief_service import morning_brief_service
            mbs_data = morning_brief_service.get_sector_rotation()
            if mbs_data and "error" not in mbs_data and mbs_data.get("data", {}).get("top_sectors"):
                section = {
                    "section": "sector_rotation",
                    "data": {
                        "top_sectors": mbs_data["data"]["top_sectors"],
                        "bottom_sectors": mbs_data["data"].get("bottom_sectors", []),
                        "all_sectors": mbs_data["data"].get("all_sectors", []),
                        "source": mbs_data["data"].get("source", "yfinance"),
                    },
                    "last_updated": datetime.now().isoformat()
                }
                self._set_cache(cache_key, section)
                return section
        except Exception as e:
            logger.debug(f"Sector rotation from morning_brief_service: {e}")

        # Fallback: market service (Dhan)
        try:
            sectors = []
            if self.market_service:
                sectors = self.market_service.get_all_sector_performance()

            if sectors and len(sectors) > 1:
                top_sectors = sectors[:3]
                bottom_sectors = sectors[-3:]
                section = {
                    "section": "sector_rotation",
                    "data": {
                        "top_sectors": [
                            {"name": s.get("sector", s.get("name", "N/A")),
                             "change_percent": round(s.get("change_percent", 0), 2)}
                            for s in top_sectors
                        ],
                        "bottom_sectors": [
                            {"name": s.get("sector", s.get("name", "N/A")),
                             "change_percent": round(s.get("change_percent", 0), 2)}
                            for s in bottom_sectors
                        ],
                        "source": "market_data",
                    },
                    "last_updated": datetime.now().isoformat()
                }
                self._set_cache(cache_key, section)
                return section
        except Exception as e:
            logger.debug(f"Sector rotation from market_service: {e}")

        return {
            "section": "sector_rotation",
            "data": {"message": "Sector data temporarily unavailable"},
            "last_updated": datetime.now().isoformat()
        }

    async def _get_key_levels_section(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Key Levels Section
        NIFTY and BANKNIFTY support/resistance with pivot points
        """
        cache_key = f"key_levels_{user_id or 'public'}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            levels = {}

            if self.market_service:
                nifty = self.market_service.get_index_status("NIFTY50")
                banknifty = self.market_service.get_index_status("BANKNIFTY")
                if nifty.get("warning") or banknifty.get("warning"):
                    nifty = banknifty = None
            if (not self.market_service or nifty is None or banknifty is None) and self.free_service:
                # Fallback to Yahoo Finance
                index_data = self.free_service.get_index_data()
                nifty_data = next((idx for idx in index_data.get("indices", []) if "NIFTY" in idx["name"].upper()), None)
                banknifty_data = next((idx for idx in index_data.get("indices", []) if "BANK" in idx["name"].upper()), None)

                nifty = {
                    "current": nifty_data["value"] if nifty_data else 0,
                    "change_percent": nifty_data["change_percent"] if nifty_data else 0,
                    "open": nifty_data.get("open", nifty_data["value"]) if nifty_data else 0,
                    "high": nifty_data.get("high", nifty_data["value"]) if nifty_data else 0,
                    "low": nifty_data.get("low", nifty_data["value"]) if nifty_data else 0,
                    "close": nifty_data.get("close", nifty_data["value"]) if nifty_data else 0,
                }

                banknifty = {
                    "current": banknifty_data["value"] if banknifty_data else 0,
                    "change_percent": banknifty_data["change_percent"] if banknifty_data else 0,
                    "open": banknifty_data.get("open", banknifty_data["value"]) if banknifty_data else 0,
                    "high": banknifty_data.get("high", banknifty_data["value"]) if banknifty_data else 0,
                    "low": banknifty_data.get("low", banknifty_data["value"]) if banknifty_data else 0,
                    "close": banknifty_data.get("close", banknifty_data["value"]) if banknifty_data else 0,
                }
            else:
                nifty = {}
                banknifty = {}

            # Calculate pivot points (Standard Pivot = (H + L + C) / 3)
            def calculate_pivots(data: Dict[str, Any]) -> Dict[str, float]:
                high = data.get("high", data.get("current", 0))
                low = data.get("low", data.get("current", 0))
                close = data.get("close", data.get("current", 0))

                if high == 0 and low == 0 and close == 0:
                    return {}

                pivot = (high + low + close) / 3
                r1 = 2 * pivot - low
                r2 = pivot + (high - low)
                s1 = 2 * pivot - high
                s2 = pivot - (high - low)

                return {
                    "pivot": round(pivot, 2),
                    "resistance_1": round(r1, 2),
                    "resistance_2": round(r2, 2),
                    "support_1": round(s1, 2),
                    "support_2": round(s2, 2),
                }

            if nifty:
                nifty_pivots = calculate_pivots(nifty)
                levels["NIFTY"] = {
                    "current": round(nifty.get("current", 0), 2),
                    "change_percent": round(nifty.get("change_percent", 0), 2),
                    **nifty_pivots
                }

            if banknifty:
                bn_pivots = calculate_pivots(banknifty)
                levels["BANKNIFTY"] = {
                    "current": round(banknifty.get("current", 0), 2),
                    "change_percent": round(banknifty.get("change_percent", 0), 2),
                    **bn_pivots
                }

            # Add regime context from historical_db when available
            if levels and HIST_DB_AVAILABLE and historical_db:
                try:
                    snap = historical_db.get_current_snapshot("nifty")
                    if isinstance(snap, dict) and "error" not in snap:
                        levels["regime_context"] = {
                            "regime": snap.get("regime", "unknown"),
                            "drawdown_from_ath": snap.get("drawdown_from_ath", "N/A"),
                            "above_200dma": snap.get("above_200dma"),
                        }
                except Exception as e:
                    logger.debug(f"Regime context for key_levels: {e}")

            if levels:
                section = {
                    "section": "key_levels",
                    "data": levels,
                    "interpretation_guide": "🎯 Watch pivot points. Above pivot = bullish, below = bearish. R1/R2 = resistance, S1/S2 = support. Use for intraday entries/exits.",
                    "last_updated": datetime.now().isoformat()
                }
            else:
                section = {
                    "section": "key_levels",
                    "data": {"error": "Market data unavailable"},
                    "interpretation_guide": "Key levels help identify support/resistance zones",
                    "last_updated": datetime.now().isoformat()
                }

            self._set_cache(cache_key, section)
            return section

        except Exception as e:
            logger.error(f"Key levels section error: {e}")
            return {
                "section": "key_levels",
                "data": {"error": "Could not calculate key levels"},
                "interpretation_guide": "Key levels from market data when available",
                "last_updated": datetime.now().isoformat()
            }

    async def _get_sentiment_section(self) -> Dict[str, Any]:
        """
        Sentiment Section — India VIX from yfinance (^INDIAVIX).
        Structured numeric data, no web search.
        """
        cache_key = "sentiment_section"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            # Primary: morning_brief_service (yfinance ^INDIAVIX)
            from services.morning_brief_service import morning_brief_service
            mbs_data = morning_brief_service.get_market_sentiment()
            if mbs_data and "error" not in mbs_data:
                vix_data = mbs_data.get("data", {}).get("india_vix", {})
                summary = mbs_data.get("data", {}).get("summary", "")

                section = {
                    "section": "sentiment",
                    "data": {
                        "india_vix": vix_data,
                        "summary": summary,
                        "source": "yfinance",
                    },
                    "interpretation_guide": mbs_data.get("interpretation_guide", ""),
                    "last_updated": datetime.now().isoformat()
                }
                self._set_cache(cache_key, section)
                return section
        except Exception as e:
            logger.debug(f"Sentiment from morning_brief_service: {e}")

        # Fallback: empty rather than garbled web search
        return {
            "section": "sentiment",
            "data": {"summary": "India VIX data loading...", "source": "unavailable"},
            "last_updated": datetime.now().isoformat()
        }

    async def _get_calendar_section(self) -> Dict[str, Any]:
        """
        Calendar Section — RSS feeds for RBI, GDP, earnings, IPOs.
        No web search.
        """
        cache_key = "calendar_section"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            # Primary: morning_brief_service (RSS feeds)
            from services.morning_brief_service import morning_brief_service
            mbs_data = morning_brief_service.get_economic_calendar()
            if mbs_data and "error" not in mbs_data:
                section = {
                    "section": "calendar",
                    "data": {
                        "summary": mbs_data.get("data", {}).get("summary", ""),
                        "headlines": mbs_data.get("data", {}).get("headlines", []),
                        "source": "rss_feeds",
                    },
                    "last_updated": datetime.now().isoformat()
                }
                self._set_cache(cache_key, section)
                return section
        except Exception as e:
            logger.debug(f"Calendar from morning_brief_service: {e}")

        # Fallback: clean message
        return {
            "section": "calendar",
            "data": {
                "summary": "Check RBI calendar at rbi.org.in and NSE corporate actions at nseindia.com",
                "source": "static",
            },
            "last_updated": datetime.now().isoformat()
        }

    @staticmethod
    def _clean_web_text(text: str) -> str:
        """Strip garbled/encoded web search output. Keep only readable content."""
        if not text or not isinstance(text, str):
            return ""
        import re
        cleaned = re.sub(r'[A-Za-z0-9+/=]{40,}', '', text)
        cleaned = re.sub(r'https?://\S+', '', cleaned)
        cleaned = re.sub(r'Article image for:[^\n]*', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'\s{2,}', ' ', cleaned)
        cleaned = re.sub(r'\n{2,}', '\n', cleaned)
        return cleaned.strip()

    @staticmethod
    def _extract_number(text: str, keyword: str) -> Optional[float]:
        """Try to extract a numeric value near a keyword from text."""
        import re
        if not text:
            return None
        patterns = [
            rf'{keyword}[:\s]*[₹Rs.]*\s*([\d,]+\.?\d*)',
            rf'{keyword}[:\s]*([-+]?\d+\.?\d*)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1).replace(',', ''))
                except ValueError:
                    continue
        return None

    def _derive_market_bias(self, sections: Dict[str, Any]) -> Dict[str, str]:
        """
        Derive market bias with EXPLAINED reasoning from Indian market signals.
        Every signal is India-specific.
        """
        signals = {"bullish": 0, "bearish": 0}
        bull_reasons = []
        bear_reasons = []

        # Signal 1: Nifty vs pivot
        kl = sections.get("key_levels", {}).get("data", {})
        nifty = kl.get("NIFTY") or {}
        if nifty.get("current") and nifty.get("pivot"):
            cur, pivot = nifty["current"], nifty["pivot"]
            if cur > pivot:
                signals["bullish"] += 1
                bull_reasons.append(f"Nifty above pivot {pivot:,.0f}")
            else:
                signals["bearish"] += 1
                bear_reasons.append(f"Nifty below pivot {pivot:,.0f}")

        # Signal 2: Global cue direction (mapped to India impact)
        global_data = sections.get("global_cues", {}).get("data", {})
        markets = global_data.get("markets", {})
        if markets:
            sp = markets.get("S&P 500", {}).get("change_pct", 0)
            nasdaq = markets.get("NASDAQ", {}).get("change_pct", 0)
            us_avg = (sp + nasdaq) / 2 if sp and nasdaq else 0
            if us_avg > 0.3:
                signals["bullish"] += 1
                bull_reasons.append(f"US positive (S&P {sp:+.1f}%)")
            elif us_avg < -0.3:
                signals["bearish"] += 1
                bear_reasons.append(f"US weak (S&P {sp:+.1f}%)")

            # Crude oil — India-specific (negative for India when rising)
            crude = markets.get("Crude Oil", {})
            crude_chg = crude.get("change_pct", 0)
            if crude_chg > 1.0:
                signals["bearish"] += 1
                bear_reasons.append(f"crude oil up {crude_chg:+.1f}% — import bill pressure")
            elif crude_chg < -1.0:
                signals["bullish"] += 1
                bull_reasons.append(f"crude oil down {crude_chg:+.1f}% — fiscal relief")

            # USD/INR — rupee weakness = FII pressure
            usd_inr = markets.get("USD/INR", {})
            usd_chg = usd_inr.get("change_pct", 0)
            if usd_chg > 0.2:
                signals["bearish"] += 1
                bear_reasons.append("rupee weakening — FII outflow risk")
            elif usd_chg < -0.2:
                signals["bullish"] += 1
                bull_reasons.append("rupee strengthening — FII-supportive")

        # Signal 3: FII/DII flows
        fii_dii_summary = sections.get("fii_dii", {}).get("data", {}).get("summary", "")
        fii_clean = self._clean_web_text(fii_dii_summary).lower()
        fii_part = fii_clean.split("|")[0] if "|" in fii_clean else fii_clean
        if "fii" in fii_part and "bought" in fii_part:
            signals["bullish"] += 2  # Stronger weighting for flows
            bull_reasons.append("FII net buyers")
        elif "fii" in fii_part and "sold" in fii_part:
            signals["bearish"] += 2  # Stronger weighting for flows
            bear_reasons.append("FII net sellers")

        # Signal 4: India VIX
        import re
        sent_summary = sections.get("sentiment", {}).get("data", {}).get("summary", "")
        vix_match = re.search(r'VIX[:\s]*(\d+\.?\d*)', sent_summary)
        if vix_match:
            vix_val = float(vix_match.group(1))
            if vix_val < 13:
                signals["bullish"] += 1
                bull_reasons.append(f"India VIX low at {vix_val:.0f} — complacency zone")
            elif vix_val > 18:
                signals["bearish"] += 1
                bear_reasons.append(f"India VIX elevated at {vix_val:.0f}")

        # Signal 5: Regime
        regime = kl.get("regime_context", {})
        regime_name = regime.get("regime", "").lower()
        if regime_name in ["correction", "bear"]:
            signals["bearish"] += 1
            bear_reasons.append(f"{regime_name} regime")
        elif regime_name in ["bull", "rally"]:
            signals["bullish"] += 1
            bull_reasons.append(f"{regime_name} regime")

        # Direction
        bull, bear = signals["bullish"], signals["bearish"]
        if bull > bear + 1:
            direction = "Bullish"
        elif bear > bull + 1:
            direction = "Bearish"
        elif bull > bear:
            direction = "Mildly Bullish"
        elif bear > bull:
            direction = "Mildly Bearish"
        else:
            direction = "Neutral"

        # EXPLAINED reasoning
        if direction == "Neutral":
            if bull_reasons and bear_reasons:
                reasoning = f"Positive: {', '.join(bull_reasons[:2])}. Offsetting: {', '.join(bear_reasons[:2])}. Nifty likely range-bound until one side breaks."
            elif bull_reasons:
                reasoning = f"Mild positives ({', '.join(bull_reasons[:2])}) but conviction lacking. Watch 9:15 opening for direction."
            elif bear_reasons:
                reasoning = f"Mild negatives ({', '.join(bear_reasons[:2])}) but bears lack follow-through. Choppy day expected."
            else:
                reasoning = "No strong signals. Nifty likely to trade in a tight range, driven by intraday option flows."
        elif "Bullish" in direction:
            reasoning = f"{', '.join(bull_reasons[:3]).capitalize()}."
            if bear_reasons:
                reasoning += f" Caveat: {bear_reasons[0]}."
        else:
            reasoning = f"{', '.join(bear_reasons[:3]).capitalize()}."
            if bull_reasons:
                reasoning += f" Support: {bull_reasons[0]}."

        return {"direction": direction, "reasoning": reasoning}

    def _build_market_story(self, sections: Dict[str, Any], market_bias: Dict[str, str]) -> str:
        """
        Build the HERO narrative — deeply India-focused.
        WHAT happened → WHY it matters for Indian markets → WHAT TO WATCH at 9:15.
        """
        story_parts = []

        # ── 1. Domestic Institutional Action (lead with flows when available) ──
        fii_dii_summary = sections.get("fii_dii", {}).get("data", {}).get("summary", "")
        if fii_dii_summary and "Cr" in fii_dii_summary:
            fii_action = fii_dii_summary.split("(")[0].strip()
            story_parts.append(f"Institutional Action: {fii_action}.")

        # ── 2. GIFT Nifty / Opening Tone ──
        global_data = sections.get("global_cues", {}).get("data", {})
        gift_nifty_str = global_data.get("gift_nifty", "")
        if "GIFT Nifty at" in gift_nifty_str:
            story_parts.append(f"{gift_nifty_str} indicates the opening sentiment.")

        # ── 3. US / Global Context ──
        markets = global_data.get("markets", {})
        if markets:
            sp = markets.get("S&P 500", {})
            nasdaq = markets.get("NASDAQ", {})
            sp_chg = sp.get("change_pct", 0)
            nq_chg = nasdaq.get("change_pct", 0)
            if sp_chg and nq_chg:
                if sp_chg > 0.3 and nq_chg > 0.3:
                    story_parts.append(
                        f"Overnight US firm (S&P {sp_chg:+.1f}%) — supportive of Indian IT and risk appetite."
                    )
                elif sp_chg < -0.3 and nq_chg < -0.3:
                    story_parts.append(
                        f"Overnight US weak (S&P {sp_chg:+.1f}%) — expect drag on IT and broader sentiment."
                    )

            # India-critical macro: Crude + USD/INR
            crude = markets.get("Crude Oil", {})
            usd_inr = markets.get("USD/INR", {})
            crude_chg = crude.get("change_pct", 0)
            usd_chg = usd_inr.get("change_pct", 0)
            crude_price = crude.get("price", 0)
            usd_price = usd_inr.get("price", 0)

            macro_notes = []
            if abs(crude_chg) > 0.5:
                if crude_chg > 0:
                    macro_notes.append(f"Crude at ${crude_price:.0f} ({crude_chg:+.1f}%) — headwind for OMCs")
                else:
                    macro_notes.append(f"Crude at ${crude_price:.0f} ({crude_chg:+.1f}%) — tailwind for India's import bill")
            if abs(usd_chg) > 0.1:
                if usd_chg > 0:
                    macro_notes.append(f"₹ at {usd_price:.1f} ({usd_chg:+.1f}%) — weakening adds FII outflow pressure")
                else:
                    macro_notes.append(f"₹ at {usd_price:.1f} ({usd_chg:+.1f}%) — strengthening supports FII flows")
            if macro_notes:
                story_parts.append(". ".join(macro_notes) + ".")

        # ── Domestic anchor: Nifty ──
        kl = sections.get("key_levels", {}).get("data", {})
        nifty = kl.get("NIFTY") or {}
        if nifty.get("current") and nifty.get("pivot"):
            cur = nifty["current"]
            chg = nifty.get("change_percent", 0)
            pivot = nifty["pivot"]
            r1 = nifty.get("resistance_1")
            s1 = nifty.get("support_1")
            if cur >= pivot and r1:
                story_parts.append(
                    f"Nifty at {cur:,.0f} ({chg:+.1f}%) — above pivot {pivot:,.0f}. "
                    f"Watch {r1:,.0f} as immediate resistance. Sustain above = momentum trade."
                )
            elif cur < pivot and s1:
                story_parts.append(
                    f"Nifty at {cur:,.0f} ({chg:+.1f}%) — below pivot {pivot:,.0f}. "
                    f"{s1:,.0f} is the line in the sand. Break below and stops trigger."
                )

        # If still empty, create a bias-driven fallback
        if not story_parts:
            bias_dir = market_bias.get("direction", "Neutral").lower()
            story_parts.append(
                f"Bias is {bias_dir} heading into today. {market_bias.get('reasoning', 'Watch 9:15 opening price action for direction.')}"
            )

        return " ".join(story_parts[:4])

    def _derive_key_drivers(self, sections: Dict[str, Any]) -> List[str]:
        """
        Key drivers — India-first order, each interpreted for Indian market impact.
        Order: GIFT Nifty → FII/DII → US → Crude → USD/INR → Sectors.
        """
        drivers = []

        global_data = sections.get("global_cues", {}).get("data", {})
        markets = global_data.get("markets", {})

        # 0. GIFT Nifty first (India opening signal)
        gift_str = global_data.get("gift_nifty", "")
        if gift_str and "GIFT Nifty at" in gift_str:
            drivers.append(f"Opening signal: {gift_str.strip()} — sets tone for Nifty at 9:15.")

        # 0b. FII/DII (India institutional flow)
        fii_summary = sections.get("fii_dii", {}).get("data", {}).get("summary", "")
        if fii_summary and "Cr" in fii_summary:
            fii_line = fii_summary.split("(")[0].strip()[:80]
            drivers.append(f"Institutional flows: {fii_line}.")

        if markets:
            # 1. US impact on India
            sp = markets.get("S&P 500", {})
            nasdaq = markets.get("NASDAQ", {})
            sp_chg = sp.get("change_pct", 0)
            nq_chg = nasdaq.get("change_pct", 0)
            if abs(sp_chg) > 0.2 or abs(nq_chg) > 0.2:
                if sp_chg > 0:
                    impact = "positive for Nifty IT (TCS, Infosys, HCL Tech) and risk appetite"
                else:
                    impact = "expect drag on IT exports and broader sentiment"
                drivers.append(f"US: S&P {sp_chg:+.1f}%, Nasdaq {nq_chg:+.1f}% — {impact}.")

            # 2. Crude → India's biggest macro variable
            crude = markets.get("Crude Oil", {})
            crude_chg = crude.get("change_pct", 0)
            crude_price = crude.get("price", 0)
            if abs(crude_chg) > 0.3:
                if crude_chg > 0:
                    drivers.append(
                        f"Crude ${crude_price:.0f} ({crude_chg:+.1f}%) — negative for India. "
                        f"Watch BPCL, HPCL, IOC for margin pressure. Upstream ONGC may benefit."
                    )
                else:
                    drivers.append(
                        f"Crude ${crude_price:.0f} ({crude_chg:+.1f}%) — positive for India. "
                        f"Lower import bill supports OMCs and fiscal deficit narrative."
                    )

            # 3. USD/INR → FII flows
            usd_inr = markets.get("USD/INR", {})
            usd_chg = usd_inr.get("change_pct", 0)
            usd_price = usd_inr.get("price", 0)
            if abs(usd_chg) > 0.1:
                if usd_chg > 0:
                    drivers.append(f"₹ at {usd_price:.2f} ({usd_chg:+.1f}%) — weakening rupee increases FII selling risk. Watch for RBI intervention.")
                else:
                    drivers.append(f"₹ at {usd_price:.2f} ({usd_chg:+.1f}%) — stronger rupee supports FII inflows. Positive for market depth.")

            # 4. Gold — inflation hedge and jewellery demand
            gold = markets.get("Gold", {})
            gold_chg = gold.get("change_pct", 0)
            if abs(gold_chg) > 0.5:
                drivers.append(f"Gold {gold_chg:+.1f}% — {'risk-off demand rising' if gold_chg > 0 else 'risk appetite improving'}. Watch Titan, Kalyan Jewellers.")

        # 5. Sector rotation
        sector_data = sections.get("sector_rotation", {}).get("data", {})
        top = sector_data.get("top_sectors", [])
        bottom = sector_data.get("bottom_sectors", [])
        if top and bottom:
            top_name = top[0].get("name", "")
            top_chg = top[0].get("change_percent", 0)
            bot_name = bottom[-1].get("name", "")
            bot_chg = bottom[-1].get("change_percent", 0)
            if top_name and bot_name:
                drivers.append(f"Sector rotation: {top_name} ({top_chg:+.1f}%) leading, {bot_name} ({bot_chg:+.1f}%) lagging — institutional preference shift.")

        return drivers[:5] if drivers else ["No strong macro triggers. Nifty likely range-bound, driven by intraday F&O flows."]

    def _derive_risk_factors(self, sections: Dict[str, Any]) -> List[str]:
        """India-specific risk factors."""
        risks = []
        import re

        # VIX risk
        sent_summary = sections.get("sentiment", {}).get("data", {}).get("summary", "")
        vix_match = re.search(r'VIX[:\s]*(\d+\.?\d*)', sent_summary)
        if vix_match:
            vix_val = float(vix_match.group(1))
            if vix_val > 18:
                risks.append(f"India VIX at {vix_val:.0f} — elevated. F&O premiums will be high. Tighten stops, reduce naked positions.")
            elif vix_val > 14:
                risks.append(f"India VIX at {vix_val:.0f} — moderate. A spike above 18 would signal rising fear. Watch for sudden expansion.")

        # FII selling → India's biggest near-term risk
        fii_clean = self._clean_web_text(
            sections.get("fii_dii", {}).get("data", {}).get("summary", "")
        ).lower()
        if any(w in fii_clean for w in ["sold", "sell", "outflow"]):
            risks.append("FII selling continues — domestic DII may support but can't sustain against persistent FII supply at higher levels.")

        # Nifty near support breakdown
        kl = sections.get("key_levels", {}).get("data", {})
        nifty = kl.get("NIFTY") or {}
        if nifty.get("current") and nifty.get("support_2"):
            s2 = nifty["support_2"]
            cur = nifty["current"]
            if cur > 0:
                dist = abs((cur - s2) / cur * 100)
                if dist < 1.5:
                    risks.append(f"Nifty just {dist:.1f}% above S2 ({s2:,.0f}). F&O stops clustered here — break triggers panic selling.")

        # Crude oil risk for India
        global_data = sections.get("global_cues", {}).get("data", {})
        markets = global_data.get("markets", {})
        crude = markets.get("Crude Oil", {})
        if crude.get("price", 0) > 80:
            risks.append(f"Crude at ${crude['price']:.0f} — above India's comfort zone. Fiscal deficit and subsidy burden risks rising.")

        # Regime
        regime = kl.get("regime_context", {})
        if regime.get("regime", "").lower() in ["correction", "bear"]:
            risks.append(f"Market in {regime['regime']} regime — rallies face supply from trapped longs. Favour hedged positions.")

        # Calendar
        cal_clean = self._clean_web_text(
            sections.get("calendar", {}).get("data", {}).get("summary", "")
        )
        if any(w in cal_clean for w in ["RBI", "GDP", "policy", "rate decision", "monetary"]):
            risks.append("RBI/macro event on calendar — expect volatility around announcement. Reduce pre-event directional bets.")

        return risks[:3] if risks else ["No elevated risk signals. Standard position sizing applies."]

    def _derive_tactical_plan(self, sections: Dict[str, Any]) -> List[str]:
        """Actionable tactical plan for Indian traders — Nifty/Bank Nifty F&O focused."""
        tactics = []

        kl = sections.get("key_levels", {}).get("data", {})
        nifty = kl.get("NIFTY") or {}
        if nifty.get("current") and nifty.get("pivot"):
            cur = nifty["current"]
            pivot = nifty["pivot"]
            r1 = nifty.get("resistance_1", 0)
            s1 = nifty.get("support_1", 0)
            if cur >= pivot and r1:
                tactics.append(f"Nifty above pivot ({pivot:,.0f}). Buy-on-dips above pivot → target {r1:,.0f}. Stoploss below pivot. Exit longs below {pivot:,.0f}.")
            elif cur < pivot and s1:
                tactics.append(f"Nifty below pivot ({pivot:,.0f}). Watch {s1:,.0f} for bounce. Below S1 = sell-on-rise mode. Favour PE spreads.")

        banknifty = kl.get("BANKNIFTY") or {}
        if banknifty.get("current") and banknifty.get("pivot"):
            bn_cur = banknifty["current"]
            bn_pivot = banknifty["pivot"]
            if bn_cur >= bn_pivot:
                tactics.append(f"Bank Nifty above pivot ({bn_pivot:,.0f}). Private banks (HDFC, ICICI, Kotak) likely to lead. Buy banking dips above pivot.")
            else:
                tactics.append(f"Bank Nifty below pivot ({bn_pivot:,.0f}). Avoid fresh banking longs until reclaim. PSU banks may show relative weakness.")

        sector_data = sections.get("sector_rotation", {}).get("data", {})
        top = sector_data.get("top_sectors", [])
        if top and top[0].get("change_percent", 0) > 0.3:
            best = top[0]
            tactics.append(f"Sector play: {best['name']} leading ({best['change_percent']:+.1f}%). Ride momentum in sector leaders with trailing stops.")

        # Crude-based sectoral tactic
        global_data = sections.get("global_cues", {}).get("data", {})
        markets = global_data.get("markets", {})
        crude = markets.get("Crude Oil", {})
        crude_chg = crude.get("change_pct", 0)
        if abs(crude_chg) > 1.0:
            if crude_chg > 0:
                tactics.append("Crude rising — consider shorts in OMCs (BPCL, HPCL). ONGC, Oil India may outperform.")
            else:
                tactics.append("Crude falling — OMCs (BPCL, HPCL, IOC) get tailwind. Aviation (InterGlobe) benefits too.")

        return tactics[:4] if tactics else ["No clear setup. Wait for 9:30 AM price action before committing to direction."]

    async def generate_brief(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate India-focused narrative morning brief.
        Hero story → What matters → Key levels → Risks + Tactical → Context.
        """
        try:
            # Generate all sections concurrently (India Today first for narrative)
            india_today_task = asyncio.create_task(self._get_india_today_section())
            fii_dii_task = asyncio.create_task(self._get_fii_dii_section())
            global_cues_task = asyncio.create_task(self._get_global_cues_section())
            sector_task = asyncio.create_task(self._get_sector_rotation_section(user_id))
            key_levels_task = asyncio.create_task(self._get_key_levels_section(user_id))
            sentiment_task = asyncio.create_task(self._get_sentiment_section())
            calendar_task = asyncio.create_task(self._get_calendar_section())

            india_today = await india_today_task
            fii_dii = await fii_dii_task
            global_cues = await global_cues_task
            sector_rotation = await sector_task
            key_levels = await key_levels_task
            sentiment = await sentiment_task
            calendar = await calendar_task

            sections = {
                "india_today": india_today,
                "fii_dii": fii_dii,
                "global_cues": global_cues,
                "sector_rotation": sector_rotation,
                "key_levels": key_levels,
                "sentiment": sentiment,
                "calendar": calendar
            }

            # Clean all text fields of garbled web search output
            for key in sections:
                data = sections[key].get("data", {})
                if isinstance(data, dict):
                    for field in ["summary", "global_markets"]:
                        if field in data and isinstance(data[field], str):
                            data[field] = self._clean_web_text(data[field])

            # ── Intelligence layer ──
            market_bias = self._derive_market_bias(sections)
            market_story = self._build_market_story(sections, market_bias)
            key_drivers = self._derive_key_drivers(sections)
            risk_factors = self._derive_risk_factors(sections)
            tactical_plan = self._derive_tactical_plan(sections)

            market_status = self._get_market_status()
            now = datetime.now()
            date_str = now.strftime("%B %d, %Y")

            brief = {
                "title": f"Clarity Market Intelligence - {date_str}",
                "date": now.strftime("%Y-%m-%d"),
                "market_status": market_status,
                "sections": sections,
                # ── Narrative intelligence ──
                "market_bias": market_bias,
                "market_story": market_story,
                "key_drivers": key_drivers,
                "risk_factors": risk_factors,
                "tactical_plan": tactical_plan,
                # ── Legacy compat ──
                "executive_summary": market_story,
                "quick_take": market_story,
                "so_what_today": market_story[:200] if market_story else "",
                "one_thing_to_watch": risk_factors[0] if risk_factors else "",
                "disclaimer": "AI-generated market intelligence. Not investment advice. Verify from NSE, BSE, RBI.",
                "generated_at": now.isoformat(),
            }

            # Pipeline logging: which sections have data (helps debug empty FII/DII)
            fii_has_cr = "Cr" in (sections.get("fii_dii", {}).get("data", {}).get("summary") or "")
            logger.info(
                f"Brief generated for: {user_id or 'public'} | fii_dii_has_data={fii_has_cr}",
                extra={"stage": "brief_done", "fii_dii_has_cr": fii_has_cr}
            )
            return brief

        except Exception as e:
            logger.error(f"Brief generation failed: {e}", exc_info=True)
            return {
                "title": "Morning Brief Error",
                "date": datetime.now().strftime("%Y-%m-%d"),
                "market_status": "Unknown",
                "sections": {},
                "market_bias": {"direction": "Neutral", "reasoning": "Data unavailable — check connection."},
                "market_story": "Brief generation failed. Please refresh.",
                "executive_summary": "",
                "key_drivers": [],
                "risk_factors": [],
                "tactical_plan": [],
                "quick_take": "",
                "error": str(e),
                "generated_at": datetime.now().isoformat()
            }


# Global singleton
comprehensive_brief_service = ComprehensiveBriefService()

