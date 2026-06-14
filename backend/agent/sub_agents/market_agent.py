"""
Market Agent — Stock quotes, index levels, chart screenshots
=============================================================
Tools: MoneycontrolTool, MarketDataTool, ChartScreenshotTool
Model: Haiku (simple data retrieval)
Handles: QueryType.DATA_QUERY
"""

import logging
from typing import Dict, List, Any

from .base import BaseSubAgent

logger = logging.getLogger(__name__)


class MarketAgent(BaseSubAgent):
    name = "market"
    description = "Handles stock quotes, index levels, and chart screenshots"
    model_tier = "haiku"

    def get_temperature(self) -> float:
        return 0.2  # Precise data retrieval, minimal creative variation

    def get_tools(self) -> List:
        from agent.tools.moneycontrol import MoneycontrolTool
        from agent.tools.market_data import MarketDataTool
        from agent.tools.chart_screenshot import ChartScreenshotTool
        from agent.tools.rag import KnowledgeBaseTool
        return [MoneycontrolTool(), MarketDataTool(), ChartScreenshotTool(), KnowledgeBaseTool()]

    def get_system_prompt_addon(self) -> str:
        return (
            "\n\n## MARKET AGENT — DOMAIN FOCUS\n"
            "You are the market data specialist for INDIAN markets (NSE/BSE).\n\n"
            "**Tool priority:**\n"
            "1. moneycontrol (quote + news) — most reliable for Indian stocks\n"
            "2. search_knowledge_base — NSE announcements, bulk deals, FII/DII (2020-2024)\n"
            "3. get_market_data — OHLCV, index snapshots\n"
            "4. capture_chart_screenshot — reference charts naturally\n\n"
            "**'Why did X move?' protocol:**\n"
            "Call moneycontrol + search_knowledge_base + get_market_data ALL THREE.\n"
            "Wait for all results. Synthesize one complete answer with sourced reasons.\n"
            "Present key data in markdown tables for widget rendering.\n"
        )

    @staticmethod
    def _build_market_data_args(query: str) -> dict:
        """Route to the best get_market_data mode based on query content."""
        q = query.lower()
        index_map = {
            "nifty": "NIFTY50", "bank nifty": "BANKNIFTY", "banknifty": "BANKNIFTY",
            "sensex": "SENSEX", "finnifty": "FINNIFTY", "midcpnifty": "MIDCPNIFTY",
        }
        for keyword, index_name in index_map.items():
            if keyword in q:
                return {"query_type": "index", "query": index_name}

        if any(w in q for w in ["market", "overview", "snapshot", "how's", "hows"]):
            return {"query_type": "snapshot"}

        return {"query_type": "search", "query": query}

    async def prefetch_data(self, query: str) -> Dict[str, Any]:
        """Pre-fetch market data before the LLM sees the query."""
        data = {}
        tools_prefetched = []

        tools = self.get_tools()
        # Find the market_data tool
        market_tool = None
        for t in tools:
            if hasattr(t, 'name') and t.name == "get_market_data":
                market_tool = t
                break

        if market_tool:
            try:
                args = self._build_market_data_args(query)
                result = await market_tool.ainvoke(args)
                data["market_data"] = str(result)
                tools_prefetched.append("get_market_data")
            except Exception as e:
                logger.warning(f"[MarketAgent] Prefetch get_market_data failed: {e}")
                data["market_data_error"] = str(e)

        return {"data": data, "tools_prefetched": tools_prefetched}
