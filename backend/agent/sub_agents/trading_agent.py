"""
Trading Agent — Setup detection, probability, risk calculation
===============================================================
Tools: SetupDetectorTool, ProbabilityEngineTool, RiskCalculatorTool, ChartScreenshotTool
Model: Sonnet (complex chained reasoning)
Handles: QueryType.SETUP_QUERY, QueryType.CALCULATION_QUERY
"""

import logging
from typing import Dict, List, Any

from .base import BaseSubAgent

logger = logging.getLogger(__name__)


class TradingAgent(BaseSubAgent):
    name = "trading"
    description = "Handles trade setup analysis, probability calculations, and risk assessment"
    model_tier = "sonnet"

    def get_tools(self) -> List:
        from agent.tools.setup_detector import SetupDetectorTool
        from agent.tools.probability_engine import ProbabilityEngineTool
        from agent.tools.risk_calculator import RiskCalculatorTool
        from agent.tools.chart_screenshot import ChartScreenshotTool
        return [
            SetupDetectorTool(),
            ProbabilityEngineTool(),
            RiskCalculatorTool(),
            ChartScreenshotTool(),
        ]

    def get_system_prompt_addon(self) -> str:
        return (
            "\n\n## TRADING AGENT — DOMAIN FOCUS\n"
            "You are the trade setup analysis specialist.\n\n"
            "**Tool chain:** detect_setup → calculate_probability → calculate_risk\n"
            "- If detect_setup finds NO setup → tell the user and STOP. Do not chain.\n"
            "- Include capture_chart_screenshot when analyzing setups.\n"
            "- Show risk math in ₹ with lot sizes.\n"
            "- You analyze setups objectively — SEBI compliance (L0) applies.\n"
        )

    # Trading queries require chained tool calls with specific parameters,
    # so we do NOT prefetch — the LLM handles the chain.
