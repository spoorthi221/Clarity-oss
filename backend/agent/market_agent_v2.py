"""
Market Agent v2 — Clarity's market intelligence specialist
===========================================================
Single Sonnet agent with all 12 market tools.
Replaces: market_agent, news_agent, education_agent, research_agent, trading_agent.

Tools (12):
  moneycontrol, get_market_data, web_search, search_market_news,
  search_knowledge_base, get_morning_brief, get_historical_context,
  explain_concept, capture_chart_screenshot,
  detect_setup, calculate_probability, calculate_risk
"""

import logging
import importlib
from typing import List, Dict, Any

from agent.sub_agents.base import BaseSubAgent
from agent.clarity_v8_prompt import MARKET_AGENT_ADDON

logger = logging.getLogger(__name__)


class MarketAgentV2(BaseSubAgent):
    name = "market_v2"
    description = (
        "Clarity market intelligence: NSE/BSE data, news, research, "
        "education, trade setups, and morning brief."
    )
    model_tier = "sonnet"

    def get_tools(self) -> List:
        """Load all 12 market tools. Logs warnings for unavailable tools."""
        tools = []
        tool_imports = [
            ("agent.tools.moneycontrol", "MoneycontrolTool"),
            ("agent.tools.market_data", "MarketDataTool"),
            ("agent.tools.web_search", "WebSearchTool"),
            ("agent.tools.news_search", "NewsSearchTool"),
            ("agent.tools.rag", "KnowledgeBaseTool"),
            ("agent.tools.morning_brief", "GetMorningBriefTool"),
            ("agent.tools.historical", "GetHistoricalContextTool"),
            ("agent.tools.education", "EducationTool"),
            ("agent.tools.chart_screenshot", "ChartScreenshotTool"),
            ("agent.tools.setup_detector", "SetupDetectorTool"),
            ("agent.tools.probability_engine", "ProbabilityEngineTool"),
            ("agent.tools.risk_calculator", "RiskCalculatorTool"),
        ]
        for module_path, class_name in tool_imports:
            try:
                mod = importlib.import_module(module_path)
                tool_cls = getattr(mod, class_name)
                instance = tool_cls() if isinstance(tool_cls, type) else tool_cls
                tools.append(instance)
            except Exception as e:
                logger.warning(
                    f"[MarketAgentV2] Could not load {module_path}.{class_name}: {e}"
                )
        return tools

    def get_system_prompt_addon(self) -> str:
        return MARKET_AGENT_ADDON

    async def prefetch_data(self, query: str) -> Dict[str, Any]:
        """No prefetch for market agent — tools are called on-demand."""
        return {"data": {}, "tools_prefetched": []}
