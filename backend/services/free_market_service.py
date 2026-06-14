"""
Free Market Data Service
Uses Yahoo Finance (yfinance) to fetch real-time Indian market index data.
No API key required. Caches results to avoid rate limiting.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Optional
import threading

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False
    logger.warning("yfinance not installed. Run: pip install yfinance")


class FreeMarketService:
    """
    Fetches live market data from Yahoo Finance for Indian indices and stocks.
    Thread-safe with in-memory caching.
    """

    # Yahoo Finance tickers for Indian indices
    INDEX_TICKERS = {
        "NIFTY 50": "^NSEI",
        "SENSEX": "^BSESN",
        "BANK NIFTY": "^NSEBANK",
    }

    # Expanded list for "Full Market" search fallback (Top 100+ liquid stocks)
    TOP_STOCKS = [
        "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "BHARTIARTL", "ITC", "SBIN", "LICI", "HINDUNILVR",
        "LT", "BAJFINANCE", "HCLTECH", "MARUTI", "SUNPHARMA", "ADANIENT", "KOTAKBANK", "TITAN", "ONGC", "TMPV",
        "NTPC", "AXISBANK", "ULTRACEMCO", "ADANIPORTS", "POWERGRID", "M&M", "WIPRO", "BAJAJFINSV", "HAL", "COALINDIA",
        "DLF", "SIEMENS", "ADANIPOWER", "IOC", "ETERNAL", "SBILIFE", "GRASIM", "LTIM", "VBL", "PIDILITIND",
        "BHEL", "INDIGO", "TATASTEEL", "HINDALCO", "JSWSTEEL", "DIVISLAB", "ADANIGREEN", "BEL", "TRENT", "CHOLAFIN",
        "GAIL", "AMBUJACEM", "EICHERMOT", "ABB", "BANKBARODA", "VEDL", "BPCL", "DABUR", "GODREJCP", "SHREECEM",
        "SBU", "TATAPOWER", "HAVELLS", "TVSMOTOR", "DRREDDY", "HEROMOTOCO", "BOSCHLTD", "INDUSINDBK", "LUPIN", "CIPLA",
        "MARICO", "BERGEPAINT", "APOLLOHOSP", "PIIND", "NAUKRI", "ICICIGI", "PNB", "MOTHERSON", "ZYDUSLIFE", "SBICARD",
        "MUTHOOTFIN", "COLPAL", "POLYCAB", "CANBK", "UNIONBANK", "IDBI", "SHRIRAMFIN", "TORNTPHARM", "ALKEM", "JSWINFRA",
        "MANKIND", "JIOFIN", "IRFC", "PFC", "RECLTD", "IOB", "LODHA", "ASTRAL", "CUMMINSIND", "TIINDIA",
        "ASHOKLEY", "UPL", "MRF", "OFSS", "BHARATFORG", "AUBANK", "PERSISTENT", "PAGEIND", "ACC", "CONCOR"
    ]

    def __init__(self, cache_ttl_seconds: int = 300):
        self._cache: Dict[str, Any] = {}
        self._cache_timestamps: Dict[str, datetime] = {}
        self._cache_ttl = cache_ttl_seconds
        self._lock = threading.Lock()

    def _is_market_open(self) -> bool:
        """Return True if NSE is currently in the trading session (9:15–15:30 IST weekdays)."""
        ist = timezone(timedelta(hours=5, minutes=30))
        now = datetime.now(ist)
        if now.weekday() >= 5:  # Sat/Sun
            return False
        total_minutes = now.hour * 60 + now.minute
        return (9 * 60 + 15) <= total_minutes <= (15 * 60 + 30)

    def _smart_cache_ttl(self) -> int:
        """60s during market hours (Yahoo daily bars are already delayed);
        30 min outside (prices don't change)."""
        return 60 if self._is_market_open() else 1800

    def _is_cache_valid(self, key: str, ttl_override: int = 0) -> bool:
        if key not in self._cache_timestamps:
            return False
        ttl = ttl_override if ttl_override > 0 else self._cache_ttl
        return (datetime.now() - self._cache_timestamps[key]).total_seconds() < ttl

    def _set_cache(self, key: str, value: Any):
        with self._lock:
            self._cache[key] = value
            self._cache_timestamps[key] = datetime.now()

    def _get_cache(self, key: str, ttl_override: int = 0) -> Optional[Any]:
        with self._lock:
            if self._is_cache_valid(key, ttl_override):
                return self._cache[key]
        return None

    def get_index_data(self) -> Dict[str, Any]:
        """
        Get current data for Nifty 50, Sensex, and Bank Nifty.
        Returns format compatible with the dashboard frontend.
        """
        cache_key = "index_data"
        cached = self._get_cache(cache_key, ttl_override=self._smart_cache_ttl())
        if cached:
            return cached

        if not YFINANCE_AVAILABLE:
            return self._fallback_response()

        try:
            indices = []
            tickers_str = " ".join(self.INDEX_TICKERS.values())
            
            # Batch fetch all tickers
            data = yf.download(
                tickers_str,
                period="2d",
                interval="1d",
                progress=False,
                threads=True,
            )

            for name, ticker_symbol in self.INDEX_TICKERS.items():
                try:
                    # yf.download with multiple tickers returns multi-level columns
                    if len(self.INDEX_TICKERS) > 1:
                        close_col = data["Close"][ticker_symbol]
                    else:
                        close_col = data["Close"]

                    # Get the last two trading days
                    recent = close_col.dropna().tail(2)
                    
                    if len(recent) >= 2:
                        prev_close = float(recent.iloc[-2])
                        current = float(recent.iloc[-1])
                    elif len(recent) == 1:
                        current = float(recent.iloc[-1])
                        prev_close = current
                    else:
                        continue

                    change = current - prev_close
                    change_pct = (change / prev_close * 100) if prev_close != 0 else 0

                    indices.append({
                        "name": name,
                        "value": round(current, 2),
                        "change": round(change, 2),
                        "change_percent": round(change_pct, 2),
                    })
                except Exception as e:
                    logger.warning(f"Failed to parse {name}: {e}")

            if not indices:
                return self._fallback_response()

            result = {
                "indices": indices,
                "source": "yahoo_finance",
                "timestamp": datetime.now().isoformat(),
            }

            self._set_cache(cache_key, result)
            return result

        except Exception as e:
            logger.error(f"Error fetching index data: {e}")
            return self._fallback_response()

    def get_nifty50_stocks(self) -> Dict[str, Any]:
        """
        Get live data for Nifty 50 constituent stocks.
        """
        # For full market view, we'll try to fetch top 50 from our expanded list
        # to ensure speed, but user can search for others
        target_list = self.TOP_STOCKS[:50] 
        
        cache_key = "nifty50_constituents"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        if not YFINANCE_AVAILABLE:
            return {"stocks": [], "error": "yfinance not available", "source": "unavailable"}

        try:
            # Prepare tickers with .NS suffix
            yf_tickers = [f"{s}.NS" for s in target_list]
            tickers_str = " ".join(yf_tickers)

            # Batch fetch
            data = yf.download(
                tickers_str,
                period="5d",
                interval="1d",
                progress=False,
                threads=True,
            )

            stocks = []
            for ticker in target_list:
                yf_sym = f"{ticker}.NS"
                try:
                    # Handle varying data structures from yfinance
                    if len(target_list) > 1:
                         # Multi-level index
                        if yf_sym in data["Close"]:
                            close_col = data["Close"][yf_sym]
                            volume_col = data["Volume"][yf_sym]
                        else:
                            continue
                    else:
                        close_col = data["Close"]
                        volume_col = data["Volume"]
                    
                    recent = close_col.dropna().tail(2)
                    recent_vol = volume_col.dropna().tail(1)
                    
                    if len(recent) >= 1:
                        current = float(recent.iloc[-1])
                        prev_close = float(recent.iloc[-2]) if len(recent) >= 2 else current
                        volume = int(recent_vol.iloc[-1]) if not recent_vol.empty else 0
                        
                        change = current - prev_close
                        change_pct = (change / prev_close * 100) if prev_close != 0 else 0
                        
                        stocks.append({
                            "symbol": ticker,
                            "price": round(current, 2),
                            "change": round(change, 2),
                            "change_percent": round(change_pct, 2),
                            "volume": volume,
                            "prev_close": round(prev_close, 2),
                            "current_price": round(current, 2), # Duplicate for compatibility
                            "market_cap": "N/A" 
                        })
                except Exception:
                    continue

            # Sort by change percent descending (gainers first)
            stocks.sort(key=lambda x: x["change_percent"], reverse=True)

            result = {
                "stocks": stocks,
                "count": len(stocks),
                "timestamp": datetime.now().isoformat(),
                "source": "yahoo_finance"
            }
            
            self._set_cache(cache_key, result)
            return result

        except Exception as e:
            logger.error(f"Error fetching Nifty 50 stocks: {e}")
            return {"stocks": [], "error": str(e), "source": "error"}

    def get_stock_prices(self, symbols: List[str]) -> Dict[str, Any]:
        """
        Get current prices for a list of NSE stock symbols.
        """
        if not symbols:
            return {"quotes": {}, "source": "yahoo_finance"}

        if not YFINANCE_AVAILABLE:
            return {"quotes": {}, "error": "yfinance not available"}

        # Check cache for individual symbols
        results = {}
        symbols_to_fetch = []
        
        for sym in symbols:
            cache_key = f"stock_{sym}"
            cached = self._get_cache(cache_key)
            if cached:
                results[sym] = cached
            else:
                symbols_to_fetch.append(sym)

        if not symbols_to_fetch:
            return {"quotes": results, "source": "yahoo_finance_cached"}

        try:
            # Convert to Yahoo Finance NSE format
            yf_tickers = [f"{s}.NS" for s in symbols_to_fetch]
            tickers_str = " ".join(yf_tickers)

            data = yf.download(
                tickers_str,
                period="5d",
                interval="1d",
                progress=False,
                threads=True,
            )

            for sym in symbols_to_fetch:
                yf_sym = f"{sym}.NS"
                try:
                    if len(symbols_to_fetch) > 1:
                        if yf_sym not in data["Close"]:
                             results[sym] = {"error": "Not found"}
                             continue
                        close_col = data["Close"][yf_sym]
                    else:
                        close_col = data["Close"]

                    recent = close_col.dropna().tail(2)
                    
                    if len(recent) >= 2:
                        prev_close = float(recent.iloc[-2])
                        current = float(recent.iloc[-1])
                    elif len(recent) == 1:
                        current = float(recent.iloc[-1])
                        prev_close = current
                    else:
                        results[sym] = {"error": "No data available"}
                        continue

                    change = current - prev_close
                    change_pct = (change / prev_close * 100) if prev_close != 0 else 0

                    quote_data = {
                        "symbol": sym,
                        "current_price": round(current, 2),
                        "prev_close": round(prev_close, 2),
                        "day_change": round(change, 2),
                        "day_change_percent": round(change_pct, 2),
                    }

                    results[sym] = quote_data
                    self._set_cache(f"stock_{sym}", quote_data)

                except Exception as e:
                    logger.warning(f"Failed to get price for {sym}: {e}")
                    results[sym] = {"symbol": sym, "error": str(e)}

            return {
                "quotes": results,
                "source": "yahoo_finance",
                "timestamp": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error fetching stock prices: {e}")
            return {"quotes": results, "error": str(e)}

    def get_historical_data(self, symbol: str, interval: str = "1d") -> List[Dict[str, Any]]:
        """
        Get historical data for a symbol.
        intervals: 1d, 1wk, 1mo. Intraday (1h) might require checking availability.
        """
        # Map frontend intervals to yfinance
        # 1D chart -> 5m interval, 1d period? No, Free yfinance intraday is limited.
        # Let's map:
        # 1H (intraday) -> interval="5m", period="1d"
        # 24H (daily) -> interval="15m", period="1d"
        # 7D -> interval="1h", period="5d" -> yfinance max 7d for 1m?
        # Let's stick to safe defaults:
        
        period = "1mo"
        yf_interval = "1d"
        
        if interval == "1h": # Intraday
             period = "1d"
             yf_interval = "5m"
        elif interval == "24h":
             period = "1d"
             yf_interval = "15m"
        elif interval == "7d":
             period = "5d"
             yf_interval = "60m" # 1h
        elif interval == "90d":
             period = "3mo"
             yf_interval = "1d"
        
        
        cache_key = f"hist_{symbol}_{period}_{yf_interval}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        if not YFINANCE_AVAILABLE:
             return []

        try:
             from services.indian_market_service import _normalize_yf_symbol
             yf_sym = _normalize_yf_symbol(symbol)
             ticker = yf.Ticker(yf_sym)
             hist = ticker.history(period=period, interval=yf_interval)
             
             data = []
             for index, row in hist.iterrows():
                 data.append({
                     "date": index.isoformat(),
                     "open": row["Open"],
                     "high": row["High"],
                     "low": row["Low"],
                     "close": row["Close"],
                     "volume": row["Volume"]
                 })
             
             self._set_cache(cache_key, data)
             return data
        except Exception as e:
            logger.error(f"Error fetching historical data for {symbol}: {e}")
            return []

    def search_instruments(self, query: str) -> List[Dict[str, str]]:
        """
        Search in the TOP_STOCKS list.
        """
        q = query.upper()
        results = [
            {"symbol": s, "name": s, "exchange": "NSE"}
            for s in self.TOP_STOCKS
            if q in s
        ]
        return results[:20]

    def _fallback_response(self) -> Dict[str, Any]:
        """Return a meaningful error when data can't be fetched."""
        return {
            "indices": [],
            "source": "unavailable",
            "error": "Market data temporarily unavailable",
            "timestamp": datetime.now().isoformat(),
        }


# Global singleton
free_market_service = FreeMarketService(cache_ttl_seconds=60)
