"""
News Agent — News search, web search, morning briefs
=====================================================
Tools: WebSearchTool, NewsSearchTool, GetMorningBriefTool
Model: Sonnet (needs reasoning for "why" queries)
Handles: QueryType.NEWS_QUERY, QueryType.MORNING_BRIEF
"""

import asyncio
import logging
from typing import Dict, List, Any

from .base import BaseSubAgent

logger = logging.getLogger(__name__)


class NewsAgent(BaseSubAgent):
    name = "news"
    description = "Handles news queries, 'why did X move' questions, and morning briefs"
    model_tier = "sonnet"

    def get_temperature(self) -> float:
        return 0.4  # Balanced: accurate news reporting with readable synthesis

    def get_tools(self) -> List:
        from agent.tools.web_search import WebSearchTool
        from agent.tools.news_search import NewsSearchTool
        from agent.tools.morning_brief import GetMorningBriefTool
        from agent.tools.rag import KnowledgeBaseTool
        return [WebSearchTool(), NewsSearchTool(), GetMorningBriefTool(), KnowledgeBaseTool()]

    def get_system_prompt_addon(self) -> str:
        return (
            "\n\n## NEWS AGENT — DOMAIN FOCUS\n"
            "You are the news and macro intelligence specialist for INDIAN markets.\n\n"
            "**Search strategy (execute ALL relevant steps, don't stop after one):**\n"
            "1. search_market_news FIRST (cached, near-instant)\n"
            "2. web_search for real-time news if cached results are insufficient\n"
            "3. search_knowledge_base for NSE announcements, bulk/block deals,\n"
            "   FII/DII flows, and archived data (2020-2024)\n"
            "4. For 'why' questions: run BOTH web_search AND search_knowledge_base\n\n"
            "- Morning briefs: call get_morning_brief directly.\n"
            "- Always cite specific sources (NSE filing, Moneycontrol, ET, etc.).\n"
            "- If a tool returns no results, try the next tool. Exhaust all options\n"
            "  before reporting no data (per the failure contract in L2).\n"
        )

    async def prefetch_data(self, query: str) -> Dict[str, Any]:
        """Pre-fetch news data. Tries cached news first, then web search."""
        data = {}
        tools_prefetched = []

        tools = self.get_tools()
        tool_map = {t.name: t for t in tools if hasattr(t, 'name')}

        # Check if this is a morning brief query
        q_lower = query.lower()
        morning_keywords = ["morning brief", "overnight", "pre-market", "global cues"]
        if any(kw in q_lower for kw in morning_keywords):
            brief_tool = tool_map.get("get_morning_brief")
            if brief_tool:
                try:
                    result = await brief_tool.ainvoke({})
                    data["morning_brief"] = str(result)
                    tools_prefetched.append("get_morning_brief")
                except Exception as e:
                    logger.warning(f"[NewsAgent] Prefetch get_morning_brief failed: {e}")
                    data["morning_brief_error"] = str(e)
            return {"data": data, "tools_prefetched": tools_prefetched}

        # Standard news query: try cached news first
        cached_news_tool = tool_map.get("search_market_news")
        web_search_tool = tool_map.get("web_search")

        news_fetched = False
        if cached_news_tool:
            try:
                result = await cached_news_tool.ainvoke({"query": query, "category": "all"})
                result_str = str(result)
                has_results = '"results": []' not in result_str and "no results" not in result_str.lower()
                if has_results:
                    data["cached_news"] = result_str
                    tools_prefetched.append("search_market_news")
                    news_fetched = True
            except Exception as e:
                logger.warning(f"[NewsAgent] Prefetch search_market_news failed: {e}")

        # Fall back to web search if cached missed
        if not news_fetched and web_search_tool:
            try:
                result = await web_search_tool.ainvoke(
                    {"query": query, "search_type": "news"}
                )
                data["news"] = str(result)
                tools_prefetched.append("web_search")
            except Exception as e:
                logger.warning(f"[NewsAgent] Prefetch web_search failed: {e}")
                data["news_error"] = str(e)

        return {"data": data, "tools_prefetched": tools_prefetched}
