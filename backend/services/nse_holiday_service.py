"""
NSE Holiday Service
===================
Fetches and caches NSE trading holidays.
Three-layer approach:
  Layer 1: NSE API (fetched live, 7-day cache)
  Layer 2: Honest uncertainty (calendar empty or fetch failed)

No hardcoded dates. Ever.
Cache: 7-day TTL (holidays don't change once published for the year).
"""

import logging
import json
import time
from typing import Optional
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

_HOLIDAY_CACHE: dict = {"holidays": None, "fetched_at": 0.0}
_HOLIDAY_CACHE_TTL = 7 * 24 * 3600  # 7 days in seconds


def _fetch_nse_holidays() -> Optional[dict]:
    """Fetch NSE holiday list from NSE API. Returns {YYYY-MM-DD: reason} or None."""
    try:
        import httpx
        url = "https://www.nseindia.com/api/holiday-master?type=trading"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.nseindia.com/",
        }
        resp = httpx.get(url, headers=headers, timeout=8.0, follow_redirects=True)
        resp.raise_for_status()
        data = resp.json()

        holidays = {}
        # NSE returns CM (Capital Markets) holidays in the response
        for item in data.get("CM", []):
            date_str = item.get("tradingDate", "")
            reason = item.get("description", "NSE Holiday")
            if date_str:
                # Normalize to YYYY-MM-DD (NSE uses DD-MMM-YYYY format e.g. "01-Apr-2026")
                try:
                    dt = datetime.strptime(date_str, "%d-%b-%Y")
                    holidays[dt.strftime("%Y-%m-%d")] = reason
                except ValueError:
                    # Try ISO format as fallback
                    try:
                        dt = datetime.strptime(date_str, "%Y-%m-%d")
                        holidays[dt.strftime("%Y-%m-%d")] = reason
                    except ValueError:
                        logger.debug(f"[NSEHoliday] Unrecognized date format: {date_str}")

        logger.info(f"[NSEHoliday] Fetched {len(holidays)} holidays from NSE API")
        return holidays if holidays else None

    except Exception as e:
        logger.warning(f"[NSEHoliday] NSE API fetch failed: {type(e).__name__}: {str(e)[:200]}")
        return None


def get_nse_holiday_calendar() -> dict:
    """
    Return holiday dict {YYYY-MM-DD: reason}, refreshed every 7 days.
    Returns empty dict if fetch fails and no cache exists.
    """
    now = time.time()
    cached = _HOLIDAY_CACHE["holidays"]
    fetched_at = _HOLIDAY_CACHE["fetched_at"]

    if cached is not None and now - fetched_at < _HOLIDAY_CACHE_TTL:
        return cached

    fetched = _fetch_nse_holidays()
    if fetched:
        _HOLIDAY_CACHE["holidays"] = fetched
        _HOLIDAY_CACHE["fetched_at"] = now
        return fetched

    # Fetch failed — return stale cache if available, else empty
    if cached is not None:
        logger.warning("[NSEHoliday] Fetch failed, using stale cached holidays")
        return cached

    return {}


def check_nse_holiday(date_str: str) -> dict:
    """
    Check if NSE is closed on a given YYYY-MM-DD date.

    Returns:
        {
            "is_holiday": bool,
            "reason": str,          # present when is_holiday=True
            "confidence": "high" | "unverified",
            "note": str,            # present when confidence="unverified"
        }
    """
    holidays = get_nse_holiday_calendar()

    if date_str in holidays:
        return {
            "is_holiday": True,
            "reason": holidays[date_str],
            "confidence": "high",
        }

    return {
        "is_holiday": False,
        "confidence": "unverified",
        "note": (
            "Clock says market hours. Holiday status unverified — "
            "NSE calendar may not have loaded. "
            "Check nseindia.com/trade/holiday for definitive status."
        ),
    }
