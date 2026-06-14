"""
Market Data Service (Dhan + Yahoo)
Centralized service for live and delayed Indian market data.
Uses Dhan when configured, then Yahoo Finance. No Zerodha/Kite.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)


class MarketDataService:
    """
    Market data from Dhan (live) and Yahoo Finance (delayed fallback).
    Same public API as before for agent tools and briefs.
    """

    _instance = None
    _cache: Dict[str, Any] = {}
    _cache_ttl: Dict[str, datetime] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.SECTOR_INDICES = {
            "IT": "NIFTYIT",
            "Banking": "BANKNIFTY",
            "Pharma": "NIFTYPHARMA",
            "FMCG": "NIFTYFMCG",
            "Metal": "NIFTYMETAL",
            "Auto": "NIFTYAUTO",
            "Energy": "NIFTYENERGY",
            "Realty": "NIFTYREALTY",
            "Infrastructure": "NIFTYINFRA",
            "PSU Bank": "NIFTYPSUBANK",
        }
        logger.info("Market data service initialized (Dhan + Yahoo)")

    def set_access_token(self, access_token: str) -> None:
        """No-op for API compatibility; no broker token used."""
        pass

    def is_authenticated(self) -> bool:
        """Always False; kept for API compatibility."""
        return False

    def _get_from_cache(self, key: str, ttl_seconds: int = 60) -> Optional[Any]:
        if key in self._cache and key in self._cache_ttl:
            if datetime.now() < self._cache_ttl[key]:
                return self._cache[key]
        return None

    def _set_cache(self, key: str, value: Any, ttl_seconds: int = 60) -> None:
        self._cache[key] = value
        self._cache_ttl[key] = datetime.now() + timedelta(seconds=ttl_seconds)

    def get_live_quote(self, symbol: str, exchange: str = "NSE") -> Dict[str, Any]:
        """Get quote: Dhan first, then Yahoo."""
        cache_key = f"quote_{exchange}_{symbol}"
        cached = self._get_from_cache(cache_key, ttl_seconds=30)
        if cached:
            return cached
        result = self._get_quote(symbol, exchange)
        if result.get("source") and "warning" not in result:
            self._set_cache(cache_key, result, ttl_seconds=30)
        return result

    def _get_quote(self, symbol: str, exchange: str) -> Dict[str, Any]:
        try:
            from services.dhan_service import dhan_market_service
            if dhan_market_service.is_configured():
                q = dhan_market_service.get_live_quote(symbol, exchange)
                if q:
                    return q
        except Exception as e:
            logger.debug(f"Dhan quote skip for {symbol}: {e}")
        try:
            from services.free_market_service import free_market_service
            data = free_market_service.get_stock_prices([symbol.upper()])
            quotes = data.get("quotes", {})
            q = quotes.get(symbol.upper(), {})
            if "error" in q or "current_price" not in q:
                return self._quote_placeholder(symbol)
            change_pct = q.get("day_change_percent", 0) or 0
            return {
                "symbol": symbol.upper(),
                "exchange": "NSE",
                "last_price": q.get("current_price", 0),
                "change": q.get("day_change", 0),
                "change_percent": change_pct,
                "open": q.get("prev_close", 0),
                "high": q.get("current_price", 0),
                "low": q.get("prev_close", 0),
                "close": q.get("prev_close", 0),
                "volume": 0,
                "timestamp": datetime.now().isoformat(),
                "source": "yahoo_delayed",
                "data_note": "Delayed ~15 min.",
            }
        except Exception as e:
            logger.warning(f"Yahoo quote failed for {symbol}: {e}")
            return self._quote_placeholder(symbol)

    def _quote_placeholder(self, symbol: str) -> Dict[str, Any]:
        return {
            "symbol": symbol.upper(),
            "source": "fallback",
            "warning": "Quote unavailable; Yahoo fallback failed",
            "timestamp": datetime.now().isoformat(),
        }

    def get_index_status(self, index_name: str) -> Dict[str, Any]:
        """Get index level: Dhan first, then Yahoo."""
        cache_key = f"index_{index_name.upper()}"
        cached = self._get_from_cache(cache_key, ttl_seconds=30)
        if cached:
            return cached
        result = self._get_index(index_name)
        if result.get("source") and "warning" not in result:
            self._set_cache(cache_key, result, ttl_seconds=30)
        return result

    def _get_index(self, index_name: str) -> Dict[str, Any]:
        try:
            from services.dhan_service import dhan_market_service
            if dhan_market_service.is_configured():
                idx = dhan_market_service.get_index_status(index_name)
                if idx:
                    return idx
        except Exception as e:
            logger.debug(f"Dhan index skip for {index_name}: {e}")
        name_to_key = {
            "NIFTY50": "NIFTY 50", "NIFTY": "NIFTY 50",
            "SENSEX": "SENSEX", "BANKNIFTY": "BANK NIFTY",
        }
        key = name_to_key.get(index_name.upper(), index_name.upper())
        try:
            from services.free_market_service import free_market_service
            data = free_market_service.get_index_data()
            for idx in data.get("indices", []):
                if (idx.get("name") or "").upper() == key.upper():
                    change_pct = idx.get("change_percent", 0) or 0
                    trend = "Bullish" if change_pct > 0.5 else ("Bearish" if change_pct < -0.5 else "Sideways")
                    return {
                        "name": index_name.upper(),
                        "current": idx.get("value", 0),
                        "change": idx.get("change", 0),
                        "change_percent": round(change_pct, 2),
                        "open": 0, "high": 0, "low": 0,
                        "close": (idx.get("value", 0) - idx.get("change", 0)),
                        "trend": trend,
                        "timestamp": datetime.now().isoformat(),
                        "source": "yahoo_delayed",
                        "data_note": "Delayed ~15 min.",
                    }
            return self._index_placeholder(index_name)
        except Exception as e:
            logger.warning(f"Yahoo index failed for {index_name}: {e}")
            return self._index_placeholder(index_name)

    def _index_placeholder(self, index_name: str) -> Dict[str, Any]:
        return {
            "name": index_name.upper(),
            "source": "fallback",
            "warning": "Index data unavailable",
            "timestamp": datetime.now().isoformat(),
        }

    def get_historical_data(
        self,
        symbol: str,
        exchange: str = "NSE",
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
        interval: str = "day",
    ) -> List[Dict[str, Any]]:
        """Historical OHLCV from Yahoo."""
        if from_date is None:
            from_date = datetime.now() - timedelta(days=30)
        if to_date is None:
            to_date = datetime.now()
        cache_key = f"hist_{exchange}_{symbol}_{from_date.date()}_{to_date.date()}_{interval}"
        cached = self._get_from_cache(cache_key, ttl_seconds=300)
        if cached:
            return cached
        try:
            from services.free_market_service import free_market_service
            raw = free_market_service.get_historical_data(symbol.upper(), "90d")
            if not raw:
                return []
            result = []
            for row in raw:
                try:
                    d = row.get("date")
                    if isinstance(d, str):
                        d = d[:10]
                        dt = datetime.strptime(d, "%Y-%m-%d")
                    else:
                        dt = d if hasattr(d, "date") else from_date
                    if from_date.date() <= dt.date() <= to_date.date():
                        result.append({
                            "date": dt.strftime("%Y-%m-%d"),
                            "open": row.get("open", 0), "high": row.get("high", 0),
                            "low": row.get("low", 0), "close": row.get("close", 0),
                            "volume": row.get("volume", 0),
                        })
                except Exception:
                    continue
            result.sort(key=lambda x: x["date"])
            if result:
                self._set_cache(cache_key, result, ttl_seconds=300)
            return result
        except Exception as e:
            logger.warning(f"Historical failed for {symbol}: {e}")
            return []

    def get_sector_performance(self, sector: str) -> Dict[str, Any]:
        """Sector performance via index status."""
        index_key = self.SECTOR_INDICES.get(sector)
        if not index_key:
            sector_map = {"technology": "IT", "tech": "IT", "bank": "Banking", "finance": "Banking",
                          "healthcare": "Pharma", "oil": "Energy", "automobile": "Auto"}
            index_key = self.SECTOR_INDICES.get(sector_map.get(sector.lower(), sector))
        if not index_key:
            return {"error": f"Sector '{sector}' not found", "available_sectors": list(self.SECTOR_INDICES.keys())}
        result = self.get_index_status(index_key)
        result["sector"] = sector
        return result

    def get_all_sector_performance(self) -> List[Dict[str, Any]]:
        """All sectors: use index status for each."""
        results = []
        for sector, index_key in self.SECTOR_INDICES.items():
            try:
                perf = self.get_index_status(index_key)
                if "warning" not in perf:
                    perf["sector"] = sector
                    results.append(perf)
            except Exception as e:
                logger.warning(f"Sector {sector} error: {e}")
        results.sort(key=lambda x: x.get("change_percent", 0), reverse=True)
        return results

    def get_market_snapshot(self) -> Dict[str, Any]:
        """Full market snapshot from indices and sectors."""
        try:
            nifty = self.get_index_status("NIFTY50")
            sensex = self.get_index_status("SENSEX")
            banknifty = self.get_index_status("BANKNIFTY")
            niftyit = self.get_index_status("NIFTYIT")
            sectors = self.get_all_sector_performance()
            now = datetime.now()
            if now.weekday() >= 5:
                market_status = "Closed (Weekend)"
            elif now.hour < 9 or (now.hour == 9 and now.minute < 15):
                market_status = "Pre-Market"
            elif now.hour >= 15 and now.minute >= 30:
                market_status = "Closed"
            else:
                market_status = "Open"
            return {
                "market_status": market_status,
                "date": now.strftime("%B %d, %Y"),
                "time": now.strftime("%H:%M IST"),
                "indices": {"NIFTY50": nifty, "SENSEX": sensex, "BANKNIFTY": banknifty, "NIFTYIT": niftyit},
                "top_sector": sectors[0] if sectors else None,
                "bottom_sector": sectors[-1] if sectors else None,
                "source": "dhan_live" if self._dhan_configured() else "yahoo_delayed",
                "timestamp": now.isoformat(),
            }
        except Exception as e:
            logger.error(f"Market snapshot error: {e}")
            return {"error": str(e), "market_status": "Unknown", "timestamp": datetime.now().isoformat()}

    def _dhan_configured(self) -> bool:
        try:
            from services.dhan_service import dhan_market_service
            return dhan_market_service.is_configured()
        except Exception:
            return False

    def get_status(self) -> Dict[str, Any]:
        """Status for health/monitoring."""
        return {
            "dhan_configured": self._dhan_configured(),
            "authenticated": False,
            "timestamp": datetime.now().isoformat(),
        }

    def health_check(self) -> Dict[str, Any]:
        """Health check using index fetch."""
        status = self.get_status()
        try:
            idx = self.get_index_status("NIFTY50")
            if idx.get("current") and "warning" not in idx:
                status["health"] = "HEALTHY"
                status["message"] = "Market data OK (Dhan or Yahoo)"
                status["sample"] = {"index": "NIFTY50", "value": idx.get("current")}
            else:
                status["health"] = "DEGRADED"
                status["message"] = "Market data returned no level"
        except Exception as e:
            status["health"] = "ERROR"
            status["message"] = str(e)
        return status


# Backward compatibility: same import name used across the codebase
kite_market_service = MarketDataService()
