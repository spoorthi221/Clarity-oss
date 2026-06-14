"""
NSE Insider Trading Service
Fetches official SEBI-filed insider trading disclosures directly from NSE India.
This is the same source Trendlyne/Tickertape use — 100% accurate regulatory data.

NSE requires a browser-like session (cookies + headers) to access their API.
We first hit the main page to obtain cookies, then query the JSON endpoint.
"""

import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)


class NSEInsiderService:
    """
    Scrapes NSE India's corporate filings API for insider trading (PIT) data.
    Thread-safe with TTL-based caching.
    """

    BASE_URL = "https://www.nseindia.com"
    INSIDER_API = "/api/corporates-pit"

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-insider-trading",
        "Connection": "keep-alive",
    }

    def __init__(self, cache_ttl_seconds: int = 1800):
        self._cache: Dict[str, Any] = {}
        self._cache_ts: Dict[str, datetime] = {}
        self._ttl = cache_ttl_seconds
        self._lock = threading.Lock()
        self._session: Optional[requests.Session] = None
        self._session_ts: Optional[datetime] = None

    # ------------------------------------------------------------------
    # Session management — NSE requires cookies from the main page
    # ------------------------------------------------------------------
    def _get_session(self) -> requests.Session:
        """Get or create a session with valid NSE cookies."""
        now = datetime.now()

        # Reuse session if it's less than 5 minutes old
        if self._session and self._session_ts and (now - self._session_ts).total_seconds() < 300:
            return self._session

        session = requests.Session()
        session.headers.update(self.HEADERS)

        try:
            # Hit the main page to get cookies
            resp = session.get(self.BASE_URL, timeout=10)
            resp.raise_for_status()
            logger.info("NSE session established (cookies obtained)")
        except Exception as e:
            logger.warning(f"Failed to establish NSE session: {e}")
            # Still return session, it might work for some endpoints
            pass

        self._session = session
        self._session_ts = now
        return session

    # ------------------------------------------------------------------
    # Cache helpers
    # ------------------------------------------------------------------
    def _get_cached(self, key: str) -> Optional[Any]:
        with self._lock:
            if key in self._cache_ts and (datetime.now() - self._cache_ts[key]).total_seconds() < self._ttl:
                return self._cache[key]
        return None

    def _set_cached(self, key: str, val: Any):
        with self._lock:
            self._cache[key] = val
            self._cache_ts[key] = datetime.now()

    # ------------------------------------------------------------------
    # Core: Fetch insider trades from NSE
    # ------------------------------------------------------------------
    def get_insider_trades(self, symbol: str, months: int = 6) -> Dict[str, Any]:
        """
        Fetch insider trading disclosures for a given NSE symbol.

        Args:
            symbol: NSE symbol (e.g., "RELIANCE", "TCS", "ADANIENT")
            months: How many months of history to fetch (default: 6)

        Returns:
            Dict with trades list, count, and metadata.
        """
        symbol = symbol.upper().strip()
        key = f"nse_insider_{symbol}_{months}"
        cached = self._get_cached(key)
        if cached:
            return cached

        to_date = datetime.now()
        from_date = to_date - timedelta(days=months * 30)

        params = {
            "index": "equities",
            "symbol": symbol,
            "from_date": from_date.strftime("%d-%m-%Y"),
            "to_date": to_date.strftime("%d-%m-%Y"),
        }

        try:
            session = self._get_session()
            resp = session.get(
                f"{self.BASE_URL}{self.INSIDER_API}",
                params=params,
                timeout=15,
            )
            resp.raise_for_status()
            raw = resp.json()

            trades: List[Dict] = []
            data_list = raw if isinstance(raw, list) else raw.get("data", [])

            for entry in data_list:
                # Parse the trade type
                acq_mode = str(entry.get("acqMode", "")).strip()
                tx_type = str(entry.get("tdpTransactionType", entry.get("transactionType", ""))).strip()

                # Determine buy/sell
                is_buy = "buy" in tx_type.lower() or "acquisition" in tx_type.lower() or "purchase" in acq_mode.lower()
                is_sell = "sell" in tx_type.lower() or "disposal" in tx_type.lower() or "sale" in acq_mode.lower()

                # Parse shares
                shares_acquired = self._parse_number(entry.get("secAcq", entry.get("securitiesAcquired", 0)))
                shares_disposed = self._parse_number(entry.get("secDisposal", entry.get("securitiesDisposed", 0)))
                shares = shares_acquired if shares_acquired > 0 else shares_disposed

                # Parse value
                value_acquired = self._parse_number(entry.get("secValAcq", entry.get("valueOfSecuritiesAcquired", 0)))
                value_disposed = self._parse_number(entry.get("secValDisposal", entry.get("valueOfSecuritiesDisposed", 0)))
                value = value_acquired if value_acquired > 0 else value_disposed

                trade = {
                    "insider_name": str(entry.get("acqName", entry.get("acquirerDisposerName", "Unknown"))).strip(),
                    "category": str(entry.get("personCategory", entry.get("categoryOfPerson", ""))).strip(),
                    "company": str(entry.get("company", symbol)).strip(),
                    "symbol": symbol,
                    "transaction_type": "BUY" if is_buy else ("SELL" if is_sell else tx_type),
                    "shares": int(shares),
                    "value": round(float(value), 2),
                    "acquisition_mode": acq_mode,
                    "shares_before": self._parse_number(entry.get("befAcqSharesNo", entry.get("securitiesHeldPrior", 0))),
                    "shares_after": self._parse_number(entry.get("afterAcqSharesNo", entry.get("securitiesHeldPost", 0))),
                    "shares_before_pct": self._parse_float(entry.get("befAcqSharesPer", entry.get("percentSharesPrior", 0))),
                    "shares_after_pct": self._parse_float(entry.get("afterAcqSharesPer", entry.get("percentSharesPost", 0))),
                    "trade_date": str(entry.get("acquisitionFromDate", entry.get("dateOfAcquisitionFrom", ""))).strip(),
                    "trade_date_to": str(entry.get("acquisitionToDate", entry.get("dateOfAcquisitionTo", ""))).strip(),
                    "intimation_date": str(entry.get("intimDate", entry.get("dateOfIntimation", ""))).strip(),
                    "exchange": str(entry.get("exchange", "NSE")).strip(),
                    "regulation": str(entry.get("regulation", "")).strip(),
                    "source": "NSE_SEBI",
                }
                trades.append(trade)

            # Sort by trade date (most recent first)
            trades.sort(key=lambda t: t.get("trade_date", ""), reverse=True)

            result = {
                "symbol": symbol,
                "trades": trades,
                "count": len(trades),
                "period_months": months,
                "from_date": from_date.strftime("%Y-%m-%d"),
                "to_date": to_date.strftime("%Y-%m-%d"),
                "timestamp": datetime.now().isoformat(),
                "source": "NSE_SEBI_Official",
                "accuracy": "SEBI-mandated regulatory filing",
            }

            self._set_cached(key, result)
            return result

        except requests.exceptions.HTTPError as e:
            if e.response is not None and e.response.status_code == 403:
                # NSE blocked us — try refreshing session
                logger.warning("NSE returned 403 — refreshing session and retrying...")
                self._session = None
                self._session_ts = None
                return self._retry_once(symbol, months, key)
            logger.error(f"NSE insider API error for {symbol}: {e}")
            return self._fallback_response(symbol, str(e))

        except Exception as e:
            logger.error(f"NSE insider fetch error for {symbol}: {e}")
            return self._fallback_response(symbol, str(e))

    def _retry_once(self, symbol: str, months: int, key: str) -> Dict[str, Any]:
        """Retry once after session refresh (NSE sometimes blocks on first try)."""
        try:
            time.sleep(1)
            session = self._get_session()
            to_date = datetime.now()
            from_date = to_date - timedelta(days=months * 30)

            resp = session.get(
                f"{self.BASE_URL}{self.INSIDER_API}",
                params={
                    "index": "equities",
                    "symbol": symbol,
                    "from_date": from_date.strftime("%d-%m-%Y"),
                    "to_date": to_date.strftime("%d-%m-%Y"),
                },
                timeout=15,
            )
            resp.raise_for_status()
            raw = resp.json()
            data_list = raw if isinstance(raw, list) else raw.get("data", [])

            # Simplified parse on retry
            trades = []
            for entry in data_list:
                tx_type = str(entry.get("tdpTransactionType", ""))
                is_buy = "buy" in tx_type.lower() or "acquisition" in tx_type.lower()
                shares_acq = self._parse_number(entry.get("secAcq", 0))
                shares_disp = self._parse_number(entry.get("secDisposal", 0))

                trades.append({
                    "insider_name": str(entry.get("acqName", "Unknown")).strip(),
                    "category": str(entry.get("personCategory", "")).strip(),
                    "company": str(entry.get("company", symbol)).strip(),
                    "symbol": symbol,
                    "transaction_type": "BUY" if is_buy else "SELL",
                    "shares": int(shares_acq if shares_acq > 0 else shares_disp),
                    "value": round(float(self._parse_number(entry.get("secValAcq", 0)) or self._parse_number(entry.get("secValDisposal", 0))), 2),
                    "trade_date": str(entry.get("acquisitionFromDate", "")).strip(),
                    "intimation_date": str(entry.get("intimDate", "")).strip(),
                    "source": "NSE_SEBI",
                })

            trades.sort(key=lambda t: t.get("trade_date", ""), reverse=True)
            result = {
                "symbol": symbol,
                "trades": trades,
                "count": len(trades),
                "timestamp": datetime.now().isoformat(),
                "source": "NSE_SEBI_Official",
            }
            self._set_cached(key, result)
            return result

        except Exception as e:
            logger.error(f"NSE retry also failed for {symbol}: {e}")
            return self._fallback_response(symbol, str(e))

    def _fallback_response(self, symbol: str, error: str) -> Dict[str, Any]:
        return {
            "symbol": symbol,
            "trades": [],
            "count": 0,
            "error": error,
            "note": "NSE may be temporarily blocking requests. Try again in a few minutes.",
            "timestamp": datetime.now().isoformat(),
            "source": "NSE_SEBI_Official",
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_number(val) -> float:
        if val is None or val == "" or val == "-":
            return 0
        try:
            return float(str(val).replace(",", "").strip())
        except (ValueError, TypeError):
            return 0

    @staticmethod
    def _parse_float(val) -> float:
        if val is None or val == "" or val == "-":
            return 0.0
        try:
            return round(float(str(val).replace(",", "").strip()), 4)
        except (ValueError, TypeError):
            return 0.0


# Global singleton
nse_insider_service = NSEInsiderService(cache_ttl_seconds=1800)
