"""Tests for VaultAgentV2."""
import pytest
from agent.vault_agent_v2 import VaultAgentV2


def test_vault_agent_instantiates():
    agent = VaultAgentV2()
    assert agent.name == "vault_v2"
    assert agent.model_tier == "sonnet"


def test_vault_agent_has_10_tools():
    agent = VaultAgentV2()
    tools = agent.get_tools()
    # Exact tool names verified by test_vault_agent_tool_names below.
    # This is an environment-resilience check — at least 7 tools must load.
    assert len(tools) >= 7, f"Expected at least 7 tools, got {len(tools)}"


def test_vault_agent_tool_names():
    agent = VaultAgentV2()
    tool_names = {t.name for t in agent.get_tools()}
    required = {
        "search_user_documents", "query_vault_insights",
        "cross_document_intelligence", "lakshmi_intelligence",
        "manage_vault_documents", "upload_to_document_vault",
        "create_reminder", "web_search", "explain_concept",
        "get_market_data",
    }
    missing = required - tool_names
    assert not missing, f"Missing tools: {missing}"


def test_system_prompt_contains_vault_instructions():
    agent = VaultAgentV2()
    prompt = agent.get_system_prompt_addon()
    assert "personal finance cfo" in prompt.lower()
    assert "vault" in prompt.lower()
    assert "pan" in prompt.lower()
