"""
Clarity Sub-Agents Registry
============================
Domain-specific sub-agents for the supervisor architecture.
Each sub-agent has scoped tools and a focused system prompt.
"""

from .base import BaseSubAgent
from .market_agent import MarketAgent
from .news_agent import NewsAgent
from .education_agent import EducationSubAgent
from .trading_agent import TradingAgent
from .vault_agent import VaultAgent
from .research_agent import ResearchAgent
from .casual_agent import CasualAgent
from .workbench_agent import WorkbenchAgent
from .lakshmi_agent import LakshmiAgent

# Registry: QueryType value → sub-agent instance
SUB_AGENT_REGISTRY = {
    "data_query": MarketAgent(),
    "news": NewsAgent(),
    "education": EducationSubAgent(),
    "setup": TradingAgent(),
    "calculation": TradingAgent(),
    "vault": VaultAgent(),
    "portfolio": VaultAgent(),
    "clarity_ai": LakshmiAgent(),  # Personal finance Clarity AI agent
    "historical": ResearchAgent(),
    "morning_brief": NewsAgent(),  # News agent handles morning briefs too
    "combo": None,  # Handled specially by supervisor (parallel agents)
    "casual": CasualAgent(),
    "workbench": WorkbenchAgent(),
}

__all__ = ["BaseSubAgent", "SUB_AGENT_REGISTRY"]
