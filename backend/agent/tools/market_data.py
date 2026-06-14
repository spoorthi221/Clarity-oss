"""
Market Data Tool (Consolidated)
Single tool for market data: index status, snapshot, and stock search.
Uses market service (Dhan + Yahoo); falls back to web search when needed.
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type
import json
import logging

logger = logging.getLogger(__name__)

try:
    from services.kite_market_service import kite_market_service
except ImportError:
    kite_market_service = None


def _web_search_fallback(query: str) -> str:
    """Fallback when market service returns no data."""
    try:
        from .web_search import WebSearchTool
        searcher = WebSearchTool()
        return searcher._run(query)
    except Exception as e:
        logger.error(f"Web search fallback error: {e}")
        return json.dumps({"error": f"Fallback search failed: {e}"})


class MarketDataInput(BaseModel):
    """Input for market data queries"""
    query_type: str = Field(
        description="Type of query: 'search' (stock-specific data), 'index' (index status), or 'snapshot' (full market overview)"
    )
    query: Optional[str] = Field(
        default=None,
        description="Search query or index name. Required for 'search' (e.g. 'TCS volume spike') and 'index' (e.g. 'NIFTY50', 'SENSEX'). Not needed for 'snapshot'."
    )
    ticker: Optional[str] = Field(
        default=None,
        description="Specific ticker symbol for 'search' queries (e.g., 'TCS', 'RELIANCE')"
    )


class MarketDataTool(BaseTool):
    """Get market data for Indian stocks and indices (Dhan/Yahoo). Falls back to web search when needed."""

    name: str = "get_market_data"
    description: str = (
        "Fallback market data via yfinance when moneycontrol fails. "
        "Also use for full market snapshots and index overviews. "
        "Not for individual stock quotes — try moneycontrol first."
    )
    args_schema: Type[BaseModel] = MarketDataInput

    def _run(
        self,
        query_type: str,
        query: Optional[str] = None,
        ticker: Optional[str] = None,
    ) -> str:
        qt = query_type.lower().strip()
        if qt == "index":
            return self._get_index_status(query or "NIFTY50")
        elif qt == "snapshot":
            return self._get_snapshot()
        else:
            return self._search_market_data(query or "", ticker)

    def _get_index_status(self, index: str) -> str:
        try:
            from datetime import datetime
            timestamp = datetime.now().isoformat()
            if kite_market_service:
                result = kite_market_service.get_index_status(index)
                if "warning" not in result and result.get("source") and result.get("source") != "fallback":
                    result["data_timestamp"] = timestamp
                    live = result.get("source") == "dhan_live"
                    result["data_freshness"] = "⚡ LIVE" if live else "⏱️ Delayed"
                    change_pct = result.get("change_percent", 0)
                    if change_pct > 1:
                        result["market_mood"] = "Strong rally - bullish sentiment"
                    elif change_pct > 0.3:
                        result["market_mood"] = "Positive bias - cautiously optimistic"
                    elif change_pct > -0.3:
                        result["market_mood"] = "Range-bound - no clear direction"
                    elif change_pct > -1:
                        result["market_mood"] = "Negative bias - cautious"
                    else:
                        result["market_mood"] = "Sharp correction - bearish sentiment"
                    return json.dumps(result, indent=2)
            logger.info(f"No market data for {index}, using web search")
            web = _web_search_fallback(f"{index} index today live level NSE India")
            try:
                data = json.loads(web)
                data["index"] = index
                data["source"] = "web_search_fallback"
                data["data_timestamp"] = timestamp
                data["data_freshness"] = "⚠️ Web search (verify before trading)"
                return json.dumps(data, indent=2)
            except json.JSONDecodeError:
                return json.dumps({"index": index, "web_data": web[:500], "source": "web_search_fallback", "data_timestamp": timestamp}, indent=2)
        except Exception as e:
            logger.error(f"Index status error: {e}")
            from datetime import datetime
            return json.dumps({"error": str(e), "index": index, "data_timestamp": datetime.now().isoformat()}, indent=2)

    def _get_snapshot(self) -> str:
        try:
            from datetime import datetime
            timestamp = datetime.now().isoformat()
            if kite_market_service:
                snapshot = kite_market_service.get_market_snapshot()
                if "error" not in snapshot:
                    snapshot["data_timestamp"] = timestamp
                    live = snapshot.get("source") == "dhan_live"
                    snapshot["data_freshness"] = "⚡ LIVE" if live else "⏱️ Delayed"
                    return json.dumps(snapshot, indent=2, default=str)
            logger.info("No snapshot, web search")
            web = _web_search_fallback("Indian stock market today Nifty Sensex Bank Nifty sectors FII DII VIX")
            try:
                data = json.loads(web)
                data["source"] = "web_search_fallback"
                data["data_timestamp"] = timestamp
                data["data_freshness"] = "⚠️ Web search (verify before trading)"
                return json.dumps(data, indent=2)
            except json.JSONDecodeError:
                return json.dumps({"web_data": web[:800], "source": "web_search_fallback", "data_timestamp": timestamp}, indent=2)
        except Exception as e:
            logger.error(f"Snapshot error: {e}")
            from datetime import datetime
            return json.dumps({"error": str(e), "data_timestamp": datetime.now().isoformat()}, indent=2)

    def _search_market_data(self, query: str, ticker: Optional[str]) -> str:
        try:
            from datetime import datetime
            timestamp = datetime.now().isoformat()
            results = {
                "query": query, "ticker": ticker, "results": [],
                "source": "market_data",
                "data_timestamp": timestamp,
            }
            if kite_market_service:
                if ticker:
                    quote = kite_market_service.get_live_quote(ticker)
                    if "warning" not in quote:
                        results["results"].append({
                            "ticker": ticker.upper(),
                            "current_price": quote.get("last_price", 0),
                            "change": quote.get("change", 0),
                            "change_percent": quote.get("change_percent", 0),
                            "high": quote.get("high", 0), "low": quote.get("low", 0),
                            "volume": quote.get("volume", 0),
                            "source": quote.get("source", ""),
                        })
                        results["data_freshness"] = "⚡ LIVE" if quote.get("source") == "dhan_live" else "⏱️ Delayed"
                else:
                    common = ["NIFTY", "SENSEX", "BANKNIFTY", "RELIANCE", "TCS", "INFY", "SBIN"]
                    for t in common:
                        if t.lower() in (query or "").lower():
                            if t in ("NIFTY", "SENSEX", "BANKNIFTY"):
                                idx = kite_market_service.get_index_status(t)
                                if "warning" not in idx:
                                    results["results"].append({"ticker": t, "type": "index", **{k: idx.get(k) for k in ("current", "change", "change_percent", "trend")}})
                            else:
                                q = kite_market_service.get_live_quote(t)
                                if "warning" not in q:
                                    results["results"].append({"ticker": t, "type": "stock", "current_price": q.get("last_price", 0), "change_percent": q.get("change_percent", 0)})
                            break
            if not results["results"]:
                web = _web_search_fallback(f"{query} {ticker or ''} India stock NSE BSE".strip())
                try:
                    web_data = json.loads(web)
                    results["web_search_results"] = web_data.get("results", [])[:3]
                except json.JSONDecodeError:
                    results["web_data"] = web[:500]
                results["source"] = "web_search_fallback"
                results["data_freshness"] = "⚠️ Web search (verify before trading)"
            results["total_results"] = len(results["results"])
            return json.dumps(results, indent=2)
        except Exception as e:
            logger.error(f"Search error: {e}")
            from datetime import datetime
            return json.dumps({"error": str(e), "query": query, "data_timestamp": datetime.now().isoformat()}, indent=2)

    async def _arun(self, query_type: str, query: Optional[str] = None, ticker: Optional[str] = None) -> str:
        return self._run(query_type, query, ticker)
