"""
Moneycontrol Tool - Direct access to India's #1 market data source

This tool provides PRIORITY access to Moneycontrol.com - the most reliable
source for Indian stock market data. Use this FIRST for all Indian stock queries.

Features:
- Real-time stock quotes (price, volume, market cap, P/E, etc.)
- Latest company news and announcements
- Market indices (NIFTY, SENSEX, BANKNIFTY)
- No API key required - direct scraping
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type
import json
import logging

logger = logging.getLogger(__name__)

# Import Moneycontrol Service
try:
    from services.moneycontrol_service import get_moneycontrol_service
    MONEYCONTROL_AVAILABLE = True
except ImportError:
    MONEYCONTROL_AVAILABLE = False
    logger.error("MoneycontrolService not available")


class MoneycontrolInput(BaseModel):
    """Input for Moneycontrol queries"""
    query_type: str = Field(
        description=(
            "Type of query: 'quote' (stock price & metrics), 'news' (latest company news), "
            "or 'index' (market index like NIFTY/SENSEX)"
        )
    )
    symbol: Optional[str] = Field(
        default=None,
        description=(
            "Stock symbol (e.g., 'RELIANCE', 'TCS', 'INFY') for 'quote' and 'news' queries, "
            "or index name (e.g., 'NIFTY', 'SENSEX', 'BANKNIFTY') for 'index' queries"
        )
    )
    limit: Optional[int] = Field(
        default=10,
        description="Max number of news items to return (only for query_type='news')"
    )


class MoneycontrolTool(BaseTool):
    """
    Get real-time data from Moneycontrol.com - India's #1 market data source.

    **PRIORITY TOOL** - Use this FIRST for all Indian stock queries before web search.

    Examples:
    - Stock quote: query_type='quote', symbol='RELIANCE'
    - Company news: query_type='news', symbol='TCS', limit=5
    - Market index: query_type='index', symbol='NIFTY'
    """

    name: str = "moneycontrol"
    description: str = (
        "Current stock quotes, company financials, and index levels for Indian NSE/BSE stocks. "
        "Try this first for any stock price or metric. "
        "Not for news articles or historical patterns."
    )
    args_schema: Type[BaseModel] = MoneycontrolInput

    def _run(
        self,
        query_type: str,
        symbol: Optional[str] = None,
        limit: Optional[int] = 10,
    ) -> str:
        """Execute Moneycontrol query"""

        if not MONEYCONTROL_AVAILABLE:
            return json.dumps({
                "error": "Moneycontrol service not available",
                "suggestion": "Use web_search tool as fallback",
            })

        if not symbol:
            return json.dumps({
                "error": "Symbol required",
                "suggestion": "Provide a stock symbol (e.g., 'RELIANCE') or index name (e.g., 'NIFTY')",
            })

        qt = query_type.lower().strip()

        try:
            service = get_moneycontrol_service()

            if qt == "quote":
                return self._get_stock_quote(service, symbol)
            elif qt == "news":
                return self._get_stock_news(service, symbol, limit or 10)
            elif qt == "index":
                return self._get_market_index(service, symbol)
            else:
                return json.dumps({
                    "error": f"Unknown query_type: {query_type}",
                    "valid_types": ["quote", "news", "index"],
                })

        except Exception as e:
            logger.error(f"Moneycontrol tool error: {e}")
            return json.dumps({
                "error": str(e),
                "symbol": symbol,
                "suggestion": "Try web_search as fallback or check symbol spelling",
            })

    def _get_stock_quote(self, service, symbol: str) -> str:
        """Get real-time stock quote with price, volume, metrics"""
        try:
            data = service.get_stock_quote(symbol)

            if "error" in data:
                return json.dumps(data, indent=2)

            # Enhance response with insights
            if "price" in data and "change_percent" in data:
                change_pct = data.get("change_percent", 0)

                # Add price movement indicator
                if change_pct > 2:
                    data["movement"] = "📈 Strong rally - up 2%+"
                elif change_pct > 0.5:
                    data["movement"] = "📈 Positive - up moderately"
                elif change_pct > -0.5:
                    data["movement"] = "➡️ Flat - minor changes"
                elif change_pct > -2:
                    data["movement"] = "📉 Negative - down moderately"
                else:
                    data["movement"] = "📉 Sharp decline - down 2%+"

            # Add value indicators if metrics available
            if "pe_ratio" in data and data["pe_ratio"]:
                pe = data["pe_ratio"]
                if pe < 15:
                    data["valuation_hint"] = "Low P/E (<15) - potentially undervalued"
                elif pe > 30:
                    data["valuation_hint"] = "High P/E (>30) - premium valuation"
                else:
                    data["valuation_hint"] = "Moderate P/E (15-30) - fairly valued"

            return json.dumps(data, indent=2)

        except Exception as e:
            logger.error(f"Error getting quote for {symbol}: {e}")
            return json.dumps({
                "error": str(e),
                "symbol": symbol,
            })

    def _get_stock_news(self, service, symbol: str, limit: int) -> str:
        """Get latest company news and announcements"""
        try:
            news_items = service.get_stock_news(symbol, limit)

            if not news_items:
                return json.dumps({
                    "symbol": symbol,
                    "news_count": 0,
                    "message": f"No recent news found for {symbol} on Moneycontrol",
                    "suggestion": "Try web_search for news from other sources",
                })

            return json.dumps({
                "symbol": symbol,
                "source": "moneycontrol.com",
                "news_count": len(news_items),
                "news": news_items,
            }, indent=2)

        except Exception as e:
            logger.error(f"Error getting news for {symbol}: {e}")
            return json.dumps({
                "error": str(e),
                "symbol": symbol,
            })

    def _get_market_index(self, service, index_name: str) -> str:
        """Get current market index value and data"""
        try:
            data = service.get_market_index(index_name)

            if "error" in data:
                return json.dumps(data, indent=2)

            # Add market mood indicator
            if "change_percent" in data:
                change_pct = data.get("change_percent", 0)

                if change_pct > 1:
                    data["market_mood"] = "🚀 Strong rally - bullish sentiment"
                elif change_pct > 0.3:
                    data["market_mood"] = "📈 Positive bias - cautiously optimistic"
                elif change_pct > -0.3:
                    data["market_mood"] = "➡️ Range-bound - no clear direction"
                elif change_pct > -1:
                    data["market_mood"] = "📉 Negative bias - cautious"
                else:
                    data["market_mood"] = "🔻 Sharp correction - bearish sentiment"

            return json.dumps(data, indent=2)

        except Exception as e:
            logger.error(f"Error getting index {index_name}: {e}")
            return json.dumps({
                "error": str(e),
                "index": index_name,
            })

    async def _arun(self, *args, **kwargs) -> str:
        """Async version - not implemented, falls back to sync"""
        return self._run(*args, **kwargs)
