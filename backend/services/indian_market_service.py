"""
Indian Market Service
Provides detailed fundamentals, insider trades, shareholding patterns,
stock comparison, news/earnings, and 5-year trend analysis for NSE stocks.
Uses yfinance as the primary data source with in-memory caching.
"""

import logging
import threading
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False
    logger.warning("yfinance not installed. Run: pip install yfinance")


# yfinance symbol corrections — some NSE tickers need specific formatting
_YFINANCE_SYMBOL_MAP = {
    # Index symbols
    "NIFTY": "^NSEI",
    "NIFTY50": "^NSEI",
    "NIFTY 50": "^NSEI",
    "BANKNIFTY": "^NSEBANK",
    "BANK NIFTY": "^NSEBANK",
    "SENSEX": "^BSESN",
    "FINNIFTY": "NIFTY_FIN_SERVICE.NS",
    "MIDCPNIFTY": "^NSEMDCP50",
    # Renamed/demerged NSE stocks (yfinance requires current symbol)
    "TATAMOTORS": "TMPV.NS",    # Renamed to Tata Motors Passenger Vehicles (Oct 2025 demerger)
    "TMPV": "TMPV.NS",
    "ZOMATO": "ETERNAL.NS",     # Renamed to Eternal Ltd (Apr 2025)
    "ETERNAL": "ETERNAL.NS",
}


def _normalize_yf_symbol(symbol: str) -> str:
    """Normalize NSE symbol to yfinance format.

    Handles:
    - Index names → yfinance index codes (NIFTY → ^NSEI)
    - Known problematic symbols → corrected format
    - Already-formatted symbols → pass through unchanged
    - Plain NSE symbols → append .NS suffix
    """
    s = symbol.upper().strip()

    # Exact match in our map
    if s in _YFINANCE_SYMBOL_MAP:
        return _YFINANCE_SYMBOL_MAP[s]

    # Already has a suffix or is an index code — pass through
    if s.endswith(".NS") or s.endswith(".BO") or s.startswith("^"):
        return s

    # Default: assume NSE stock, append .NS
    return f"{s}.NS"


class IndianMarketService:
    """
    High-level service for Indian stock market data via yfinance.
    Thread-safe with TTL-based in-memory caching.
    """

    def __init__(self, cache_ttl_seconds: int = 3600):
        self._cache: Dict[str, Any] = {}
        self._cache_ts: Dict[str, datetime] = {}
        self._ttl = cache_ttl_seconds
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Cache helpers
    # ------------------------------------------------------------------
    def _get(self, key: str) -> Optional[Any]:
        with self._lock:
            if key in self._cache_ts and (datetime.now() - self._cache_ts[key]).total_seconds() < self._ttl:
                return self._cache[key]
        return None

    def _put(self, key: str, val: Any, ttl: Optional[int] = None):
        with self._lock:
            self._cache[key] = val
            self._cache_ts[key] = datetime.now()

    # ------------------------------------------------------------------
    # 1. Detailed Company Fundamentals
    # ------------------------------------------------------------------
    def get_fundamentals(self, symbol: str) -> Dict[str, Any]:
        """
        Fetch detailed fundamental data for an NSE stock.
        Returns valuation, profitability, health, and growth metrics.
        """
        key = f"fund_{symbol}"
        cached = self._get(key)
        if cached:
            return cached

        if not YFINANCE_AVAILABLE:
            return {"error": "yfinance not available", "symbol": symbol}

        try:
            ticker = yf.Ticker(_normalize_yf_symbol(symbol))
            info = ticker.info or {}

            result = {
                "symbol": symbol,
                "company_name": info.get("longName", symbol),
                "sector": info.get("sector", "N/A"),
                "industry": info.get("industry", "N/A"),
                "description": info.get("longBusinessSummary", ""),
                "website": info.get("website", ""),
                "logo_url": info.get("logo_url", ""),

                # Price snapshot
                "current_price": info.get("currentPrice") or info.get("regularMarketPrice", 0),
                "previous_close": info.get("previousClose", 0),
                "day_high": info.get("dayHigh", 0),
                "day_low": info.get("dayLow", 0),
                "fifty_two_week_high": info.get("fiftyTwoWeekHigh", 0),
                "fifty_two_week_low": info.get("fiftyTwoWeekLow", 0),
                "volume": info.get("volume", 0),
                "avg_volume": info.get("averageVolume", 0),

                # Valuation
                "market_cap": info.get("marketCap", 0),
                "pe_ratio": info.get("trailingPE", None),
                "forward_pe": info.get("forwardPE", None),
                "pb_ratio": info.get("priceToBook", None),
                "enterprise_value": info.get("enterpriseValue", 0),
                "ev_ebitda": info.get("enterpriseToEbitda", None),
                "ev_revenue": info.get("enterpriseToRevenue", None),
                "dividend_yield": info.get("dividendYield", None),
                "peg_ratio": info.get("pegRatio", None),

                # Profitability
                "roe": info.get("returnOnEquity", None),
                "roce": None,  # Not directly in yfinance
                "net_profit_margin": info.get("profitMargins", None),
                "operating_margin": info.get("operatingMargins", None),
                "gross_margin": info.get("grossMargins", None),
                "ebitda": info.get("ebitda", 0),

                # Health
                "debt_to_equity": info.get("debtToEquity", None),
                "current_ratio": info.get("currentRatio", None),
                "free_cash_flow": info.get("freeCashflow", 0),
                "net_income": info.get("netIncomeToCommon", 0),
                "total_debt": info.get("totalDebt", 0),
                "total_cash": info.get("totalCash", 0),

                # Growth
                "revenue_growth": info.get("revenueGrowth", None),
                "earnings_growth": info.get("earningsGrowth", None),
                "revenue": info.get("totalRevenue", 0),
                "earnings_per_share": info.get("trailingEps", None),
                "book_value": info.get("bookValue", None),

                # Meta
                "currency": info.get("currency", "INR"),
                "financial_currency": info.get("financialCurrency", "INR"),
                "exchange": info.get("exchange", "NSE"),
                "timestamp": datetime.now().isoformat(),
                "source": "yfinance",
            }

            # If financials are reported in USD (e.g. INFY dual-listed), convert to INR.
            # Note: market_cap and enterprise_value are ALWAYS in stock price currency
            # (INR for .NS tickers) so must NOT be converted. Only income statement /
            # balance sheet fields (revenue, ebitda, etc.) need conversion.
            if result["financial_currency"] == "USD":
                try:
                    usd_inr = yf.Ticker("USDINR=X").info.get("regularMarketPrice", 83.5) or 83.5
                except Exception:
                    usd_inr = 83.5
                for field in ("revenue", "ebitda", "net_income", "free_cash_flow",
                              "total_debt", "total_cash"):
                    v = result.get(field)
                    if v:
                        result[field] = v * usd_inr
                # Recompute EV/EBITDA and EV/Sales using the now-INR-normalised values
                ev = result.get("enterprise_value") or 0
                rev_inr = result.get("revenue") or 0
                ebitda_inr = result.get("ebitda") or 0
                if ebitda_inr:
                    result["ev_ebitda"] = round(ev / ebitda_inr, 2)
                if rev_inr:
                    result["ev_revenue"] = round(ev / rev_inr, 2)

            self._put(key, result)
            return result

        except Exception as e:
            logger.error(f"Fundamentals error for {symbol}: {e}")
            return {"error": str(e), "symbol": symbol}

    # ------------------------------------------------------------------
    # 2. Insider Trades
    # ------------------------------------------------------------------
    def get_insider_trades(self, symbol: str) -> Dict[str, Any]:
        """Fetch recent insider transactions."""
        key = f"insider_{symbol}"
        cached = self._get(key)
        if cached:
            return cached

        if not YFINANCE_AVAILABLE:
            return {"trades": [], "error": "yfinance not available"}

        try:
            ticker = yf.Ticker(_normalize_yf_symbol(symbol))
            df = ticker.insider_transactions

            trades: List[Dict] = []
            if df is not None and not df.empty:
                for _, row in df.iterrows():
                    trades.append({
                        "insider_name": str(row.get("Text", row.get("Insider", "Unknown"))),
                        "transaction": str(row.get("Transaction", "N/A")),
                        "shares": int(row.get("Shares", 0)) if row.get("Shares") else 0,
                        "value": float(row.get("Value", 0)) if row.get("Value") else 0,
                        "date": str(row.get("Start Date", "")),
                        "ownership": str(row.get("Ownership", "D")),
                    })

            result = {
                "symbol": symbol,
                "trades": trades,
                "count": len(trades),
                "timestamp": datetime.now().isoformat(),
                "source": "yfinance",
            }
            self._put(key, result)
            return result

        except Exception as e:
            logger.error(f"Insider trades error for {symbol}: {e}")
            return {"trades": [], "error": str(e), "symbol": symbol}

    # ------------------------------------------------------------------
    # 3. Shareholding Pattern (Major Holders)
    # ------------------------------------------------------------------
    def get_shareholding(self, symbol: str) -> Dict[str, Any]:
        """Fetch shareholding / major-holders breakdown."""
        key = f"holding_{symbol}"
        cached = self._get(key)
        if cached:
            return cached

        if not YFINANCE_AVAILABLE:
            return {"holders": {}, "error": "yfinance not available"}

        try:
            ticker = yf.Ticker(_normalize_yf_symbol(symbol))
            mh = ticker.major_holders

            holders: Dict[str, Any] = {}
            if mh is not None and not mh.empty:
                # yfinance: "Breakdown" is the index, "Value" is the only column
                for idx, row in mh.iterrows():
                    label = str(idx)
                    value = row.get("Value", row.iloc[0] if len(row) > 0 else 0)
                    holders[label] = float(value) if value else 0

            # Also try institutional holders
            inst_holders: List[Dict] = []
            try:
                ih = ticker.institutional_holders
                if ih is not None and not ih.empty:
                    for _, row in ih.head(10).iterrows():
                        inst_holders.append({
                            "holder": str(row.get("Holder", "Unknown")),
                            "shares": int(row.get("Shares", 0)) if row.get("Shares") else 0,
                            "date_reported": str(row.get("Date Reported", "")),
                            "pct_out": float(row.get("% Out", 0)) if row.get("% Out") else 0,
                            "value": float(row.get("Value", 0)) if row.get("Value") else 0,
                        })
            except Exception:
                pass

            # Fallback: if yfinance returned no data, try NSE extended service
            if not holders and not inst_holders:
                try:
                    from services.nse_extended_service import get_nse_extended_service
                    nse_ext = get_nse_extended_service()
                    nse_shareholding = nse_ext.get_shareholding_pattern(symbol)
                    if nse_shareholding:
                        logger.info(f"Using NSE extended service fallback for {symbol} shareholding")
                        result = {
                            "symbol": symbol,
                            "major_holders": nse_shareholding,
                            "institutional_holders": [],
                            "timestamp": datetime.now().isoformat(),
                            "source": "nse_extended",
                        }
                        self._put(key, result)
                        return result
                except Exception as nse_err:
                    logger.debug(f"NSE extended shareholding fallback failed for {symbol}: {nse_err}")

            # If still empty, note it in the result
            if not holders and not inst_holders:
                result = {
                    "symbol": symbol,
                    "major_holders": holders,
                    "institutional_holders": inst_holders,
                    "note": "Shareholding data not available for this stock",
                    "timestamp": datetime.now().isoformat(),
                    "source": "yfinance",
                }
                self._put(key, result)
                return result

            result = {
                "symbol": symbol,
                "major_holders": holders,
                "institutional_holders": inst_holders,
                "timestamp": datetime.now().isoformat(),
                "source": "yfinance",
            }
            self._put(key, result)
            return result

        except Exception as e:
            logger.error(f"Shareholding error for {symbol}: {e}")
            return {"holders": {}, "error": str(e), "symbol": symbol}

    # ------------------------------------------------------------------
    # 4. News & Earnings
    # ------------------------------------------------------------------
    def get_news(self, symbol: str) -> Dict[str, Any]:
        """Fetch latest news for a stock."""
        key = f"news_{symbol}"
        cached = self._get(key)
        if cached:
            return cached

        if not YFINANCE_AVAILABLE:
            return {"news": [], "error": "yfinance not available"}

        try:
            ticker = yf.Ticker(_normalize_yf_symbol(symbol))
            raw_news = ticker.news or []

            news_items: List[Dict] = []
            for item in raw_news[:15]:
                content = item.get("content", item)
                news_items.append({
                    "title": content.get("title", ""),
                    "summary": content.get("summary", ""),
                    "publisher": content.get("provider", {}).get("displayName", "") if isinstance(content.get("provider"), dict) else "",
                    "published_at": content.get("pubDate", ""),
                    "url": content.get("canonicalUrl", {}).get("url", "") if isinstance(content.get("canonicalUrl"), dict) else "",
                    "type": content.get("contentType", "STORY"),
                })

            result = {
                "symbol": symbol,
                "news": news_items,
                "count": len(news_items),
                "timestamp": datetime.now().isoformat(),
                "source": "yfinance",
            }
            self._put(key, result, ttl=1800)  # 30 min cache for news
            return result

        except Exception as e:
            logger.error(f"News error for {symbol}: {e}")
            return {"news": [], "error": str(e), "symbol": symbol}

    # ------------------------------------------------------------------
    # 5. Historical Trend Data (5-Year)
    # ------------------------------------------------------------------
    def get_historical(self, symbol: str, period: str = "5y", interval: str = "1mo") -> Dict[str, Any]:
        """
        Fetch historical OHLCV data for charting.
        period: 1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max
        interval: 1m, 2m, 5m, 15m, 30m, 60m, 90m, 1h, 1d, 5d, 1wk, 1mo, 3mo
        """
        key = f"hist_{symbol}_{period}_{interval}"
        cached = self._get(key)
        if cached:
            return cached

        if not YFINANCE_AVAILABLE:
            return {"data": [], "error": "yfinance not available"}

        try:
            ticker = yf.Ticker(_normalize_yf_symbol(symbol))
            hist = ticker.history(period=period, interval=interval)

            candles: List[Dict] = []
            for idx, row in hist.iterrows():
                candles.append({
                    "date": idx.isoformat(),
                    "open": round(float(row["Open"]), 2),
                    "high": round(float(row["High"]), 2),
                    "low": round(float(row["Low"]), 2),
                    "close": round(float(row["Close"]), 2),
                    "volume": int(row["Volume"]),
                })

            result = {
                "symbol": symbol,
                "period": period,
                "interval": interval,
                "data": candles,
                "count": len(candles),
                "timestamp": datetime.now().isoformat(),
                "source": "yfinance",
            }
            self._put(key, result, ttl=300)  # 5 min cache for history
            return result

        except Exception as e:
            logger.error(f"Historical data error for {symbol}: {e}")
            return {"data": [], "error": str(e), "symbol": symbol}

    # ------------------------------------------------------------------
    # 6. Stock Comparison
    # ------------------------------------------------------------------
    def compare_stocks(self, symbol1: str, symbol2: str) -> Dict[str, Any]:
        """Side-by-side comparison of two stocks."""
        fund1 = self.get_fundamentals(symbol1)
        fund2 = self.get_fundamentals(symbol2)

        if "error" in fund1 and "error" in fund2:
            return {"error": "Could not fetch data for either stock"}

        # Compare key metrics
        metrics = [
            ("market_cap", "Market Cap", "higher"),
            ("pe_ratio", "P/E Ratio", "lower"),
            ("pb_ratio", "P/B Ratio", "lower"),
            ("roe", "ROE", "higher"),
            ("net_profit_margin", "Net Profit Margin", "higher"),
            ("debt_to_equity", "Debt/Equity", "lower"),
            ("dividend_yield", "Dividend Yield", "higher"),
            ("revenue_growth", "Revenue Growth", "higher"),
            ("earnings_growth", "Earnings Growth", "higher"),
            ("current_ratio", "Current Ratio", "higher"),
            ("free_cash_flow", "Free Cash Flow", "higher"),
            ("ev_ebitda", "EV/EBITDA", "lower"),
        ]

        comparison: List[Dict] = []
        score1, score2 = 0, 0

        for field, label, better in metrics:
            v1 = fund1.get(field)
            v2 = fund2.get(field)

            winner = None
            if v1 is not None and v2 is not None:
                if better == "higher":
                    winner = symbol1 if v1 > v2 else symbol2
                else:
                    winner = symbol1 if v1 < v2 else symbol2

                if winner == symbol1:
                    score1 += 1
                else:
                    score2 += 1

            comparison.append({
                "metric": label,
                "field": field,
                symbol1: v1,
                symbol2: v2,
                "winner": winner,
                "better_is": better,
            })

        return {
            "stock1": {
                "symbol": symbol1,
                "name": fund1.get("company_name", symbol1),
                "sector": fund1.get("sector", "N/A"),
                "current_price": fund1.get("current_price", 0),
            },
            "stock2": {
                "symbol": symbol2,
                "name": fund2.get("company_name", symbol2),
                "sector": fund2.get("sector", "N/A"),
                "current_price": fund2.get("current_price", 0),
            },
            "comparison": comparison,
            "score": {symbol1: score1, symbol2: score2},
            "verdict": f"{symbol1 if score1 > score2 else symbol2} leads on more metrics" if score1 != score2 else "Very closely matched",
            "timestamp": datetime.now().isoformat(),
        }


# Global singleton
indian_market_service = IndianMarketService(cache_ttl_seconds=3600)
