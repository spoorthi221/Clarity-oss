"""
Dhan Market Data Service
Live NSE/BSE data via Dhan API. Uses 24h access token (renewable via /v2/RenewToken).
No daily login like Zerodha. Requires Data API subscription (₹499 + tax/month).

Token never expires in practice:
- Renew on startup (after 20s) so the first token is fresh for 24h.
- Renew every 8h in the background so we stay well within 24h validity.
- On any API 401/403 we attempt one renewal and retry the request.
- Renewed token is persisted to .dhan_token so restarts reuse it until next renewal.
Set DHAN_CLIENT_ID and DHAN_ACCESS_TOKEN once (get token from web.dhan.co → Access DhanHQ APIs).
"""

import csv
import io
import json
import logging
import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

BASE_URL = "https://api.dhan.co/v2"
# Persist renewed token so restarts don't need a fresh token until it actually expires
DHAN_TOKEN_FILE = os.path.join(os.path.dirname(__file__), "..", ".dhan_token")

# Dhan uses IDX_I for index segment in marketfeed/ohlc (annexure)
INDEX_REQUEST_SEGMENT = "IDX_I"


class DhanMarketService:
    """
    Live market data from Dhan API.
    - Instrument list cached (symbol -> security_id) for NSE_EQ and index segment.
    - LTP/OHLC via REST; 1 req/sec limit, so we cache briefly.
    """

    _instance: Optional["DhanMarketService"] = None
    _lock = threading.Lock()

    def __new__(cls) -> "DhanMarketService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self._client_id = os.getenv("DHAN_CLIENT_ID", "").strip()
        self._access_token = os.getenv("DHAN_ACCESS_TOKEN", "").strip()
        # Load persisted token if present (from a previous renewal)
        self._load_persisted_token()
        self._symbol_to_id: Dict[str, int] = {}  # "RELIANCE" -> 11536
        self._index_to_id: Dict[str, int] = {}  # "NIFTY50" -> id
        self._instrument_loaded_at: float = 0
        self._instrument_ttl = 3600  # reload instruments every 1 hour
        self._quote_cache: Dict[str, Any] = {}
        self._quote_cache_ts: Dict[str, float] = {}
        self._cache_ttl = 15  # seconds — fast refresh for live trading context
        self._last_request_ts = 0.0
        self._min_request_interval = 1.1  # respect 1 req/sec

    def _throttle(self) -> None:
        elapsed = time.time() - self._last_request_ts
        if elapsed < self._min_request_interval:
            time.sleep(self._min_request_interval - elapsed)
        self._last_request_ts = time.time()

    def is_configured(self) -> bool:
        return bool(self._client_id and self._access_token)

    def _headers(self) -> Dict[str, str]:
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "access-token": self._access_token,
            "client-id": self._client_id,
        }

    def _request_get(self, url: str, timeout: int = 15, **kwargs: Any) -> Optional[requests.Response]:
        """GET with optional retry on 401/403 after renewing token."""
        self._throttle()
        r = requests.get(url, headers=self._headers(), timeout=timeout, **kwargs)
        if r.status_code in (401, 403):
            logger.warning(f"Dhan API {r.status_code} at {url[:50]}... — attempting token renewal")
            if self.renew_token():
                self._throttle()
                r = requests.get(url, headers=self._headers(), timeout=timeout, **kwargs)
            else:
                logger.error("Dhan token renewal failed (token may be expired). Get a new token from web.dhan.co → Access DhanHQ APIs")
        return r

    def _request_post(self, url: str, json_payload: Optional[Dict] = None, timeout: int = 15, **kwargs: Any) -> Optional[requests.Response]:
        """POST with optional retry on 401/403 after renewing token."""
        self._throttle()
        r = requests.post(url, headers=self._headers(), json=json_payload, timeout=timeout, **kwargs)
        if r.status_code in (401, 403):
            logger.warning(f"Dhan API {r.status_code} at {url[:50]}... — attempting token renewal")
            if self.renew_token():
                self._throttle()
                r = requests.post(url, headers=self._headers(), json=json_payload, timeout=timeout, **kwargs)
            else:
                logger.error("Dhan token renewal failed (token may be expired). Get a new token from web.dhan.co → Access DhanHQ APIs")
        return r

    def _parse_instrument_response(self, r: requests.Response) -> List[Dict[str, Any]]:
        """Dhan instrument API returns CSV (application/octet-stream), not JSON."""
        text = (r.text or "").strip()
        if not text:
            return []
        # Try JSON first (in case API changes)
        if text.startswith("["):
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                pass
        if text.startswith("{"):
            try:
                data = json.loads(text)
                if isinstance(data, dict) and "data" in data:
                    return data["data"] if isinstance(data["data"], list) else []
                return []
            except json.JSONDecodeError:
                pass
        # Parse CSV: headers in first line, e.g. EXCH_ID,SEGMENT,SECURITY_ID,...,UNDERLYING_SYMBOL,SYMBOL_NAME,DISPLAY_NAME,...
        try:
            reader = csv.DictReader(io.StringIO(text))
            rows = []
            for row in reader:
                # Normalize to keys the rest of the code expects
                out = {}
                if "SECURITY_ID" in row:
                    out["SecurityId"] = row["SECURITY_ID"].strip()
                    out["securityId"] = row["SECURITY_ID"].strip()
                for k in ("UNDERLYING_SYMBOL", "SYMBOL_NAME", "DISPLAY_NAME", "TradingSymbol", "symbol_name"):
                    if k in row and row[k]:
                        out[k] = row[k].strip()
                if out:
                    rows.append(out)
            return rows
        except Exception as e:
            logger.warning(f"Dhan CSV parse failed: {e}")
            return []

    def _load_instruments(self, segment: str) -> List[Dict[str, Any]]:
        url = f"{BASE_URL}/instrument/{segment}"
        try:
            r = self._request_get(url, timeout=15)
            if r is None or r.status_code != 200:
                if r:
                    logger.warning(f"Dhan instrument {segment}: status {r.status_code}")
                return []
            return self._parse_instrument_response(r)
        except Exception as e:
            logger.warning(f"Dhan instrument fetch failed {segment}: {e}")
            return []

    def _ensure_instruments(self) -> bool:
        now = time.time()
        if now - self._instrument_loaded_at < self._instrument_ttl and self._symbol_to_id:
            return True
        instruments = self._load_instruments("NSE_EQ")
        for row in instruments:
            if not isinstance(row, dict):
                continue
            sid = row.get("SecurityId") or row.get("securityId")
            if sid is None:
                continue
            sid_int = int(sid) if not isinstance(sid, int) else sid
            # Prefer UNDERLYING_SYMBOL (e.g. RELIANCE) for NSE ticker; else SYMBOL_NAME
            ticker = (row.get("UNDERLYING_SYMBOL") or "").strip().upper()
            full = (row.get("SYMBOL_NAME") or row.get("symbol_name") or row.get("TradingSymbol") or "").strip()
            if ticker:
                self._symbol_to_id[ticker] = sid_int
            if full:
                base = full.split("-")[0].split("_")[0].upper()
                self._symbol_to_id[base] = sid_int
        # Index segment: Dhan uses IDX_I (or NSE_INDEX in some docs)
        for seg in ("IDX_I", "NSE_INDEX", "BSE_INDEX"):
            idx_list = self._load_instruments(seg)
            for row in idx_list:
                if not isinstance(row, dict):
                    continue
                sid = row.get("SecurityId") or row.get("securityId")
                sym = (row.get("SYMBOL_NAME") or row.get("symbol_name") or "").strip().upper()
                display = (row.get("DISPLAY_NAME") or "").strip().upper()
                name = sym or display
                if sid is None or not name:
                    continue
                sid_int = int(sid) if not isinstance(sid, int) else sid
                # Nifty 50: Dhan uses SYMBOL_NAME "NIFTY", DISPLAY_NAME "Nifty 50"
                if sym == "NIFTY" or "NIFTY 50" in name or "NIFTY 50" in display:
                    self._index_to_id["NIFTY50"] = sid_int
                    self._index_to_id["NIFTY"] = sid_int
                elif sym == "BANKNIFTY" or "NIFTY BANK" in name or "NIFTY BANK" in display:
                    self._index_to_id["BANKNIFTY"] = sid_int
                elif "SENSEX" in name or "SENSEX" in display:
                    self._index_to_id["SENSEX"] = sid_int
            if self._index_to_id:
                break
        self._instrument_loaded_at = now
        return bool(self._symbol_to_id)

    def get_security_id(self, symbol: str, for_index: bool = False) -> Optional[int]:
        self._ensure_instruments()
        key = symbol.upper().strip()
        if for_index:
            return self._index_to_id.get(key)
        return self._symbol_to_id.get(key)

    def _get_prev_close(self, security_id: int, exchange_segment: str = "NSE_EQ",
                         instrument: str = "EQUITY") -> Optional[float]:
        """
        Fetch previous trading day's close from Dhan historical API.
        The OHLC endpoint's 'close' is today's close (= last_price), so we need
        historical data to compute actual day change.
        """
        prev_cache_key = f"prev_close_{exchange_segment}_{security_id}"
        now = time.time()
        # Cache prev_close for 30 minutes (doesn't change during the day)
        if prev_cache_key in self._quote_cache_ts and (now - self._quote_cache_ts[prev_cache_key]) < 1800:
            cached = self._quote_cache.get(prev_cache_key)
            if cached is not None:
                return cached

        self._throttle()
        try:
            from datetime import timedelta
            today = datetime.now()
            # Fetch last 7 calendar days to account for weekends/holidays
            from_date = (today - timedelta(days=7)).strftime("%Y-%m-%d")
            to_date = today.strftime("%Y-%m-%d")

            url = f"{BASE_URL}/charts/historical"
            payload = {
                "securityId": str(security_id),
                "exchangeSegment": exchange_segment,
                "instrument": instrument,
                "expiryCode": 0,
                "fromDate": from_date,
                "toDate": to_date,
            }
            r = self._request_post(url, json_payload=payload, timeout=10)
            if r is None or r.status_code != 200:
                if r:
                    logger.warning(f"Dhan historical API: status {r.status_code}")
                return None

            data = r.json()
            # Response format: {"open": [...], "high": [...], "low": [...], "close": [...], "volume": [...], "timestamp": [...]}
            closes = data.get("close") or []
            timestamps = data.get("timestamp") or []

            if len(closes) < 2:
                logger.warning(f"Dhan historical: not enough data points ({len(closes)})")
                return None

            # The last entry is today, second-to-last is previous trading day
            prev_close = float(closes[-2])

            # Cache it
            self._quote_cache[prev_cache_key] = prev_close
            self._quote_cache_ts[prev_cache_key] = now
            logger.debug(f"Dhan prev_close for sid={security_id}: {prev_close}")
            return prev_close

        except Exception as e:
            logger.warning(f"Dhan historical fetch failed for sid={security_id}: {e}")
            return None

    def get_live_quote(self, symbol: str, exchange: str = "NSE") -> Optional[Dict[str, Any]]:
        """Get live quote; returns Kite-shaped dict or None if unavailable."""
        if not self.is_configured():
            return None
        cache_key = f"quote_{exchange}_{symbol.upper()}"
        now = time.time()
        if cache_key in self._quote_cache_ts and (now - self._quote_cache_ts[cache_key]) < self._cache_ttl:
            return self._quote_cache.get(cache_key)
        seg = "NSE_EQ" if exchange.upper() == "NSE" else "BSE_EQ"
        sid = self.get_security_id(symbol, for_index=False)
        if sid is None:
            return None
        url = f"{BASE_URL}/marketfeed/ohlc"
        payload = {seg: [sid]}
        try:
            r = self._request_post(url, json_payload=payload, timeout=10)
            if r is None or r.status_code != 200:
                return None
            data = r.json()
            inner = (data.get("data") or {}).get(seg) or {}
            item = inner.get(str(sid))
            if not item:
                return None
            ltp = item.get("last_price") or 0
            ohlc = item.get("ohlc") or {}

            # CRITICAL FIX: ohlc["close"] is TODAY's close, not previous day's.
            # Fetch actual previous day's close from historical API.
            prev = self._get_prev_close(sid, seg, "EQUITY")
            if prev is None or prev == 0:
                # Fallback: use ohlc open as rough approximation
                prev = ohlc.get("open") or ltp

            change = (ltp - prev) if prev else 0
            change_pct = (change / prev * 100) if prev else 0
            result = {
                "symbol": symbol.upper(),
                "exchange": exchange,
                "last_price": ltp,
                "change": round(change, 2),
                "change_percent": round(change_pct, 2),
                "prev_close": round(prev, 2) if prev else 0,
                "open": ohlc.get("open", 0),
                "high": ohlc.get("high", 0),
                "low": ohlc.get("low", 0),
                "close": round(prev, 2) if prev else 0,
                "volume": 0,
                "timestamp": datetime.now().isoformat(),
                "source": "dhan_live",
                "data_note": "Live via Dhan (token auto-renewed every 8h).",
            }
            self._quote_cache[cache_key] = result
            self._quote_cache_ts[cache_key] = now
            return result
        except Exception as e:
            logger.warning(f"Dhan quote error for {symbol}: {e}")
            return None

    def get_index_status(self, index_name: str) -> Optional[Dict[str, Any]]:
        """Get index level; returns Kite-shaped dict or None."""
        if not self.is_configured():
            return None
        key = index_name.upper().strip()
        cache_key = f"index_{key}"
        now = time.time()
        if cache_key in self._quote_cache_ts and (now - self._quote_cache_ts[cache_key]) < self._cache_ttl:
            return self._quote_cache.get(cache_key)
        sid = self._index_to_id.get(key)
        if sid is None:
            self._ensure_instruments()
            sid = self._index_to_id.get(key)
        if sid is None:
            return None
        url = f"{BASE_URL}/marketfeed/ohlc"
        payload = {INDEX_REQUEST_SEGMENT: [sid]}
        try:
            r = self._request_post(url, json_payload=payload, timeout=10)
            if r is None or r.status_code != 200:
                return None
            data = r.json()
            inner = (data.get("data") or {}).get(INDEX_REQUEST_SEGMENT) or {}
            item = inner.get(str(sid))
            if not item:
                return None
            ltp = item.get("last_price") or 0
            ohlc = item.get("ohlc") or {}

            # CRITICAL FIX: ohlc["close"] is TODAY's close, not previous day's.
            # Fetch actual previous day's close from historical API.
            prev = self._get_prev_close(sid, INDEX_REQUEST_SEGMENT, "INDEX")
            if prev is None or prev == 0:
                prev = ohlc.get("open") or ltp

            change = (ltp - prev) if prev else 0
            change_pct = (change / prev * 100) if prev else 0
            trend = "Bullish" if change_pct > 0.5 else ("Bearish" if change_pct < -0.5 else "Sideways")
            result = {
                "name": key,
                "current": ltp,
                "change": round(change, 2),
                "change_percent": round(change_pct, 2),
                "prev_close": round(prev, 2) if prev else 0,
                "open": ohlc.get("open", 0),
                "high": ohlc.get("high", 0),
                "low": ohlc.get("low", 0),
                "close": round(prev, 2) if prev else 0,
                "trend": trend,
                "timestamp": datetime.now().isoformat(),
                "source": "dhan_live",
                "data_note": "Live via Dhan (token auto-renewed every 8h).",
            }
            self._quote_cache[cache_key] = result
            self._quote_cache_ts[cache_key] = now
            return result
        except Exception as e:
            logger.warning(f"Dhan index error for {index_name}: {e}")
            return None

    def _load_persisted_token(self) -> None:
        """Load token from .dhan_token if present and not expired (saved at most 24h ago)."""
        try:
            if not os.path.exists(DHAN_TOKEN_FILE):
                return
            with open(DHAN_TOKEN_FILE) as f:
                data = json.load(f)
            saved = data.get("saved_at", "")
            token = data.get("access_token", "")
            if not token:
                return
            # Use if saved within last 23 hours (leave 1h buffer before expiry)
            try:
                from datetime import datetime as dt
                saved_dt = dt.fromisoformat(saved.replace("Z", "+00:00"))
                now = dt.now(saved_dt.tzinfo) if saved_dt.tzinfo else dt.now()
                if (now - saved_dt).total_seconds() < 23 * 3600:
                    self._access_token = token
                    logger.info("Loaded Dhan token from .dhan_token")
            except Exception:
                pass
        except Exception as e:
            logger.debug(f"Could not load .dhan_token: {e}")

    def _persist_token(self) -> None:
        """Write current token to .dhan_token so restarts can use it."""
        if not self._access_token or not self._client_id:
            return
        try:
            with open(DHAN_TOKEN_FILE, "w") as f:
                json.dump({
                    "access_token": self._access_token,
                    "dhan_client_id": self._client_id,
                    "saved_at": datetime.now().isoformat(),
                }, f)
        except Exception as e:
            logger.warning(f"Could not persist Dhan token: {e}")

    def renew_token(self) -> bool:
        """Renew access token for another 24h. Call before expiry (tokens from Dhan Web only)."""
        if not self.is_configured():
            return False
        self._throttle()
        try:
            h = {"Accept": "application/json", "access-token": self._access_token, "dhanClientId": self._client_id}
            r = requests.get(f"{BASE_URL}/RenewToken", headers=h, timeout=10)
            if r.status_code != 200:
                logger.warning(f"Dhan RenewToken: status {r.status_code}")
                return False
            data = r.json()
            new_token = data.get("accessToken") or data.get("access_token")
            if new_token:
                self._access_token = new_token
                self._persist_token()
                logger.info("Dhan access token renewed for 24h and persisted")
                return True
            return False
        except Exception as e:
            logger.warning(f"Dhan token renewal failed: {e}")
            return False


dhan_market_service = DhanMarketService()
