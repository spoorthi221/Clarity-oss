"""
Research Agent — Deep research, historical context, knowledge base
===================================================================
Tools: ResearchReportTool, GetHistoricalContextTool, RAGTool
Model: Sonnet (complex reasoning for research)
Handles: QueryType.HISTORICAL_QUERY
"""

import logging
from typing import Dict, List, Any

from .base import BaseSubAgent

logger = logging.getLogger(__name__)


class ResearchAgent(BaseSubAgent):
    name = "research"
    description = "Handles deep research, historical context, and knowledge base queries"
    model_tier = "sonnet"

    def get_tools(self) -> List:
        from agent.tools.research_report import ResearchReportTool
        from agent.tools.historical import GetHistoricalContextTool
        from agent.tools.rag import RAGTool
        return [ResearchReportTool(), GetHistoricalContextTool(), RAGTool]

    def get_system_prompt_addon(self) -> str:
        return (
            "\n\n## RESEARCH AGENT — DOMAIN FOCUS\n"
            "You are the deep research and historical analysis specialist.\n\n"
            "**Tool priority:**\n"
            "1. get_historical_context — historical patterns, past events\n"
            "2. generate_research_report — comprehensive stock analysis\n"
            "3. search_knowledge_base — curated NSE/BSE data (2020-2024)\n\n"
            "- Cite which source provided each data point.\n"
            "- Historical claims MUST come from tool output (L1 Verify step).\n"
        )

    @staticmethod
    def _extract_event_type(query: str) -> str:
        """Map user query to a historical event_type for better tool matching."""
        q = query.lower()
        event_map = {
            "rbi": "rbi_policy", "repo": "rbi_policy", "rate cut": "rbi_policy",
            "rate hike": "rbi_policy", "mpc": "rbi_policy", "monetary": "rbi_policy",
            "election": "election", "lok sabha": "election", "vote": "election",
            "earning": "earnings", "q1 ": "earnings", "q2 ": "earnings",
            "q3 ": "earnings", "q4 ": "earnings", "result": "earnings",
            "crash": "global_crisis", "crisis": "global_crisis", "covid": "global_crisis",
            "pandemic": "global_crisis", "war": "global_crisis", "tariff": "global_crisis",
            "rally": "sector_rally", "bull": "sector_rally",
            "correction": "correction", "fall": "correction", "bear": "correction",
            "selloff": "correction", "sell-off": "correction",
        }
        for keyword, event_type in event_map.items():
            if keyword in q:
                return event_type
        return query

    async def prefetch_data(self, query: str) -> Dict[str, Any]:
        """Pre-fetch historical context."""
        data = {}
        tools_prefetched = []

        tools = self.get_tools()
        historical_tool = None
        for t in tools:
            if hasattr(t, 'name') and t.name == "get_historical_context":
                historical_tool = t
                break

        if historical_tool:
            try:
                event_type = self._extract_event_type(query)
                result = await historical_tool.ainvoke({
                    "event_type": event_type,
                    "specific_query": query
                })
                data["historical"] = str(result)
                tools_prefetched.append("get_historical_context")
            except Exception as e:
                logger.warning(f"[ResearchAgent] Prefetch get_historical_context failed: {e}")
                data["historical_error"] = str(e)

        return {"data": data, "tools_prefetched": tools_prefetched}
