"""
News Search Tool
================
Agent tool that searches cached market news from the NewsMarketService.
Provides real-time Indian financial news with category filtering.
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type
import json
import logging

logger = logging.getLogger(__name__)


class NewsSearchInput(BaseModel):
    """Input for news search"""
    query: str = Field(description="Search query for market news (e.g., 'NIFTY', 'RBI policy', 'FII selling')")
    category: str = Field(
        default="all",
        description="News category: 'all', 'indian_market', 'global_markets', 'commodities', 'rbi_sebi', 'earnings', 'fii_dii'"
    )


class NewsSearchTool(BaseTool):
    """Search Indian financial market news. Updated every 10 minutes."""

    name: str = "search_market_news"
    description: str = (
        "Cached Indian financial news updated every 10 minutes. "
        "Categories: indian_market, global_markets, commodities, rbi_sebi, earnings, fii_dii. "
        "Not for real-time web results (use web_search) or stock prices (use moneycontrol)."
    )
    args_schema: Type[BaseModel] = NewsSearchInput

    def _run(self, query: str, category: str = "all") -> str:
        """Search cached news or fetch fresh results."""
        try:
            from services.news_market_service import news_market_service

            results = []

            if category != "all":
                # Get category-specific news
                results = news_market_service.get_category_news(category)
            
            if not results:
                # Search by query across all cached news
                results = news_market_service.search_news(query)

            if not results:
                # Return latest news as fallback
                results = news_market_service.get_latest_news(limit=10)

            if not results:
                return json.dumps({
                    "note": "No cached news available. News service may still be initializing.",
                    "query": query,
                    "results": [],
                })

            status = news_market_service.get_status()

            return json.dumps({
                "query": query,
                "category": category,
                "results": results[:10],
                "total": len(results),
                "last_refresh": status.get("last_refresh"),
                "source": "news_market_service",
            }, indent=2)

        except Exception as e:
            logger.error(f"News search tool error: {e}")
            return json.dumps({"error": str(e), "query": query})

    async def _arun(self, query: str, category: str = "all") -> str:
        return self._run(query, category)
