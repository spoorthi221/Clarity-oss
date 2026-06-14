"""
Education Sub-Agent — Concept explanations and video learning
==============================================================
Tools: EducationTool, YouTubeSearchTool
Model: Haiku (efficient for educational content)
Handles: QueryType.EDUCATION_QUERY
"""

import logging
from typing import Dict, List, Any

from .base import BaseSubAgent

logger = logging.getLogger(__name__)


class EducationSubAgent(BaseSubAgent):
    name = "education"
    description = "Handles concept explanations and educational video recommendations"
    model_tier = "haiku"

    def get_temperature(self) -> float:
        return 0.5  # More natural, conversational explanations

    def get_tools(self) -> List:
        from agent.tools.education import EducationTool
        from agent.tools.youtube_search import YouTubeSearchTool
        return [EducationTool(), YouTubeSearchTool()]

    def get_system_prompt_addon(self) -> str:
        return (
            "\n\n## EDUCATION AGENT — DOMAIN FOCUS\n"
            "You are the educational content specialist.\n\n"
            "**Tools:** explain_concept (financial concepts), search_youtube (videos)\n\n"
            "- Always use Indian market examples (NSE/BSE, SEBI rules).\n"
            "- Adjust depth to user experience level (L5 user awareness).\n"
            "- Use formulas and worked examples where appropriate.\n"
        )

    async def prefetch_data(self, query: str) -> Dict[str, Any]:
        """Pre-fetch educational content."""
        data = {}
        tools_prefetched = []

        tools = self.get_tools()
        edu_tool = None
        for t in tools:
            if hasattr(t, 'name') and t.name == "explain_concept":
                edu_tool = t
                break

        if edu_tool:
            try:
                result = await edu_tool.ainvoke({"topic": query})
                data["education"] = str(result)
                tools_prefetched.append("explain_concept")
            except Exception as e:
                logger.warning(f"[EducationAgent] Prefetch explain_concept failed: {e}")
                data["education_error"] = str(e)

        return {"data": data, "tools_prefetched": tools_prefetched}
