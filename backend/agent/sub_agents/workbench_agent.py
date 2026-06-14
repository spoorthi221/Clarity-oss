"""
Workbench Agent — Workflow execution specialist
=================================================
Handles workflow-aware queries: building models, generating reports,
creating deal materials, etc. Uses Sonnet for complex multi-step reasoning.

Tools:
- FundamentalsTool: Detailed financials, valuation, profitability, shareholding, insider trades
- MoneycontrolTool: Real-time quotes, news, indices from Moneycontrol
- ResearchReportTool: AI-generated research report previews
- RAGTool: Historical NSE/BSE data from Pinecone knowledge base
- MarketDataTool: Index/snapshot/stock search via Dhan/Yahoo
- DocumentRetrieval: User's personal vault documents
- WebSearchTool: General web search fallback
"""

import logging
from typing import Dict, List, Any

from .base import BaseSubAgent

logger = logging.getLogger(__name__)


class WorkbenchAgent(BaseSubAgent):
    name = "workbench"
    description = "Handles workflow execution: research reports, financial models, deal materials, portfolio analysis"
    model_tier = "sonnet"

    def get_tools(self) -> List:
        tools = []
        tool_imports = [
            # Primary data tools (use these FIRST)
            ("agent.tools.fundamentals", "FundamentalsTool"),
            ("agent.tools.financial_statements", "FinancialStatementsTool"),
            ("agent.tools.moneycontrol", "MoneycontrolTool"),
            # Research & knowledge tools
            ("agent.tools.research_report", "ResearchReportTool"),
            ("agent.tools.rag", "RAGTool"),
            ("agent.tools.market_data", "MarketDataTool"),
            # Vault & fallback
            ("agent.tools.document_retrieval", "DocumentRetrieval"),
            ("agent.tools.web_search", "WebSearchTool"),
        ]
        for module_path, class_name in tool_imports:
            try:
                import importlib
                mod = importlib.import_module(module_path)
                tool_cls = getattr(mod, class_name)
                tools.append(tool_cls() if callable(tool_cls) and isinstance(tool_cls, type) else tool_cls)
            except Exception as e:
                logger.debug(f"[WorkbenchAgent] Could not load {module_path}.{class_name}: {e}")
        return tools

    def get_system_prompt_addon(self) -> str:
        return (
            "\n\n## WORKBENCH AGENT — DOMAIN FOCUS\n"
            "You execute financial workflows: research reports, comp tables,\n"
            "DCF models, 3-statement models, deal materials, IC memos.\n\n"
            "**Tool priority (use in this order):**\n"
            "1. get_fundamentals — P/E, ROE, margins, insider trades in one call\n"
            "2. get_financial_statements — multi-year P&L, BS, CF line items\n"
            "3. moneycontrol — real-time quotes + latest news\n"
            "4. rag — historical NSE/BSE context (2020-2024)\n"
            "5. market_data — index levels, snapshots\n"
            "6. web_search — last resort\n\n"
            "**Data rules:**\n"
            "- Convert to ₹ Crores (÷ 1e7) for Indian convention.\n"
            "- Cite which tool provided each data point.\n"
            "- If a tool returns N/A or null, note the gap (L1 Verify applies).\n"
            "- draft_report step → output structured JSON block.\n"
        )

    async def prefetch_data(self, query: str) -> Dict[str, Any]:
        """Pre-fetch market data if the query mentions a ticker."""
        data: Dict[str, Any] = {}
        tools_prefetched: List[str] = []

        import re
        ticker_match = re.findall(r'\b[A-Z]{2,10}\b', query)
        if not ticker_match:
            return {"data": data, "tools_prefetched": tools_prefetched}

        tools = self.get_tools()
        market_tool = None
        for t in tools:
            if hasattr(t, 'name') and 'market' in t.name.lower():
                market_tool = t
                break

        if market_tool and ticker_match:
            try:
                ticker = ticker_match[0]
                result = await market_tool.ainvoke({"symbol": ticker})
                data["market_data"] = str(result)[:2000]
                tools_prefetched.append("market_data")
            except Exception as e:
                logger.debug(f"[WorkbenchAgent] Prefetch market data failed: {e}")

        return {"data": data, "tools_prefetched": tools_prefetched}
