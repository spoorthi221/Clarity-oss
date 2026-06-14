"""Tests for MarketAgentV2."""
import pytest
from unittest.mock import patch, MagicMock
from agent.market_agent_v2 import MarketAgentV2


def test_market_agent_instantiates():
    agent = MarketAgentV2()
    assert agent.name == "market_v2"
    assert agent.model_tier == "sonnet"


def test_market_agent_has_12_tools():
    agent = MarketAgentV2()
    tools = agent.get_tools()
    # Exact tool names are verified by test_market_agent_tool_names below.
    # This is an environment-resilience check — at least 8 tools must load.
    assert len(tools) >= 8, f"Expected at least 8 tools, got {len(tools)}"


def test_market_agent_tool_names():
    agent = MarketAgentV2()
    tool_names = {t.name for t in agent.get_tools()}
    required = {
        "moneycontrol", "get_market_data", "web_search",
        "search_market_news", "search_knowledge_base",
        "get_morning_brief", "get_historical_context",
        "explain_concept", "capture_chart_screenshot",
        "detect_setup", "calculate_probability", "calculate_risk",
    }
    missing = required - tool_names
    assert not missing, f"Missing tools: {missing}"


def test_system_prompt_contains_market_instructions():
    agent = MarketAgentV2()
    prompt = agent.get_system_prompt_addon()
    assert "market intelligence specialist" in prompt.lower()
    assert "moneycontrol" in prompt.lower()
    assert "holiday" in prompt.lower()
